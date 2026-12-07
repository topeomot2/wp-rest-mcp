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
    if status == 400:
        details = _param_details(body) if body else ""
        return ToolError(f"Invalid request: {message}{details}")
    return ToolError(f"WordPress returned HTTP {status}: {message}")


def error_for_transport(exc: httpx.TransportError, site_url: str, timeout: float) -> ToolError:
    """Build the ToolError for a connection failure or timeout."""
    if isinstance(exc, httpx.TimeoutException):
        return ToolError(f"WordPress at {site_url} timed out after {timeout:g}s: try again later.")
    return ToolError(
        f"Could not reach WordPress at {site_url}: check WP_URL and that the site is up."
    )
