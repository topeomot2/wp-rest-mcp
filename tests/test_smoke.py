import os
from pathlib import Path

import pytest
from mcp import Client
from pydantic import ValidationError

from wp_rest_mcp.server import SERVER_NAME, create_server
from wp_rest_mcp.settings import Settings


async def test_server_lists_all_tools(settings: Settings) -> None:
    async with Client(create_server(settings)) as client:
        result = await client.list_tools()
    assert sorted(tool.name for tool in result.tools) == [
        "delete_category",
        "delete_media",
        "delete_page",
        "delete_post",
        "delete_tag",
        "get_category",
        "get_current_user",
        "get_media",
        "get_page",
        "get_post",
        "get_tag",
        "list_categories",
        "list_media",
        "list_pages",
        "list_posts",
        "list_tags",
        "save_category",
        "save_page",
        "save_post",
        "save_tag",
        "search_site",
        "update_media",
        "upload_media",
    ]


def test_server_name() -> None:
    assert create_server().name == SERVER_NAME


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WP_URL", "https://example.com")
    monkeypatch.setenv("WP_USERNAME", "admin")
    monkeypatch.setenv("WP_APP_PASSWORD", "abcd efgh ijkl mnop")
    settings = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert str(settings.url) == "https://example.com/"
    assert settings.username == "admin"
    assert settings.app_password.get_secret_value() == "abcd efgh ijkl mnop"
    assert "abcd" not in repr(settings)


def test_settings_missing_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("WP_URL", "WP_USERNAME", "WP_APP_PASSWORD"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # pyright: ignore[reportCallIssue]


def test_upload_settings_defaults(settings: Settings) -> None:
    assert settings.max_upload_mb == 50
    assert settings.upload_timeout == 300
    assert settings.upload_dirs == []


def test_upload_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WP_URL", "https://example.com")
    monkeypatch.setenv("WP_USERNAME", "admin")
    monkeypatch.setenv("WP_APP_PASSWORD", "x")
    monkeypatch.setenv("WP_MAX_UPLOAD_MB", "8")
    monkeypatch.setenv("WP_UPLOAD_DIRS", f"/srv/pics{os.pathsep} ~/Pictures {os.pathsep}")
    settings = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert settings.max_upload_mb == 8
    assert settings.upload_dirs == [Path("/srv/pics"), Path("~/Pictures")]


def test_max_upload_mb_must_be_positive(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WP_URL", "https://example.com")
    monkeypatch.setenv("WP_USERNAME", "admin")
    monkeypatch.setenv("WP_APP_PASSWORD", "x")
    monkeypatch.setenv("WP_MAX_UPLOAD_MB", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
