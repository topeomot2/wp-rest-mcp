"""MCP server entry point. No tools are registered yet."""

from importlib.metadata import version

from mcp.server import MCPServer

SERVER_NAME = "wp-rest-mcp"


def create_server() -> MCPServer:
    """Build the MCP server instance."""
    return MCPServer(
        name=SERVER_NAME,
        version=version("wp-rest-mcp"),
        instructions="Tools for working with a WordPress site through its REST API.",
    )


def main() -> None:
    """Console-script entry point: run the server over stdio."""
    create_server().run()
