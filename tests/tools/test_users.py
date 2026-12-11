from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_user_me

ME = f"{API_URL}/users/me"

ME_FIELDS = "id,username,name,email,slug,link,description,roles,locale,registered_date,capabilities"


def _error_text(result: CallToolResult) -> str:
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


# --- registration and schema -------------------------------------------------


async def test_get_current_user_is_registered_read_only_without_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        tool = tools["get_current_user"]
        assert tool.input_schema.get("properties", {}) == {}
        assert "required" not in tool.input_schema
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True


# --- success path ------------------------------------------------------------


@respx.mock
async def test_get_current_user_returns_compact_user(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(ME).respond(200, json=wp_user_me())

        result = await mcp_client.call_tool("get_current_user", {})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert params["context"] == "edit"
        assert params["_fields"] == ME_FIELDS
        assert result.structured_content == {
            "id": 1,
            "username": "admin",
            "name": "Site Admin",
            "email": "admin@example.com",
            "slug": "admin",
            "link": "https://wp.test/author/admin/",
            "description": "Runs the site & writes the news.",
            "roles": ["administrator"],
            "locale": "en_US",
            "registered_date": "2026-12-10T22:13:35+00:00",
            # Granted curated caps only, in the fixed order; no role names, levels or
            # false entries (delete_published_posts is false in the payload).
            "capabilities": [
                "edit_posts",
                "publish_posts",
                "edit_published_posts",
                "edit_others_posts",
                "delete_posts",
                "edit_pages",
                "publish_pages",
                "edit_others_pages",
                "delete_pages",
                "upload_files",
                "manage_categories",
            ],
        }


@respx.mock
async def test_get_current_user_subscriber_has_no_content_capabilities(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(ME).respond(
            200,
            json=wp_user_me(
                roles=["subscriber"],
                capabilities={"read": True, "level_0": True, "subscriber": True},
            ),
        )

        result = await mcp_client.call_tool("get_current_user", {})

        assert result.structured_content is not None
        assert result.structured_content["roles"] == ["subscriber"]
        assert result.structured_content["capabilities"] == []


# --- error mapping -----------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (
            401,
            {"code": "rest_not_logged_in", "message": "x", "data": {"status": 401}},
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD.",
        ),
        (
            403,
            {
                "code": "rest_forbidden_context",
                "message": "Sorry, you are not allowed to edit this user.",
                "data": {"status": 403},
            },
            "Permission denied: Sorry, you are not allowed to edit this user. "
            "(rest_forbidden_context)",
        ),
        (
            404,
            {
                "code": "rest_no_route",
                "message": "No route was found matching the URL and request method.",
                "data": {"status": 404},
            },
            "Not found: No route was found matching the URL and request method.",
        ),
    ],
)
@respx.mock
async def test_get_current_user_maps_errors(
    server: Server, status: int, body: dict[str, Any], expected: str
) -> None:
    async with Client(server) as mcp_client:
        respx.get(ME).respond(status, json=body)

        result = await mcp_client.call_tool("get_current_user", {})

        assert _error_text(result).endswith(expected)


@respx.mock
async def test_get_current_user_reports_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(ME).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("get_current_user", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )


@respx.mock
async def test_get_current_user_reports_missing_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        payload = wp_user_me()
        del payload["email"]
        respx.get(ME).respond(200, json=payload)

        result = await mcp_client.call_tool("get_current_user", {})

        assert _error_text(result).endswith(
            "Unexpected response from WordPress: users/me has no 'email' field."
        )
