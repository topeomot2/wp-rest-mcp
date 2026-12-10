"""MCP server entry point: wires settings, the shared client and the tools together."""

from importlib.metadata import version

from mcp.server import MCPServer

from wp_rest_mcp.context import AppContext, make_lifespan
from wp_rest_mcp.settings import Settings
from wp_rest_mcp.tools import register_all

SERVER_NAME = "wp-rest-mcp"


def create_server(settings: Settings | None = None) -> MCPServer[AppContext]:
    """Build the MCP server. Settings are read from the environment at startup if not given."""
    server = MCPServer(
        name=SERVER_NAME,
        version=version("wp-rest-mcp"),
        instructions="Tools for working with a WordPress site through its REST API.",
        lifespan=make_lifespan(settings),
    )
    register_all(server)
    return server


def main() -> None:
    """Console-script entry point: run the server over stdio."""
    create_server().run()
