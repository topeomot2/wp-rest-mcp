"""Map WordPress HTTP failures to short, actionable tool errors."""

from typing import Any, cast

import httpx
from mcp.server.mcpserver.exceptions import ToolError

_MAX_BODY_CHARS = 200


def _error_body(response: httpx.Response) -> dict[str, Any] | None:
    try:
        body: object = response.json()
    except ValueError:
        return None
    return cast("dict[str, Any]", body) if isinstance(body, dict) else None


def _param_details(body: dict[str, Any]) -> str:
    data = body.get("data")
    if not isinstance(data, dict):
        return ""
    params = cast("dict[str, Any]", data).get("params")
    if not isinstance(params, dict) or not params:
        return ""
    items = cast("dict[str, Any]", params).items()
    return " (" + "; ".join(f"{name}: {detail}" for name, detail in items) + ")"


def _existing_term(body: dict[str, Any]) -> str:
    """For ``term_exists``, the id of the term that already has the name."""
    if body.get("code") != "term_exists":
        return ""
    data = body.get("data")
    if not isinstance(data, dict):
        return ""
    term_id = cast("dict[str, Any]", data).get("term_id")
    return f" (existing id: {term_id})" if isinstance(term_id, int) else ""


def error_for_response(response: httpx.Response) -> ToolError:
    """Build the ToolError for a non-2xx WordPress response."""
    status = response.status_code
    if status == 401:
        return ToolError("Authentication failed: check WP_USERNAME and WP_APP_PASSWORD.")

    body = _error_body(response)
    message = str(body.get("message", "")) if body else ""
    code = str(body.get("code", "")) if body else ""
    if not message:
        message = response.text[:_MAX_BODY_CHARS].strip()

    if status == 403:
        return ToolError(f"Permission denied: {message} ({code})")
    if status == 404:
        return ToolError(f"Not found: {message}")
    if status == 413:
        return ToolError(
            "The file is larger than your WordPress site accepts: raise the server's upload "
            "limit or upload a smaller file."
        )
    if status == 400:
        details = (_param_details(body) + _existing_term(body)) if body else ""
        return ToolError(f"Invalid request: {message}{details}")
    return ToolError(f"WordPress returned HTTP {status}: {message}")


def error_for_transport(exc: httpx.TransportError, timeout: float) -> ToolError:
    """Build the ToolError for a connection failure or timeout."""
    if isinstance(exc, httpx.TimeoutException):
        return ToolError(f"Your WordPress site timed out after {timeout:g}s: try again later.")
    return ToolError("Could not reach your WordPress site: check WP_URL and that the site is up.")


def error_for_upload_timeout(timeout: float) -> ToolError:
    """Build the ToolError for an upload that timed out. The file may already be stored."""
    return ToolError(
        f"The upload timed out after {timeout:g}s. WordPress may still have saved the file: "
        "check list_media for it before uploading again. Raise WP_UPLOAD_TIMEOUT for large "
        "files."
    )


def error_for_redirect(response: httpx.Response) -> ToolError:
    """Build the ToolError for a 3xx response. Never include the URLs involved."""
    return ToolError(
        f"WordPress redirected the request (HTTP {response.status_code}): set WP_URL to the "
        "site's exact address (check https vs http and www)."
    )


def error_for_non_json() -> ToolError:
    """Build the ToolError for a success response whose body is not JSON."""
    return ToolError(
        "WordPress returned a non-JSON response: check WP_URL points to the site and that "
        "no security plugin or maintenance page is blocking the REST API."
    )
