"""Helpers shared by the tool tests."""

import json
from typing import Any

import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent, Tool


def error_text(result: CallToolResult) -> str:
    """The text of a tool error result; fails the test if the call succeeded."""
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def request_body(route: respx.Route) -> dict[str, Any]:
    """The JSON body of the last request the route received."""
    body: dict[str, Any] = json.loads(route.calls.last.request.content)
    return body


async def list_tools_by_name(client: Client) -> dict[str, Tool]:
    """The server's tools, keyed by name."""
    return {tool.name: tool for tool in (await client.list_tools()).tools}
