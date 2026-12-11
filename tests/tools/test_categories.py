import json
from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_category

CATEGORIES = f"{API_URL}/categories"
CATEGORY_3 = f"{CATEGORIES}/3"

CATEGORY_3_RESULT: dict[str, Any] = {
    "id": 3,
    "name": "News & Events",
    "slug": "news",
    "description": "Company & product news",
    "count": 2,
    "link": "https://wp.test/category/news/",
    "parent": 0,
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


async def test_category_tools_are_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        assert {"list_categories", "get_category", "save_category", "delete_category"} <= set(tools)
        assert set(tools["list_categories"].input_schema["properties"]) == {
            "search",
            "parent",
            "post",
            "include",
            "slug",
            "hide_empty",
            "orderby",
            "order",
            "page",
            "per_page",
        }
        assert set(tools["get_category"].input_schema["properties"]) == {"id"}
        assert tools["get_category"].input_schema["required"] == ["id"]
        assert set(tools["save_category"].input_schema["properties"]) == {
            "id",
            "name",
            "slug",
            "description",
            "parent",
        }
        assert "required" not in tools["save_category"].input_schema
        assert set(tools["delete_category"].input_schema["properties"]) == {"id", "force"}
        assert tools["delete_category"].input_schema["required"] == ["id"]


@pytest.mark.parametrize(
    ("name", "read_only", "destructive"),
    [
        ("list_categories", True, None),
        ("get_category", True, None),
        # Updates overwrite fields: not additive-only.
        ("save_category", None, True),
        ("delete_category", None, True),
    ],
)
async def test_category_tools_have_safety_annotations(
    server: Server, name: str, read_only: bool | None, destructive: bool | None
) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is read_only
        assert annotations.destructive_hint is destructive


async def test_save_category_is_not_idempotent(server: Server) -> None:
    # Calling it twice without an id tries to create two categories.
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools["save_category"].annotations
        assert annotations is not None
        assert annotations.idempotent_hint is False


async def test_delete_category_description_warns_it_is_permanent(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}
        description = tools["delete_category"].description or ""
        assert "permanently" in description
        assert "force=true" in description


# --- list_categories ---------------------------------------------------------


@respx.mock
async def test_list_categories_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(
            json=[wp_category()], headers={"X-WP-Total": "1", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("list_categories", {})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["page"] == "1"
        assert params["per_page"] == "10"
        assert params["orderby"] == "name"
        assert params["order"] == "asc"
        assert params["hide_empty"] == "false"
        assert set(params["_fields"].split(",")) == {
            "id",
            "name",
            "slug",
            "description",
            "count",
            "link",
            "parent",
        }
        for absent in ("search", "parent", "post", "include", "slug"):
            assert absent not in params
        assert result.structured_content == {
            "items": [CATEGORY_3_RESULT],
            "page": 1,
            "per_page": 10,
            "total": 1,
            "total_pages": 1,
        }


@respx.mock
async def test_list_categories_passes_filters(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(json=[])

        await mcp_client.call_tool(
            "list_categories",
            {
                "search": "news",
                "parent": 2,
                "post": 42,
                "include": [3, 5],
                "slug": "news",
                "hide_empty": True,
                "orderby": "count",
                "order": "desc",
            },
        )

        params = route.calls.last.request.url.params
        assert params["search"] == "news"
        assert params["parent"] == "2"
        assert params["post"] == "42"
        assert params["include"] == "3,5"
        assert params["slug"] == "news"
        assert params["hide_empty"] == "true"
        assert params["orderby"] == "count"
        assert params["order"] == "desc"


@respx.mock
async def test_list_categories_parent_zero_lists_top_level(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(json=[])

        await mcp_client.call_tool("list_categories", {"parent": 0})

        assert route.calls.last.request.url.params["parent"] == "0"


@respx.mock
async def test_list_categories_empty_include_returns_nothing(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(json=[wp_category()])

        result = await mcp_client.call_tool("list_categories", {"include": []})

        assert not route.called
        assert result.structured_content == {
            "items": [],
            "page": 1,
            "per_page": 10,
            "total": 0,
            "total_pages": 0,
        }


@respx.mock
async def test_list_categories_pagination(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(
            json=[wp_category(id=5), wp_category(id=6)],
            headers={"X-WP-Total": "11", "X-WP-TotalPages": "6"},
        )

        result = await mcp_client.call_tool("list_categories", {"page": 3, "per_page": 2})

        params = route.calls.last.request.url.params
        assert params["page"] == "3"
        assert params["per_page"] == "2"
        assert result.structured_content is not None
        assert [item["id"] for item in result.structured_content["items"]] == [5, 6]
        assert result.structured_content["page"] == 3
        assert result.structured_content["per_page"] == 2
        assert result.structured_content["total"] == 11
        assert result.structured_content["total_pages"] == 6


@pytest.mark.parametrize("arguments", [{"per_page": 0}, {"per_page": 101}, {"parent": -1}])
@respx.mock
async def test_list_categories_rejects_out_of_range(
    server: Server, arguments: dict[str, Any]
) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORIES).respond(json=[])

        result = await mcp_client.call_tool("list_categories", arguments)

        assert result.is_error
        assert not route.called


# --- get_category ------------------------------------------------------------


@respx.mock
async def test_get_category_returns_plain_text(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(CATEGORY_3).respond(json=wp_category())

        result = await mcp_client.call_tool("get_category", {"id": 3})

        assert not result.is_error
        assert "_fields" in route.calls.last.request.url.params
        assert result.structured_content == CATEGORY_3_RESULT


# --- save_category -----------------------------------------------------------


@respx.mock
async def test_save_category_without_id_creates(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORIES).respond(201, json=wp_category(id=9, parent=3))

        result = await mcp_client.call_tool(
            "save_category", {"name": "Releases", "description": "New versions", "parent": 3}
        )

        assert not result.is_error
        assert _body(route) == {"name": "Releases", "description": "New versions", "parent": 3}
        assert result.structured_content is not None
        assert result.structured_content["id"] == 9
        assert result.structured_content["parent"] == 3


@respx.mock
async def test_save_category_with_id_updates_only_given_fields(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORY_3).respond(json=wp_category(slug="updates"))

        result = await mcp_client.call_tool("save_category", {"id": 3, "slug": "updates"})

        assert not result.is_error
        assert _body(route) == {"slug": "updates"}


@respx.mock
async def test_save_category_sends_parent_zero(server: Server) -> None:
    # 0 moves the category to the top level, so it must not be dropped as falsy.
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORY_3).respond(json=wp_category())

        await mcp_client.call_tool("save_category", {"id": 3, "parent": 0, "description": ""})

        assert _body(route) == {"parent": 0, "description": ""}


@respx.mock
async def test_save_category_create_needs_name(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORIES).respond(201, json=wp_category())

        result = await mcp_client.call_tool("save_category", {"slug": "news"})

        assert _error_text(result).endswith("Creating a category needs a name.")
        assert not route.called


@respx.mock
@pytest.mark.parametrize("arguments", [{"name": ""}, {"name": "   "}])
async def test_save_category_create_rejects_blank_name(
    server: Server, arguments: dict[str, Any]
) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORIES).respond(201, json=wp_category())

        result = await mcp_client.call_tool("save_category", arguments)

        assert _error_text(result).endswith("Creating a category needs a name.")
        assert not route.called


@respx.mock
async def test_save_category_update_rejects_blank_name(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(CATEGORY_3).respond(json=wp_category())

        result = await mcp_client.call_tool("save_category", {"id": 3, "name": "  "})

        assert _error_text(result).endswith("A category name can't be blank.")
        assert not route.called


async def test_save_category_update_needs_a_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        result = await mcp_client.call_tool("save_category", {"id": 3})

        assert _error_text(result).endswith("Nothing to update: pass at least one field to change.")


@respx.mock
async def test_save_category_reports_existing_name_with_its_id(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.post(CATEGORIES).respond(
            400,
            json={
                "code": "term_exists",
                "message": "A term with the name provided already exists with this parent.",
                "data": {"status": 400, "term_id": 3},
            },
        )

        result = await mcp_client.call_tool("save_category", {"name": "News"})

        assert _error_text(result).endswith(
            "Invalid request: A term with the name provided already exists with this parent. "
            "(existing id: 3)"
        )


# --- delete_category ---------------------------------------------------------


@respx.mock
async def test_delete_category_without_force_deletes_nothing(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(CATEGORY_3).respond(json={"deleted": True, "previous": {}})

        result = await mcp_client.call_tool("delete_category", {"id": 3})

        assert "force=true" in _error_text(result)
        assert not route.called


@respx.mock
async def test_delete_category_force_deletes_permanently(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(CATEGORY_3).respond(json={"deleted": True, "previous": wp_category()})

        result = await mcp_client.call_tool("delete_category", {"id": 3, "force": True})

        assert route.calls.last.request.url.params["force"] == "true"
        assert result.structured_content == {"id": 3, "name": "News & Events", "result": "deleted"}


# --- error mapping through the tools -----------------------------------------


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "url"),
    [
        ("list_categories", {}, "GET", CATEGORIES),
        ("get_category", {"id": 3}, "GET", CATEGORY_3),
        ("save_category", {"id": 3, "name": "x"}, "POST", CATEGORY_3),
        ("delete_category", {"id": 3, "force": True}, "DELETE", CATEGORY_3),
    ],
)
@respx.mock
async def test_category_tools_report_auth_failure(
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
        ("get_category", {"id": 3}, "GET"),
        ("save_category", {"id": 3, "name": "x"}, "POST"),
        ("delete_category", {"id": 3, "force": True}, "DELETE"),
    ],
)
@respx.mock
async def test_category_tools_report_missing_category(
    server: Server, tool: str, arguments: dict[str, Any], method: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=CATEGORY_3).respond(
            404,
            json={
                "code": "rest_term_invalid",
                "message": "Term does not exist.",
                "data": {"status": 404},
            },
        )

        result = await mcp_client.call_tool(tool, arguments)

        assert _error_text(result).endswith("Not found: Term does not exist.")


@respx.mock
async def test_category_tools_report_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(CATEGORIES).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("list_categories", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
