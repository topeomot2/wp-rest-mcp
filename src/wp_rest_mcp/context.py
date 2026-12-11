"""Server lifespan: one shared WordPress client per running server."""

from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from wp_rest_mcp.client import WordPressClient
from wp_rest_mcp.settings import Settings, get_settings


@dataclass(frozen=True)
class AppContext:
    """Objects that live as long as the server, shared by every tool call."""

    client: WordPressClient
    settings: Settings


Lifespan = Callable[[MCPServer[AppContext]], AbstractAsyncContextManager[AppContext]]


def make_lifespan(settings: Settings | None = None) -> Lifespan:
    """Build a lifespan that opens the client on startup and closes it on shutdown.

    Settings are resolved at startup, so ``create_server()`` itself never reads the
    environment. Pass ``settings`` explicitly in tests.
    """

    @asynccontextmanager
    async def lifespan(_server: MCPServer[AppContext]) -> AsyncGenerator[AppContext]:
        resolved = settings or get_settings()
        async with WordPressClient.from_settings(resolved) as client:
            yield AppContext(client=client, settings=resolved)

    return lifespan


def get_client(ctx: Context[AppContext, Any]) -> WordPressClient:
    """Return the shared WordPress client for the current request."""
    return ctx.request_context.lifespan_context.client


def get_app_settings(ctx: Context[AppContext, Any]) -> Settings:
    """Return the settings the server was started with."""
    return ctx.request_context.lifespan_context.settings
