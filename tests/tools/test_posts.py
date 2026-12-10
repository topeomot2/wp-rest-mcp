import json
from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_post

POST_42 = f"{API_URL}/posts/42"


def _error_text(result: CallToolResult) -> str:
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def _body(route: respx.Route) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(route.calls.last.request.content)
    return body


# --- registration and schema -------------------------------------------------


async def test_post_tools_are_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        assert {"list_posts", "get_post", "save_post", "delete_post"} <= set(tools)
        assert set(tools["list_posts"].input_schema["properties"]) == {
            "search",
            "status",
            "categories",
            "tags",
            "author",
            "after",
            "before",
            "orderby",
            "order",
            "page",
            "per_page",
        }
        assert set(tools["get_post"].input_schema["properties"]) == {"id", "content_format"}
        assert tools["get_post"].input_schema["required"] == ["id"]
        assert set(tools["save_post"].input_schema["properties"]) == {
            "id",
            "title",
            "content",
            "excerpt",
            "status",
            "slug",
            "categories",
            "tags",
            "featured_media",
            "date",
        }
        assert "required" not in tools["save_post"].input_schema
        assert set(tools["delete_post"].input_schema["properties"]) == {"id", "force"}


@pytest.mark.parametrize(
    ("name", "read_only", "destructive"),
    [
        ("list_posts", True, None),
        ("get_post", True, None),
        # Updates overwrite fields and replace category/tag lists: not additive-only.
        ("save_post", None, True),
        ("delete_post", None, True),
    ],
)
async def test_post_tools_have_safety_annotations(
    server: Server, name: str, read_only: bool | None, destructive: bool | None
) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is read_only
        assert annotations.destructive_hint is destructive


async def test_save_post_is_not_idempotent(server: Server) -> None:
    # Calling it twice without an id creates two posts.
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools["save_post"].annotations
        assert annotations is not None
        assert annotations.idempotent_hint is False


async def test_every_param_is_described(server: Server) -> None:
    async with Client(server) as mcp_client:
        for tool in (await mcp_client.list_tools()).tools:
            for name, schema in tool.input_schema["properties"].items():
                assert schema.get("description"), f"{tool.name}.{name} has no description"


async def test_delete_description_warns_about_force(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}
        description = tools["delete_post"].description or ""
        assert "trash" in description
        assert "permanently" in description


# --- list_posts --------------------------------------------------------------


@respx.mock
async def test_list_posts_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(f"{API_URL}/posts").respond(
            json=[wp_post()], headers={"X-WP-Total": "1", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("list_posts", {})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["page"] == "1"
        assert params["per_page"] == "10"
        assert params["status"] == "publish"
        assert params["orderby"] == "date"
        assert params["order"] == "desc"
        assert "content" not in params["_fields"].split(",")
        assert "search" not in params
        assert result.structured_content == {
            "items": [
                {
                    "id": 42,
                    "title": "Hello “World”",
                    "status": "publish",
                    "date": "2026-11-30T09:15:00",
                    "modified": "2026-12-01T10:00:00",
                    "link": "https://wp.test/hello-world/",
                    "excerpt": "A short & sweet intro…",
                    "author": 1,
                    "categories": [3],
                    "tags": [7, 8],
                }
            ],
            "page": 1,
            "per_page": 10,
            "total": 1,
            "total_pages": 1,
        }


@respx.mock
async def test_list_posts_passes_filters(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(f"{API_URL}/posts").respond(json=[])

        await mcp_client.call_tool(
            "list_posts",
            {
                "search": "launch",
                "status": "draft",
                "categories": [3, 4],
                "tags": [7],
                "author": 2,
                "after": "2026-01-01T00:00:00",
                "before": "2026-12-31T00:00:00",
                "orderby": "title",
                "order": "asc",
            },
        )

        params = route.calls.last.request.url.params
        assert params["search"] == "launch"
        assert params["status"] == "draft"
        assert params["categories"] == "3,4"
        assert params["tags"] == "7"
        assert params["author"] == "2"
        assert params["after"] == "2026-01-01T00:00:00"
        assert params["before"] == "2026-12-31T00:00:00"
        assert params["orderby"] == "title"
        assert params["order"] == "asc"


@respx.mock
async def test_list_posts_pagination(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(f"{API_URL}/posts").respond(
            json=[wp_post(id=5), wp_post(id=6)],
            headers={"X-WP-Total": "11", "X-WP-TotalPages": "6"},
        )

        result = await mcp_client.call_tool("list_posts", {"page": 3, "per_page": 2})

        params = route.calls.last.request.url.params
        assert (params["page"], params["per_page"]) == ("3", "2")
        content = result.structured_content
        assert content is not None
        assert [item["id"] for item in content["items"]] == [5, 6]
        assert (content["page"], content["per_page"]) == (3, 2)
        assert (content["total"], content["total_pages"]) == (11, 6)


@pytest.mark.parametrize("per_page", [0, 101])
@respx.mock
async def test_list_posts_rejects_per_page_out_of_range(server: Server, per_page: int) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(f"{API_URL}/posts")

        result = await mcp_client.call_tool("list_posts", {"per_page": per_page})

        assert result.is_error
        assert not route.called


# --- get_post ----------------------------------------------------------------


@respx.mock
async def test_get_post_returns_plain_text(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(POST_42).respond(json=wp_post())

        result = await mcp_client.call_tool("get_post", {"id": 42})

        assert "context" not in route.calls.last.request.url.params
        assert result.structured_content == {
            "id": 42,
            "title": "Hello “World”",
            "status": "publish",
            "date": "2026-11-30T09:15:00",
            "modified": "2026-12-01T10:00:00",
            "link": "https://wp.test/hello-world/",
            "excerpt": "A short & sweet intro…",
            "author": 1,
            "categories": [3],
            "tags": [7, 8],
            "slug": "hello-world",
            "content": "First paragraph. Second.",
            "featured_media": 0,
        }


@respx.mock
async def test_get_post_raw_uses_edit_context(server: Server) -> None:
    async with Client(server) as mcp_client:
        raw = "<!-- wp:paragraph -->\n<p>First</p>\n<!-- /wp:paragraph -->"
        post = wp_post()
        post["content"] = {"raw": raw, "rendered": "<p>First</p>", "protected": False}
        route = respx.get(POST_42).respond(json=post)

        result = await mcp_client.call_tool("get_post", {"id": 42, "content_format": "raw"})

        assert route.calls.last.request.url.params["context"] == "edit"
        assert result.structured_content is not None
        assert result.structured_content["content"] == raw


# --- save_post ---------------------------------------------------------------


@respx.mock
async def test_save_post_without_id_creates(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(f"{API_URL}/posts").respond(201, json=wp_post(id=99, status="draft"))

        result = await mcp_client.call_tool(
            "save_post", {"title": "New", "content": "<p>Body</p>", "categories": [3]}
        )

        assert _body(route) == {"title": "New", "content": "<p>Body</p>", "categories": [3]}
        assert result.structured_content is not None
        assert result.structured_content["id"] == 99
        assert result.structured_content["status"] == "draft"


@respx.mock
async def test_save_post_with_id_updates_only_given_fields(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(POST_42).respond(json=wp_post(status="publish"))

        result = await mcp_client.call_tool("save_post", {"id": 42, "status": "publish"})

        assert _body(route) == {"status": "publish"}
        assert result.structured_content is not None
        assert result.structured_content["id"] == 42


@respx.mock
async def test_save_post_create_needs_title_or_content(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(f"{API_URL}/posts")

        result = await mcp_client.call_tool("save_post", {"status": "draft"})

        assert _error_text(result).endswith("Creating a post needs a title or content.")
        assert not route.called


@respx.mock
async def test_save_post_update_needs_a_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(POST_42)

        result = await mcp_client.call_tool("save_post", {"id": 42})

        assert _error_text(result).endswith("Nothing to update: pass at least one field to change.")
        assert not route.called


# --- delete_post -------------------------------------------------------------


@respx.mock
async def test_delete_post_trashes_by_default(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(POST_42).respond(json=wp_post(status="trash"))

        result = await mcp_client.call_tool("delete_post", {"id": 42})

        assert "force" not in route.calls.last.request.url.params
        assert result.structured_content == {
            "id": 42,
            "title": "Hello “World”",
            "result": "trashed",
        }


@respx.mock
async def test_delete_post_force_deletes_permanently(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(POST_42).respond(json={"deleted": True, "previous": wp_post()})

        result = await mcp_client.call_tool("delete_post", {"id": 42, "force": True})

        assert route.calls.last.request.url.params["force"] == "true"
        assert result.structured_content == {
            "id": 42,
            "title": "Hello “World”",
            "result": "deleted",
        }


# --- error mapping through the tools -----------------------------------------


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "url"),
    [
        ("list_posts", {}, "GET", f"{API_URL}/posts"),
        ("get_post", {"id": 42}, "GET", POST_42),
        ("save_post", {"id": 42, "title": "x"}, "POST", POST_42),
        ("delete_post", {"id": 42}, "DELETE", POST_42),
    ],
)
@respx.mock
async def test_tools_report_auth_failure(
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
        ("get_post", {"id": 42}, "GET"),
        ("save_post", {"id": 42, "title": "x"}, "POST"),
        ("delete_post", {"id": 42}, "DELETE"),
    ],
)
@respx.mock
async def test_tools_report_missing_post(
    server: Server, tool: str, arguments: dict[str, Any], method: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=POST_42).respond(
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
async def test_tools_report_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(f"{API_URL}/posts").mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("list_posts", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
