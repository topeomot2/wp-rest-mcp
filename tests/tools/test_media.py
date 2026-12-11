import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from mcp import Client
from mcp_types import CallToolResult, TextContent

from tests.conftest import API_URL, Server
from tests.payloads import wp_media, wp_pdf
from wp_rest_mcp.server import create_server
from wp_rest_mcp.settings import Settings

MEDIA = f"{API_URL}/media"
MEDIA_30 = f"{MEDIA}/30"
PNG = b"\x89PNG\r\n\x1a\nfake-image-bytes"

SUMMARY_30: dict[str, Any] = {
    "id": 30,
    "title": "Sunset & Sea",
    "media_type": "image",
    "mime_type": "image/png",
    "date": "2026-12-05T14:00:00",
    "source_url": "https://wp.test/wp-content/uploads/2026/12/sunset.png",
    "alt_text": "Orange sky over the sea",
    "post": 42,
    "width": 1600,
    "height": 900,
}
MEDIA_30_RESULT: dict[str, Any] = {
    **SUMMARY_30,
    "slug": "sunset",
    "author": 1,
    "link": "https://wp.test/sunset/",
    "caption": "Taken at dusk",
    "description": "A calm evening.",
    "filesize": 204800,
    "sizes": [
        {
            "name": "thumbnail",
            "width": 150,
            "height": 150,
            "url": "https://wp.test/wp-content/uploads/2026/12/sunset-150x150.png",
        },
        {
            "name": "full",
            "width": 1600,
            "height": 900,
            "url": "https://wp.test/wp-content/uploads/2026/12/sunset.png",
        },
    ],
}


def _error_text(result: CallToolResult) -> str:
    assert result.is_error
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def _body(route: respx.Route) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(route.calls.last.request.content)
    return body


@pytest.fixture
def png_file(tmp_path: Path) -> Path:
    path = tmp_path / "sunset.png"
    path.write_bytes(PNG)
    return path


# --- registration and schema -------------------------------------------------


async def test_media_tools_are_registered_with_expected_params(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        assert set(tools["list_media"].input_schema["properties"]) == {
            "search",
            "media_type",
            "mime_type",
            "parent",
            "author",
            "after",
            "before",
            "orderby",
            "order",
            "page",
            "per_page",
        }
        assert set(tools["get_media"].input_schema["properties"]) == {"id"}
        assert tools["get_media"].input_schema["required"] == ["id"]
        assert set(tools["upload_media"].input_schema["properties"]) == {
            "file_path",
            "filename",
            "title",
            "alt_text",
            "caption",
            "description",
            "post",
        }
        assert tools["upload_media"].input_schema["required"] == ["file_path"]
        assert set(tools["update_media"].input_schema["properties"]) == {
            "id",
            "title",
            "alt_text",
            "caption",
            "description",
            "post",
            "slug",
        }
        assert tools["update_media"].input_schema["required"] == ["id"]
        assert set(tools["delete_media"].input_schema["properties"]) == {"id", "force"}


@pytest.mark.parametrize(
    ("name", "read_only", "destructive", "idempotent"),
    [
        ("list_media", True, None, None),
        ("get_media", True, None, None),
        # Uploading only adds a new item, but twice adds two.
        ("upload_media", None, False, False),
        ("update_media", None, True, True),
        ("delete_media", None, True, None),
    ],
)
async def test_media_tools_have_safety_annotations(
    server: Server,
    name: str,
    read_only: bool | None,
    destructive: bool | None,
    idempotent: bool | None,
) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}

        annotations = tools[name].annotations
        assert annotations is not None
        assert annotations.read_only_hint is read_only
        assert annotations.destructive_hint is destructive
        assert annotations.idempotent_hint is idempotent


async def test_delete_media_description_says_it_is_permanent(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = {tool.name: tool for tool in (await mcp_client.list_tools()).tools}
        description = tools["delete_media"].description or ""
        assert "permanently" in description
        assert "no trash" in description


# --- list_media --------------------------------------------------------------


@respx.mock
async def test_list_media_defaults(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(MEDIA).respond(
            json=[wp_media(), wp_pdf()], headers={"X-WP-Total": "2", "X-WP-TotalPages": "1"}
        )

        result = await mcp_client.call_tool("list_media", {})

        assert not result.is_error
        params = route.calls.last.request.url.params
        assert (params["page"], params["per_page"]) == ("1", "10")
        assert (params["orderby"], params["order"]) == ("date", "desc")
        fields = params["_fields"].split(",")
        # Nested fields like media_details.width are ignored by WordPress.
        assert {"source_url", "media_details"} <= set(fields)
        assert not [field for field in fields if field.startswith("media_details.")]
        assert "description" not in fields
        for absent in ("search", "media_type", "mime_type", "parent"):
            assert absent not in params
        assert result.structured_content == {
            "items": [
                SUMMARY_30,
                {
                    "id": 31,
                    "title": "Menu",
                    "media_type": "file",
                    "mime_type": "application/pdf",
                    "date": "2026-12-05T14:00:00",
                    "source_url": "https://wp.test/wp-content/uploads/2026/12/menu.pdf",
                    "alt_text": "Orange sky over the sea",
                    "post": None,
                    "width": None,
                    "height": None,
                },
            ],
            "page": 1,
            "per_page": 10,
            "total": 2,
            "total_pages": 1,
        }


@respx.mock
async def test_list_media_passes_filters(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(MEDIA).respond(json=[])

        await mcp_client.call_tool(
            "list_media",
            {
                "search": "sunset",
                "media_type": "image",
                "mime_type": "image/png",
                "parent": 0,
                "author": 2,
                "after": "2026-01-01T00:00:00",
                "before": "2026-12-31T00:00:00",
                "orderby": "title",
                "order": "asc",
            },
        )

        params = route.calls.last.request.url.params
        assert params["search"] == "sunset"
        assert params["media_type"] == "image"
        assert params["mime_type"] == "image/png"
        assert params["parent"] == "0"
        assert params["author"] == "2"
        assert params["after"] == "2026-01-01T00:00:00"
        assert params["before"] == "2026-12-31T00:00:00"
        assert (params["orderby"], params["order"]) == ("title", "asc")


@respx.mock
async def test_list_media_pagination(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(MEDIA).respond(
            json=[wp_media(id=5), wp_media(id=6)],
            headers={"X-WP-Total": "9", "X-WP-TotalPages": "5"},
        )

        result = await mcp_client.call_tool("list_media", {"page": 2, "per_page": 2})

        params = route.calls.last.request.url.params
        assert (params["page"], params["per_page"]) == ("2", "2")
        content = result.structured_content
        assert content is not None
        assert [item["id"] for item in content["items"]] == [5, 6]
        assert (content["page"], content["per_page"]) == (2, 2)
        assert (content["total"], content["total_pages"]) == (9, 5)


@pytest.mark.parametrize(
    "arguments",
    [{"per_page": 0}, {"per_page": 101}, {"parent": -1}, {"media_type": "pdf"}],
)
@respx.mock
async def test_list_media_rejects_invalid_arguments(
    server: Server, arguments: dict[str, Any]
) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(MEDIA)

        result = await mcp_client.call_tool("list_media", arguments)

        assert result.is_error
        assert not route.called


# --- get_media ---------------------------------------------------------------


@respx.mock
async def test_get_media_returns_compact_details(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.get(MEDIA_30).respond(json=wp_media())

        result = await mcp_client.call_tool("get_media", {"id": 30})

        fields = route.calls.last.request.url.params["_fields"].split(",")
        assert {"media_details", "caption", "description"} <= set(fields)
        assert result.structured_content == MEDIA_30_RESULT


@respx.mock
async def test_get_media_for_a_pdf_has_no_sizes(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(f"{MEDIA}/31").respond(json=wp_pdf())

        result = await mcp_client.call_tool("get_media", {"id": 31})

        content = result.structured_content
        assert content is not None
        assert (content["width"], content["height"], content["filesize"]) == (None, None, None)
        assert content["sizes"] == []


# --- upload_media ------------------------------------------------------------


@respx.mock
async def test_upload_media_sends_file_bytes_and_headers(server: Server, png_file: Path) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA).respond(201, json=wp_media())

        result = await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        request = route.calls.last.request
        assert request.content == PNG
        assert request.headers["Content-Type"] == "image/png"
        assert request.headers["Content-Disposition"] == 'attachment; filename="sunset.png"'
        assert "Authorization" in request.headers
        assert dict(request.url.params) == {}
        assert result.structured_content == MEDIA_30_RESULT


@respx.mock
async def test_upload_media_sends_metadata_as_query_params(server: Server, png_file: Path) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA).respond(201, json=wp_media())

        await mcp_client.call_tool(
            "upload_media",
            {
                "file_path": str(png_file),
                "filename": "evening sky.png",
                "title": "Sunset",
                "alt_text": "Orange sky",
                "caption": "At dusk",
                "description": "A calm evening",
                "post": 42,
            },
        )

        request = route.calls.last.request
        assert request.headers["Content-Disposition"] == 'attachment; filename="evening sky.png"'
        assert dict(request.url.params) == {
            "title": "Sunset",
            "alt_text": "Orange sky",
            "caption": "At dusk",
            "description": "A calm evening",
            "post": "42",
        }


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("notes.txt", b"secret", "only media files can be uploaded"),
        (".hidden.png", PNG, "hidden"),
        ("empty.png", b"", "File is empty"),
    ],
)
@respx.mock
async def test_upload_media_refuses_bad_files_without_a_request(
    server: Server, tmp_path: Path, name: str, content: bytes, message: str
) -> None:
    path = tmp_path / name
    path.write_bytes(content)
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA)

        result = await mcp_client.call_tool("upload_media", {"file_path": str(path)})

        assert message in _error_text(result)
        assert not route.called


@respx.mock
async def test_upload_media_refuses_missing_file(server: Server, tmp_path: Path) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA)

        result = await mcp_client.call_tool(
            "upload_media", {"file_path": str(tmp_path / "gone.png")}
        )

        assert "File not found" in _error_text(result)
        assert not route.called


@respx.mock
async def test_upload_media_uses_size_and_folder_settings(
    settings: Settings, tmp_path: Path
) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    big = allowed / "big.png"
    big.write_bytes(b"x" * 1500)
    outside = tmp_path / "small.png"
    outside.write_bytes(PNG)
    limited = settings.model_copy(update={"max_upload_mb": 0.001, "upload_dirs": [allowed]})
    async with Client(create_server(limited)) as mcp_client:
        route = respx.post(MEDIA)

        too_big = await mcp_client.call_tool("upload_media", {"file_path": str(big)})
        elsewhere = await mcp_client.call_tool("upload_media", {"file_path": str(outside)})

        assert "WP_MAX_UPLOAD_MB" in _error_text(too_big)
        assert "WP_UPLOAD_DIRS" in _error_text(elsewhere)
        assert not route.called


@respx.mock
async def test_upload_media_uses_upload_timeout(settings: Settings, png_file: Path) -> None:
    slow = settings.model_copy(update={"upload_timeout": 123.0})
    async with Client(create_server(slow)) as mcp_client:
        route = respx.post(MEDIA).respond(201, json=wp_media())

        await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        timeouts = route.calls.last.request.extensions["timeout"]
        assert timeouts["read"] == 123.0


@respx.mock
async def test_upload_media_timeout_warns_against_blind_retry(
    server: Server, png_file: Path
) -> None:
    async with Client(server) as mcp_client:
        respx.post(MEDIA).mock(side_effect=httpx.ReadTimeout("slow"))

        result = await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        text = _error_text(result)
        assert "timed out after 300s" in text
        assert "check list_media" in text


@respx.mock
async def test_upload_media_cleans_local_filename(server: Server, tmp_path: Path) -> None:
    path = tmp_path / 'say "hi".png'
    path.write_bytes(PNG)
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA).respond(201, json=wp_media())

        await mcp_client.call_tool("upload_media", {"file_path": str(path)})

        disposition = route.calls.last.request.headers["Content-Disposition"]
        assert disposition == 'attachment; filename="say hi.png"'


@respx.mock
async def test_upload_media_reports_file_too_large_for_site(server: Server, png_file: Path) -> None:
    async with Client(server) as mcp_client:
        respx.post(MEDIA).respond(413, text="<html>Request Entity Too Large</html>")

        result = await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        assert "larger than your WordPress site accepts" in _error_text(result)


@respx.mock
async def test_upload_media_reports_wordpress_upload_error(server: Server, png_file: Path) -> None:
    async with Client(server) as mcp_client:
        respx.post(MEDIA).respond(
            500,
            json={
                "code": "rest_upload_unknown_error",
                "message": "Sorry, you are not allowed to upload this file type.",
                "data": {"status": 500},
            },
        )

        result = await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        assert _error_text(result).endswith(
            "WordPress returned HTTP 500: Sorry, you are not allowed to upload this file type."
        )


# --- update_media ------------------------------------------------------------


@respx.mock
async def test_update_media_sends_only_given_fields(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA_30).respond(json=wp_media(alt_text="New alt"))

        result = await mcp_client.call_tool(
            "update_media", {"id": 30, "alt_text": "New alt", "post": 0}
        )

        assert _body(route) == {"alt_text": "New alt", "post": 0}
        assert result.structured_content is not None
        assert result.structured_content["alt_text"] == "New alt"


@respx.mock
async def test_update_media_needs_a_field(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.post(MEDIA_30)

        result = await mcp_client.call_tool("update_media", {"id": 30})

        assert _error_text(result).endswith("Nothing to update: pass at least one field to change.")
        assert not route.called


# --- delete_media ------------------------------------------------------------


@respx.mock
async def test_delete_media_without_force_deletes_nothing(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(MEDIA_30)

        result = await mcp_client.call_tool("delete_media", {"id": 30})

        assert "force=true" in _error_text(result)
        assert not route.called


@respx.mock
async def test_delete_media_force_deletes_permanently(server: Server) -> None:
    async with Client(server) as mcp_client:
        route = respx.delete(MEDIA_30).respond(json={"deleted": True, "previous": wp_media()})

        result = await mcp_client.call_tool("delete_media", {"id": 30, "force": True})

        assert route.calls.last.request.url.params["force"] == "true"
        assert result.structured_content == {
            "id": 30,
            "title": "Sunset & Sea",
            "result": "deleted",
        }


# --- errors ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "url"),
    [
        ("list_media", {}, "GET", MEDIA),
        ("get_media", {"id": 30}, "GET", MEDIA_30),
        ("update_media", {"id": 30, "title": "x"}, "POST", MEDIA_30),
        ("delete_media", {"id": 30, "force": True}, "DELETE", MEDIA_30),
    ],
)
@respx.mock
async def test_media_tools_report_auth_failure(
    server: Server, tool: str, arguments: dict[str, Any], method: str, url: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=url).respond(
            401, json={"code": "rest_not_logged_in", "message": "x", "data": {"status": 401}}
        )

        result = await mcp_client.call_tool(tool, arguments)

        assert _error_text(result).endswith(
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD."
        )


@respx.mock
async def test_upload_media_reports_auth_failure(server: Server, png_file: Path) -> None:
    async with Client(server) as mcp_client:
        respx.post(MEDIA).respond(
            401, json={"code": "rest_not_logged_in", "message": "x", "data": {"status": 401}}
        )

        result = await mcp_client.call_tool("upload_media", {"file_path": str(png_file)})

        assert _error_text(result).endswith(
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD."
        )


@pytest.mark.parametrize(
    ("tool", "arguments", "method"),
    [
        ("get_media", {"id": 30}, "GET"),
        ("update_media", {"id": 30, "title": "x"}, "POST"),
        ("delete_media", {"id": 30, "force": True}, "DELETE"),
    ],
)
@respx.mock
async def test_media_tools_report_missing_media(
    server: Server, tool: str, arguments: dict[str, Any], method: str
) -> None:
    async with Client(server) as mcp_client:
        respx.route(method=method, url=MEDIA_30).respond(
            404,
            json={
                "code": "rest_post_invalid_id",
                "message": "Invalid post ID.",
                "data": {"status": 404},
            },
        )

        result = await mcp_client.call_tool(tool, arguments)

        assert _error_text(result).endswith("Not found: Invalid post ID.")


@respx.mock
async def test_media_tools_report_connection_failure(server: Server) -> None:
    async with Client(server) as mcp_client:
        respx.get(MEDIA).mock(side_effect=httpx.ConnectError("refused"))

        result = await mcp_client.call_tool("list_media", {})

        assert _error_text(result).endswith(
            "Could not reach your WordPress site: check WP_URL and that the site is up."
        )
