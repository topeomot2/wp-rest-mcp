"""User tools: get_current_user (users/me)."""

from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.users import ME_FIELDS, CurrentUser, current_user_from_wp

Ctx = Context[AppContext, Any]


def register(server: MCPServer[AppContext]) -> None:
    """Register the user tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_current_user(ctx: Ctx) -> CurrentUser:
        """Get the WordPress user these credentials sign in as: id, username, display name,
        email, roles and which content actions they're allowed (publish posts, edit pages,
        upload media, manage categories and tags). Use the id as author in list_posts.
        Also a quick way to check the site connection and credentials work.
        """
        data = await get_client(ctx).get(
            "/users/me", params={"context": "edit", "_fields": ",".join(ME_FIELDS)}
        )
        try:
            return current_user_from_wp(data)
        except KeyError as exc:
            raise ToolError(
                f"Unexpected response from WordPress: users/me has no {exc.args[0]!r} field."
            ) from exc
