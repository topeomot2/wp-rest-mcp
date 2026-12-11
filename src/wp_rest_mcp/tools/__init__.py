"""Tool registration. Each resource module exposes ``register(server)``."""

from mcp.server import MCPServer

from wp_rest_mcp.context import AppContext
from wp_rest_mcp.tools import categories, media, pages, posts, search, tags, users


def register_all(server: MCPServer[AppContext]) -> None:
    """Register every resource's tools on the server."""
    posts.register(server)
    pages.register(server)
    categories.register(server)
    tags.register(server)
    media.register(server)
    search.register(server)
    users.register(server)
