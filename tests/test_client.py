import base64

import httpx
import pytest
import respx
from mcp.server.mcpserver.exceptions import ToolError

from tests.conftest import API_URL, APP_PASSWORD, SITE_URL
from wp_rest_mcp.client import WordPressClient
from wp_rest_mcp.settings import Settings


@respx.mock
async def test_get_sends_basic_auth_to_api_base(wp_client: WordPressClient) -> None:
    route = respx.get(f"{API_URL}/posts/5").respond(json={"id": 5})

    result = await wp_client.get("/posts/5")

    assert result == {"id": 5}
    expected = base64.b64encode(f"admin:{APP_PASSWORD}".encode()).decode()
    assert route.calls.last.request.headers["Authorization"] == f"Basic {expected}"


@respx.mock
async def test_site_url_with_subdirectory_and_trailing_slash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WP_URL", "https://example.com/blog/")
    monkeypatch.setenv("WP_USERNAME", "admin")
    monkeypatch.setenv("WP_APP_PASSWORD", "x")
    settings = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    route = respx.get("https://example.com/blog/wp-json/wp/v2/posts").respond(json=[])

    async with WordPressClient.from_settings(settings) as client:
        await client.get("/posts")

    assert route.called


async def test_timeout_comes_from_settings(settings: Settings) -> None:
    async with WordPressClient.from_settings(settings) as client:
        assert client.http.timeout == httpx.Timeout(7.5)


@respx.mock
async def test_params_encoding(wp_client: WordPressClient) -> None:
    route = respx.get(f"{API_URL}/posts").respond(json=[])

    await wp_client.get(
        "/posts",
        params={"categories": [1, 2], "sticky": True, "search": "hi", "author": None},
    )

    params = route.calls.last.request.url.params
    assert params["categories"] == "1,2"
    assert params["sticky"] == "true"
    assert params["search"] == "hi"
    assert "author" not in params


@respx.mock
async def test_get_page_reads_total_headers(wp_client: WordPressClient) -> None:
    respx.get(f"{API_URL}/posts").respond(
        json=[{"id": 1}, {"id": 2}],
        headers={"X-WP-Total": "12", "X-WP-TotalPages": "6"},
    )

    page = await wp_client.get_page("/posts", params={"page": 1, "per_page": 2})

    assert page.items == [{"id": 1}, {"id": 2}]
    assert page.total == 12
    assert page.total_pages == 6


@respx.mock
async def test_post_sends_json_body(wp_client: WordPressClient) -> None:
    route = respx.post(f"{API_URL}/posts").respond(json={"id": 9})

    result = await wp_client.post("/posts", json={"title": "Hi"})

    assert result == {"id": 9}
    assert route.calls.last.request.content == b'{"title":"Hi"}'


@respx.mock
async def test_delete_sends_params(wp_client: WordPressClient) -> None:
    route = respx.delete(f"{API_URL}/posts/3").respond(json={"deleted": True})

    await wp_client.delete("/posts/3", params={"force": True})

    assert route.calls.last.request.url.params["force"] == "true"


def _wp_error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(
        status, json={"code": code, "message": message, "data": {"status": status}}
    )


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (
            _wp_error(401, "rest_not_logged_in", "You are not currently logged in."),
            "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD.",
        ),
        (
            _wp_error(403, "rest_forbidden", "Sorry, you are not allowed to do that."),
            "Permission denied: Sorry, you are not allowed to do that. (rest_forbidden)",
        ),
        (
            _wp_error(404, "rest_post_invalid_id", "Invalid post ID."),
            "Not found: Invalid post ID.",
        ),
        (
            _wp_error(400, "rest_invalid_param", "Invalid parameter(s): status"),
            "Invalid request: Invalid parameter(s): status",
        ),
        (
            _wp_error(500, "internal_error", "Boom."),
            "WordPress returned HTTP 500: Boom.",
        ),
        (
            httpx.Response(502, text="<html>Bad gateway</html>"),
            "WordPress returned HTTP 502: <html>Bad gateway</html>",
        ),
    ],
)
@respx.mock
async def test_error_mapping(
    wp_client: WordPressClient, response: httpx.Response, expected: str
) -> None:
    respx.get(f"{API_URL}/posts").mock(return_value=response)

    with pytest.raises(ToolError) as exc_info:
        await wp_client.get("/posts")

    assert str(exc_info.value) == expected


@respx.mock
async def test_400_includes_param_details(wp_client: WordPressClient) -> None:
    respx.post(f"{API_URL}/posts").respond(
        400,
        json={
            "code": "rest_invalid_param",
            "message": "Invalid parameter(s): status",
            "data": {"status": 400, "params": {"status": "status is not one of publish, draft."}},
        },
    )

    with pytest.raises(ToolError) as exc_info:
        await wp_client.post("/posts", json={"status": "nope"})

    assert str(exc_info.value) == (
        "Invalid request: Invalid parameter(s): status "
        "(status: status is not one of publish, draft.)"
    )


@respx.mock
async def test_400_term_exists_includes_existing_id(wp_client: WordPressClient) -> None:
    respx.post(f"{API_URL}/categories").respond(
        400,
        json={
            "code": "term_exists",
            "message": "A term with the name provided already exists with this parent.",
            "data": {"status": 400, "term_id": 3},
        },
    )

    with pytest.raises(ToolError) as exc_info:
        await wp_client.post("/categories", json={"name": "News"})

    assert str(exc_info.value) == (
        "Invalid request: A term with the name provided already exists with this parent. "
        "(existing id: 3)"
    )


@respx.mock
async def test_connection_error(wp_client: WordPressClient) -> None:
    respx.get(f"{API_URL}/posts").mock(side_effect=httpx.ConnectError("refused"))

    with pytest.raises(ToolError) as exc_info:
        await wp_client.get("/posts")

    assert str(exc_info.value) == (
        "Could not reach your WordPress site: check WP_URL and that the site is up."
    )


@respx.mock
async def test_timeout_error(wp_client: WordPressClient) -> None:
    respx.get(f"{API_URL}/posts").mock(side_effect=httpx.ReadTimeout("slow"))

    with pytest.raises(ToolError) as exc_info:
        await wp_client.get("/posts")

    assert str(exc_info.value) == "Your WordPress site timed out after 7.5s: try again later."


async def _call(wp_client: WordPressClient, method: str) -> object:
    if method == "post":
        return await wp_client.post("/posts", json={"title": "x"})
    return await getattr(wp_client, method)("/posts")


REDIRECT_TARGET = "https://elsewhere.test/wp-json/wp/v2/posts"
REDIRECT_MESSAGE = (
    "WordPress redirected the request (HTTP 301): set WP_URL to the site's exact "
    "address (check https vs http and www)."
)


@pytest.mark.parametrize("method", ["get", "get_page", "post", "delete"])
@respx.mock
async def test_redirect_is_reported_without_urls(wp_client: WordPressClient, method: str) -> None:
    respx.route(url=f"{API_URL}/posts").respond(
        301, headers={"Location": REDIRECT_TARGET}, text="<html>Moved</html>"
    )

    with pytest.raises(ToolError) as exc_info:
        await _call(wp_client, method)

    message = str(exc_info.value)
    assert message == REDIRECT_MESSAGE
    assert "elsewhere.test" not in message
    assert SITE_URL not in message


NON_JSON_MESSAGE = (
    "WordPress returned a non-JSON response: check WP_URL points to the site and that "
    "no security plugin or maintenance page is blocking the REST API."
)


@pytest.mark.parametrize("method", ["get", "get_page", "post", "delete"])
@respx.mock
async def test_non_json_success_is_reported_without_urls(
    wp_client: WordPressClient, method: str
) -> None:
    respx.route(url=f"{API_URL}/posts").respond(200, text="<html>Maintenance</html>")

    with pytest.raises(ToolError) as exc_info:
        await _call(wp_client, method)

    message = str(exc_info.value)
    assert message == NON_JSON_MESSAGE
    assert SITE_URL not in message


@respx.mock
async def test_errors_never_contain_password(wp_client: WordPressClient) -> None:
    respx.get(f"{API_URL}/posts").respond(401, text=f"echo {APP_PASSWORD}")

    with pytest.raises(ToolError) as exc_info:
        await wp_client.get("/posts")

    assert APP_PASSWORD not in str(exc_info.value)
