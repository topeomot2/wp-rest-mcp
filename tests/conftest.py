from collections.abc import AsyncIterator

import pytest
from mcp.server import MCPServer

from wp_rest_mcp.client import WordPressClient
from wp_rest_mcp.context import AppContext
from wp_rest_mcp.server import create_server
from wp_rest_mcp.settings import Settings

SITE_URL = "https://wp.test"
API_URL = f"{SITE_URL}/wp-json/wp/v2"
APP_PASSWORD = "abcd efgh ijkl mnop"


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("WP_URL", SITE_URL)
    monkeypatch.setenv("WP_USERNAME", "admin")
    monkeypatch.setenv("WP_APP_PASSWORD", APP_PASSWORD)
    monkeypatch.setenv("WP_TIMEOUT", "7.5")
    return Settings(_env_file=None)  # pyright: ignore[reportCallIssue]


@pytest.fixture
async def wp_client(settings: Settings) -> AsyncIterator[WordPressClient]:
    async with WordPressClient.from_settings(settings) as client:
        yield client


Server = MCPServer[AppContext]


@pytest.fixture
def server(settings: Settings) -> Server:
    """A server wired to the test settings.

    Open it with ``async with Client(server)`` inside the test: an async fixture would
    enter and exit the client's task group in different tasks.
    """
    return create_server(settings)
