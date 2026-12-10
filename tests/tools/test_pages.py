import json
from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_page

PAGES = f"{API_URL}/pages"
PAGE_12 = f"{PAGES}/12"

SUMMARY_12: dict[str, Any] = {
    "id": 12,
    "title": "Our & Team",
    "status": "publish",
    "date": "2026-11-20T08:00:00",
    "modified": "2026-12-02T11:30:00",
    "link": "https://wp.test/about/team/",
    "excerpt": "Who we are & what we do",
    "author": 1,
    "parent": 10,
    "menu_order": 2,
}


def _error_text(result: CallToolResult) -> str:
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def _body(route: respx.Route) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(route.calls.last.request.content)
    return body


# --- registration and schema -------------------------------------------------


async def test_page_tools_are_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        assert {"list_pages", "get_page", "save_page", "delete_page"} <= set(tools)
        assert set(tools["list_pages"].input_schema["properties"]) == {
            "search",
            "status",
            "parent",
            "author",
            "after",
            "before",
            "orderby",
            "order",
            "page",
            "per_page",
        }
        assert set(tools["get_page"].input_schema["properties"]) == {"id", "content_format"}
        assert tools["get_page"].input_schema["required"] == ["id"]
        assert set(tools["save_page"].input_schema["properties"]) == {
            "id",
            "title",
            "content",
            "excerpt",
            "status",
            "slug",
            "parent",
            "menu_order",
            "template",
            "featured_media",
            "date",
        }
        assert "required" not in tools["save_page"].input_schema
        assert set(tools["delete_page"].input_schema["properties"]) == {"id", "force"}


@pytest.mark.parametrize(
    ("name", "read_only", "destructive"),
    [
        ("list_pages", True, None),
        ("get_page", True, None),
        # Updates overwrite fields: not additive-only.
        ("save_page", None, True),
        ("delete_page", None, True),
    ],
)
async def test_page_tools_have_safety_annotations(
    server: Server, name: str, read_only: bool | None, destructive: bool | None
) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is read_only
        assert annotations.destructive_hint is destructive


async def test_save_page_is_not_idempotent(server: Server) -> None:
    # Calling it twice without an id creates two pages.
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools["save_page"].annotations
        assert annotations is not None
        assert annotations.idempotent_hint is False


async def test_delete_page_description_warns_about_force(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}
        description = tools["delete_page"].description or ""
        assert "trash" in description
        assert "permanently" in description


# --- list_pages --------------------------------------------------------------


@respx.mock
async def test_list_pages_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGES).respond(
            json=[wp_page()], headers={"X-WP-Total": "1", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("list_pages", {})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["page"] == "1"
        assert params["per_page"] == "10"
        assert params["status"] == "publish"
        assert params["orderby"] == "date"
        assert params["order"] == "desc"
        fields = params["_fields"].split(",")
        assert "content" not in fields
        assert {"parent", "menu_order"} <= set(fields)
        assert "parent" not in params
        assert "search" not in params
        assert result.structured_content == {
            "items": [SUMMARY_12],
            "page": 1,
            "per_page": 10,
            "total": 1,
            "total_pages": 1,
        }


@respx.mock
async def test_list_pages_passes_filters(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGES).respond(json=[])

        await mcp_client.call_tool(
            "list_pages",
            {
                "search": "team",
                "status": "any",
                "parent": 10,
                "author": 2,
                "after": "2026-01-01T00:00:00",
                "before": "2026-12-31T00:00:00",
                "orderby": "menu_order",
                "order": "asc",
            },
        )

        params = route.calls.last.request.url.params
        assert params["search"] == "team"
        assert params["status"] == "any"
        assert params["parent"] == "10"
        assert params["author"] == "2"
        assert params["after"] == "2026-01-01T00:00:00"
        assert params["before"] == "2026-12-31T00:00:00"
        assert params["orderby"] == "menu_order"
        assert params["order"] == "asc"


@respx.mock
async def test_list_pages_parent_zero_lists_top_level(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGES).respond(json=[])

        await mcp_client.call_tool("list_pages", {"parent": 0})

        assert route.calls.last.request.url.params["parent"] == "0"


@respx.mock
async def test_list_pages_pagination(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGES).respond(
            json=[wp_page(id=5), wp_page(id=6)],
            headers={"X-WP-Total": "11", "X-WP-TotalPages": "6"},
        )

        result = await mcp_client.call_tool("list_pages", {"page": 3, "per_page": 2})

        params = route.calls.last.request.url.params
        assert (params["page"], params["per_page"]) == ("3", "2")
        content = result.structured_content
        assert content is not None
        assert [item["id"] for item in content["items"]] == [5, 6]
        assert (content["page"], content["per_page"]) == (3, 2)
        assert (content["total"], content["total_pages"]) == (11, 6)


@pytest.mark.parametrize("arguments", [{"per_page": 0}, {"per_page": 101}, {"parent": -1}])
@respx.mock
async def test_list_pages_rejects_out_of_range(server: Server, arguments: dict[str, Any]) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGES)

        result = await mcp_client.call_tool("list_pages", arguments)

        assert result.is_error
        assert not route.called


# --- get_page ----------------------------------------------------------------


@respx.mock
async def test_get_page_returns_plain_text(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(PAGE_12).respond(json=wp_page(template="page-wide.php"))

        result = await mcp_client.call_tool("get_page", {"id": 12})

        params = route.calls.last.request.url.params
        assert "context" not in params
        assert "template" in params["_fields"].split(",")
        assert result.structured_content == {
            **SUMMARY_12,
            "slug": "team",
            "content": "People Meet everyone.",
            "featured_media": 0,
            "template": "page-wide.php",
        }


@respx.mock
async def test_get_page_raw_uses_edit_context(server: Server) -> None:
    async with Client(server) as mcp_client:
        raw = "<!-- wp:paragraph -->\n<p>Meet</p>\n<!-- /wp:paragraph -->"
        page = wp_page()
        page["content"] = {"raw": raw, "rendered": "<p>Meet</p>", "protected": False}
        route = respx.get(PAGE_12).respond(json=page)

        result = await mcp_client.call_tool("get_page", {"id": 12, "content_format": "raw"})

        assert route.calls.last.request.url.params["context"] == "edit"
        assert result.structured_content is not None
        assert result.structured_content["content"] == raw


# --- save_page ---------------------------------------------------------------


@respx.mock
async def test_save_page_without_id_creates(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(PAGES).respond(201, json=wp_page(id=99, status="draft"))

        result = await mcp_client.call_tool(
            "save_page",
            {
                "title": "Team",
                "content": "<p>Body</p>",
                "excerpt": "Who we are",
                "parent": 10,
                "menu_order": 2,
            },
        )

        assert _body(route) == {
            "title": "Team",
            "content": "<p>Body</p>",
            "excerpt": "Who we are",
            "parent": 10,
            "menu_order": 2,
        }
        assert result.structured_content is not None
        assert result.structured_content["id"] == 99
        assert result.structured_content["status"] == "draft"


@respx.mock
async def test_save_page_with_id_updates_only_given_fields(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(PAGE_12).respond(json=wp_page(template="page-wide.php"))

        result = await mcp_client.call_tool("save_page", {"id": 12, "template": "page-wide.php"})

        assert _body(route) == {"template": "page-wide.php"}
        assert result.structured_content is not None
        assert result.structured_content["template"] == "page-wide.php"


@respx.mock
async def test_save_page_sends_falsy_values_that_mean_something(server: Server) -> None:
    # parent=0 makes a page top-level, template="" resets to the default template and
    # menu_order=0 moves it first: none of them may be dropped as "not given".
    async with Client(server) as mcp_client:
        route = respx.post(PAGE_12).respond(json=wp_page(parent=0, menu_order=0))

        await mcp_client.call_tool(
            "save_page", {"id": 12, "parent": 0, "template": "", "menu_order": 0}
        )

        assert _body(route) == {"parent": 0, "template": "", "menu_order": 0}


@respx.mock
async def test_save_page_create_needs_title_or_content(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(PAGES)

        result = await mcp_client.call_tool("save_page", {"parent": 10})

        assert _error_text(result).endswith("Creating a page needs a title or content.")
        assert not route.called


@respx.mock
async def test_save_page_update_needs_a_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(PAGE_12)

        result = await mcp_client.call_tool("save_page", {"id": 12})

        assert _error_text(result).endswith("Nothing to update: pass at least one field to change.")
        assert not route.called


@respx.mock
async def test_save_page_reports_invalid_parent(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.post(PAGE_12).respond(
            400,
            json={
                "code": "rest_post_invalid_id",
                "message": "Invalid post parent ID.",
                "data": {"status": 400},
            },
        )

        result = await mcp_client.call_tool("save_page", {"id": 12, "parent": 999})

        assert _error_text(result).endswith("Invalid request: Invalid post parent ID.")


@respx.mock
async def test_save_page_reports_unknown_template(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.post(PAGE_12).respond(
            400,
            json={
                "code": "rest_invalid_param",
                "message": "Invalid parameter(s): template",
                "data": {
                    "status": 400,
                    "params": {"template": "template is not one of default, page-wide.php."},
                },
            },
        )

        result = await mcp_client.call_tool("save_page", {"id": 12, "template": "nope.php"})

        assert _error_text(result).endswith(
            "Invalid request: Invalid parameter(s): template "
            "(template: template is not one of default, page-wide.php.)"
        )


# --- delete_page -------------------------------------------------------------


@respx.mock
async def test_delete_page_trashes_by_default(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(PAGE_12).respond(json=wp_page(status="trash"))

        result = await mcp_client.call_tool("delete_page", {"id": 12})

        assert "force" not in route.calls.last.request.url.params
        assert result.structured_content == {"id": 12, "title": "Our & Team", "result": "trashed"}


@respx.mock
async def test_delete_page_force_deletes_permanently(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(PAGE_12).respond(json={"deleted": True, "previous": wp_page()})

        result = await mcp_client.call_tool("delete_page", {"id": 12, "force": True})

        assert route.calls.last.request.url.params["force"] == "true"
        assert result.structured_content == {"id": 12, "title": "Our & Team", "result": "deleted"}


# --- error mapping through the tools -----------------------------------------


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "url"),
    [
        ("list_pages", {}, "GET", PAGES),
        ("get_page", {"id": 12}, "GET", PAGE_12),
        ("save_page", {"id": 12, "title": "x"}, "POST", PAGE_12),
        ("delete_page", {"id": 12}, "DELETE", PAGE_12),
    ],
)
@respx.mock
async def test_page_tools_report_auth_failure(
    server: Server, tool: str, arguments: dict[str, Any], method: str, url: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=url).respond(
            401, json={"code": "rest_not_logged_in", "message": "x", "data": {"status": 401}}
        )

        result = await mcp_client.call_tool(tool, arguments)

        assert _error_text(result).endswith(
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD."
        )


@pytest.mark.parametrize(
    ("tool", "arguments", "method"),
    [
        ("get_page", {"id": 12}, "GET"),
        ("save_page", {"id": 12, "title": "x"}, "POST"),
        ("delete_page", {"id": 12}, "DELETE"),
    ],
)
@respx.mock
async def test_page_tools_report_missing_page(
    server: Server, tool: str, arguments: dict[str, Any], method: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=PAGE_12).respond(
            404,
            json={
                "code": "rest_post_invalid_id",
                "message": "Invalid post ID.",
                "data": {"status": 404},
            },
        )

        result = await mcp_client.call_tool(tool, arguments)

        assert _error_text(result).endswith("Not found: Invalid post ID.")


@respx.mock
async def test_page_tools_report_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(PAGES).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("list_pages", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
