from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_search_result, wp_term_search_result

SEARCH = f"{API_URL}/search"


def _error_text(result: CallToolResult) -> str:
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


# --- registration and schema -------------------------------------------------


async def test_search_site_is_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        schema = tools["search_site"].input_schema
        assert set(schema["properties"]) == {
            "query",
            "type",
            "subtypes",
            "exclude",
            "page",
            "per_page",
        }
        assert schema["required"] == ["query"]
        for name, prop in schema["properties"].items():
            assert prop.get("description"), name


async def test_search_site_is_read_only(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools["search_site"].annotations
        assert annotations is not None
        assert annotations.read_only_hint is True


# --- requests ----------------------------------------------------------------


@respx.mock
async def test_search_site_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(
            json=[wp_search_result()], headers={"X-WP-Total": "1", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("search_site", {"query": "hello"})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["search"] == "hello"
        assert params["type"] == "post"
        assert params["page"] == "1"
        assert params["per_page"] == "10"
        assert set(params["_fields"].split(",")) == {"id", "title", "url", "type", "subtype"}
        assert "subtype" not in params
        assert "exclude" not in params


@respx.mock
async def test_search_site_passes_subtypes_and_exclude(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(json=[])

        await mcp_client.call_tool(
            "search_site", {"query": "hello", "subtypes": ["post", "page"], "exclude": [1, 2]}
        )

        params = route.calls.last.request.url.params
        assert params["subtype"] == "post,page"
        assert params["exclude"] == "1,2"


@respx.mock
async def test_search_site_searches_terms(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(
            json=[wp_term_search_result(), wp_term_search_result(id=5, type="post_tag")]
        )

        result = await mcp_client.call_tool(
            "search_site", {"query": "news", "type": "term", "subtypes": ["category", "post_tag"]}
        )

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["type"] == "term"
        assert params["subtype"] == "category,post_tag"
        assert result.structured_content is not None
        assert result.structured_content["items"] == [
            {
                "id": 3,
                "title": "News & Events",
                "url": "https://wp.test/category/news/",
                "type": "term",
                "subtype": "category",
            },
            {
                "id": 5,
                "title": "News & Events",
                "url": "https://wp.test/category/news/",
                "type": "term",
                "subtype": "post_tag",
            },
        ]


@respx.mock
async def test_search_site_empty_exclude_sends_no_exclude(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(json=[])

        await mcp_client.call_tool("search_site", {"query": "hello", "exclude": []})

        assert "exclude" not in route.calls.last.request.url.params


# --- results -----------------------------------------------------------------


@respx.mock
async def test_search_site_returns_compact_plain_text_hits(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(SEARCH).respond(
            json=[wp_search_result(), wp_search_result(id=7, subtype="product")],
            headers={"X-WP-Total": "2", "X-WP-TotalPages": "1"},
        )

        result = await mcp_client.call_tool("search_site", {"query": "hello"})

        assert result.structured_content == {
            "items": [
                {
                    "id": 42,
                    "title": "Hello “World”",
                    "url": "https://wp.test/2026/01/15/hello-world/",
                    "type": "post",
                    "subtype": "post",
                },
                {
                    "id": 7,
                    "title": "Hello “World”",
                    "url": "https://wp.test/2026/01/15/hello-world/",
                    "type": "post",
                    "subtype": "product",
                },
            ],
            "page": 1,
            "per_page": 10,
            "total": 2,
            "total_pages": 1,
        }


@respx.mock
async def test_search_site_paginates(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(
            json=[wp_search_result()], headers={"X-WP-Total": "5", "X-WP-TotalPages": "3"}
        )

        result = await mcp_client.call_tool(
            "search_site", {"query": "hello", "page": 3, "per_page": 2}
        )

        params = route.calls.last.request.url.params
        assert params["page"] == "3"
        assert params["per_page"] == "2"
        assert result.structured_content is not None
        assert result.structured_content["page"] == 3
        assert result.structured_content["per_page"] == 2
        assert result.structured_content["total"] == 5
        assert result.structured_content["total_pages"] == 3


# --- validation --------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments",
    [
        {"query": ""},
        {"query": "x", "per_page": 0},
        {"query": "x", "per_page": 101},
        {"query": "x", "page": 0},
        {"query": "x", "type": "post-format"},
        {"query": "x", "subtypes": ["product"]},
    ],
)
@respx.mock
async def test_search_site_rejects_bad_arguments(server: Server, arguments: dict[str, Any]) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(json=[])

        result = await mcp_client.call_tool("search_site", arguments)

        assert result.is_error
        assert not route.called


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (
            {"query": "x", "subtypes": ["category", "post_tag"]},
            "subtypes category, post_tag need type 'term'.",
        ),
        (
            {"query": "x", "type": "term", "subtypes": ["post", "category"]},
            "subtype post needs type 'post'.",
        ),
    ],
)
@respx.mock
async def test_search_site_rejects_subtype_type_mismatch(
    server: Server, arguments: dict[str, Any], message: str
) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(SEARCH).respond(json=[])

        result = await mcp_client.call_tool("search_site", arguments)

        assert _error_text(result).endswith(message)
        assert not route.called


# --- error mapping -----------------------------------------------------------


@respx.mock
async def test_search_site_reports_auth_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(SEARCH).respond(
            401, json={"code": "rest_not_logged_in", "message": "x", "data": {"status": 401}}
        )

        result = await mcp_client.call_tool("search_site", {"query": "x"})

        assert _error_text(result).endswith(
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD."
        )


@respx.mock
async def test_search_site_reports_missing_route(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(SEARCH).respond(
            404,
            json={
                "code": "rest_no_route",
                "message": "No route was found matching the URL and request method.",
                "data": {"status": 404},
            },
        )

        result = await mcp_client.call_tool("search_site", {"query": "x"})

        assert _error_text(result).endswith(
            "Not found: No route was found matching the URL and request method."
        )


@respx.mock
async def test_search_site_reports_invalid_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(SEARCH).respond(
            400,
            json={
                "code": "rest_invalid_param",
                "message": "Invalid parameter(s): subtype",
                "data": {"status": 400, "params": {"subtype": "subtype[0] is not one of post."}},
            },
        )

        result = await mcp_client.call_tool("search_site", {"query": "x"})

        assert _error_text(result).endswith(
            "Invalid request: Invalid parameter(s): subtype "
            "(subtype: subtype[0] is not one of post.)"
        )


@respx.mock
async def test_search_site_reports_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(SEARCH).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("search_site", {"query": "x"})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
