import json
from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_tag

TAGS = f"{API_URL}/tags"
TAG_7 = f"{TAGS}/7"

TAG_7_RESULT: dict[str, Any] = {
    "id": 7,
    "name": "Python & Tools",
    "slug": "python",
    "description": "Posts about Python & tooling",
    "count": 3,
    "link": "https://wp.test/tag/python/",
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


async def test_tag_tools_are_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        assert {"list_tags", "get_tag", "save_tag", "delete_tag"} <= set(tools)
        assert set(tools["list_tags"].input_schema["properties"]) == {
            "search",
            "post",
            "include",
            "slug",
            "hide_empty",
            "orderby",
            "order",
            "page",
            "per_page",
        }
        assert set(tools["get_tag"].input_schema["properties"]) == {"id"}
        assert tools["get_tag"].input_schema["required"] == ["id"]
        assert set(tools["save_tag"].input_schema["properties"]) == {
            "id",
            "name",
            "slug",
            "description",
        }
        assert "required" not in tools["save_tag"].input_schema
        assert set(tools["delete_tag"].input_schema["properties"]) == {"id", "force"}
        assert tools["delete_tag"].input_schema["required"] == ["id"]


@pytest.mark.parametrize(
    ("name", "read_only", "destructive"),
    [
        ("list_tags", True, None),
        ("get_tag", True, None),
        # Updates overwrite fields: not additive-only.
        ("save_tag", None, True),
        ("delete_tag", None, True),
    ],
)
async def test_tag_tools_have_safety_annotations(
    server: Server, name: str, read_only: bool | None, destructive: bool | None
) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is read_only
        assert annotations.destructive_hint is destructive


async def test_save_tag_is_not_idempotent(server: Server) -> None:
    # Calling it twice without an id tries to create two tags.
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools["save_tag"].annotations
        assert annotations is not None
        assert annotations.idempotent_hint is False


async def test_delete_tag_description_warns_it_is_permanent(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}
        description = tools["delete_tag"].description or ""
        assert "permanently" in description
        assert "force=true" in description


# --- list_tags ---------------------------------------------------------


@respx.mock
async def test_list_tags_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAGS).respond(
            json=[wp_tag()], headers={"X-WP-Total": "1", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("list_tags", {})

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
        }
        for absent in ("search", "post", "include", "slug"):
            assert absent not in params
        assert result.structured_content == {
            "items": [TAG_7_RESULT],
            "page": 1,
            "per_page": 10,
            "total": 1,
            "total_pages": 1,
        }


@respx.mock
async def test_list_tags_passes_filters(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAGS).respond(json=[])

        await mcp_client.call_tool(
            "list_tags",
            {
                "search": "py",
                "post": 42,
                "include": [7, 8],
                "slug": "python",
                "hide_empty": True,
                "orderby": "count",
                "order": "desc",
            },
        )

        params = route.calls.last.request.url.params
        assert params["search"] == "py"
        assert params["post"] == "42"
        assert params["include"] == "7,8"
        assert params["slug"] == "python"
        assert params["hide_empty"] == "true"
        assert params["orderby"] == "count"
        assert params["order"] == "desc"


@respx.mock
async def test_list_tags_empty_include_returns_nothing(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAGS).respond(json=[wp_tag()])

        result = await mcp_client.call_tool("list_tags", {"include": []})

        assert not route.called
        assert result.structured_content == {
            "items": [],
            "page": 1,
            "per_page": 10,
            "total": 0,
            "total_pages": 0,
        }


@respx.mock
async def test_list_tags_pagination(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAGS).respond(
            json=[wp_tag(id=5), wp_tag(id=6)],
            headers={"X-WP-Total": "11", "X-WP-TotalPages": "6"},
        )

        result = await mcp_client.call_tool("list_tags", {"page": 3, "per_page": 2})

        params = route.calls.last.request.url.params
        assert params["page"] == "3"
        assert params["per_page"] == "2"
        assert result.structured_content is not None
        assert [item["id"] for item in result.structured_content["items"]] == [5, 6]
        assert result.structured_content["page"] == 3
        assert result.structured_content["per_page"] == 2
        assert result.structured_content["total"] == 11
        assert result.structured_content["total_pages"] == 6


@pytest.mark.parametrize("arguments", [{"per_page": 0}, {"per_page": 101}, {"post": 0}])
@respx.mock
async def test_list_tags_rejects_out_of_range(server: Server, arguments: dict[str, Any]) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAGS).respond(json=[])

        result = await mcp_client.call_tool("list_tags", arguments)

        assert result.is_error
        assert not route.called


# --- get_tag ------------------------------------------------------------


@respx.mock
async def test_get_tag_returns_plain_text(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(TAG_7).respond(json=wp_tag())

        result = await mcp_client.call_tool("get_tag", {"id": 7})

        assert not result.is_error
        assert "_fields" in route.calls.last.request.url.params
        assert result.structured_content == TAG_7_RESULT


# --- save_tag -----------------------------------------------------------


@respx.mock
async def test_save_tag_without_id_creates(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(TAGS).respond(201, json=wp_tag(id=9))

        result = await mcp_client.call_tool(
            "save_tag", {"name": "Rust", "description": "Posts about Rust"}
        )

        assert not result.is_error
        assert _body(route) == {"name": "Rust", "description": "Posts about Rust"}
        assert result.structured_content is not None
        assert result.structured_content["id"] == 9


@respx.mock
async def test_save_tag_with_id_updates_only_given_fields(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(TAG_7).respond(json=wp_tag(slug="updates"))

        result = await mcp_client.call_tool("save_tag", {"id": 7, "slug": "updates"})

        assert not result.is_error
        assert _body(route) == {"slug": "updates"}


@respx.mock
async def test_save_tag_create_needs_name(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(TAGS).respond(201, json=wp_tag())

        result = await mcp_client.call_tool("save_tag", {"slug": "python"})

        assert _error_text(result).endswith("Creating a tag needs a name.")
        assert not route.called


@respx.mock
@pytest.mark.parametrize("arguments", [{"name": ""}, {"name": "   "}])
async def test_save_tag_create_rejects_blank_name(
    server: Server, arguments: dict[str, Any]
) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(TAGS).respond(201, json=wp_tag())

        result = await mcp_client.call_tool("save_tag", arguments)

        assert _error_text(result).endswith("Creating a tag needs a name.")
        assert not route.called


@respx.mock
async def test_save_tag_update_rejects_blank_name(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(TAG_7).respond(json=wp_tag())

        result = await mcp_client.call_tool("save_tag", {"id": 7, "name": "  "})

        assert _error_text(result).endswith("A tag name can't be blank.")
        assert not route.called


async def test_save_tag_update_needs_a_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        result = await mcp_client.call_tool("save_tag", {"id": 7})

        assert _error_text(result).endswith("Nothing to update: pass at least one field to change.")


@respx.mock
async def test_save_tag_reports_existing_name_with_its_id(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.post(TAGS).respond(
            400,
            json={
                "code": "term_exists",
                "message": "A term with the name provided already exists in this taxonomy.",
                "data": {"status": 400, "term_id": 7},
            },
        )

        result = await mcp_client.call_tool("save_tag", {"name": "Python"})

        assert _error_text(result).endswith(
            "Invalid request: A term with the name provided already exists in this taxonomy. "
            "(existing id: 7)"
        )


# --- delete_tag ---------------------------------------------------------


@respx.mock
async def test_delete_tag_without_force_deletes_nothing(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(TAG_7).respond(json={"deleted": True, "previous": {}})

        result = await mcp_client.call_tool("delete_tag", {"id": 7})

        assert "force=true" in _error_text(result)
        assert not route.called


@respx.mock
async def test_delete_tag_force_deletes_permanently(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(TAG_7).respond(json={"deleted": True, "previous": wp_tag()})

        result = await mcp_client.call_tool("delete_tag", {"id": 7, "force": True})

        assert route.calls.last.request.url.params["force"] == "true"
        assert result.structured_content == {"id": 7, "name": "Python & Tools", "result": "deleted"}


# --- error mapping through the tools -----------------------------------------


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "url"),
    [
        ("list_tags", {}, "GET", TAGS),
        ("get_tag", {"id": 7}, "GET", TAG_7),
        ("save_tag", {"id": 7, "name": "x"}, "POST", TAG_7),
        ("delete_tag", {"id": 7, "force": True}, "DELETE", TAG_7),
    ],
)
@respx.mock
async def test_tag_tools_report_auth_failure(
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
        ("get_tag", {"id": 7}, "GET"),
        ("save_tag", {"id": 7, "name": "x"}, "POST"),
        ("delete_tag", {"id": 7, "force": True}, "DELETE"),
    ],
)
@respx.mock
async def test_tag_tools_report_missing_tag(
    server: Server, tool: str, arguments: dict[str, Any], method: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=TAG_7).respond(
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
async def test_tag_tools_report_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(TAGS).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("list_tags", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
