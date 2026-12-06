"""wp-rest-mcp: a local MCP server for the WordPress REST API."""

from wp_rest_mcp.server import create_server, main

__all__ = ["create_server", "main"]
