"""Async HTTP client for the WordPress REST API (wp/v2)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self

import httpx

from wp_rest_mcp.errors import (
    error_for_non_json,
    error_for_redirect,
    error_for_response,
    error_for_transport,
)
from wp_rest_mcp.settings import Settings

ParamValue = str | int | bool | Sequence[int] | None
Params = Mapping[str, ParamValue]


@dataclass(frozen=True)
class Page:
    """One page of a list endpoint, with the totals WordPress reports in headers."""

    items: list[dict[str, Any]]
    total: int
    total_pages: int


def _encode_params(params: Params | None) -> dict[str, str]:
    encoded: dict[str, str] = {}
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, bool):
            encoded[key] = "true" if value else "false"
        elif isinstance(value, str | int):
            encoded[key] = str(value)
        else:
            encoded[key] = ",".join(str(item) for item in value)
    return encoded


class WordPressClient:
    """Thin wrapper around one shared ``httpx.AsyncClient``.

    Paths are relative to ``{WP_URL}/wp-json/wp/v2``, e.g. ``"/posts"``. Failures are
    raised as ``ToolError`` with a short message the model can act on.
    """

    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        site_url = str(settings.url)
        http = httpx.AsyncClient(
            base_url=site_url.rstrip("/") + "/wp-json/wp/v2",
            auth=httpx.BasicAuth(settings.username, settings.app_password.get_secret_value()),
            timeout=settings.timeout,
            headers={"Accept": "application/json"},
        )
        return cls(http)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self.http.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Params | None = None,
        json: Mapping[str, Any] | None = None,
        content: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        try:
            response = await self.http.request(
                method,
                path,
                params=_encode_params(params),
                json=json,
                content=content,
                headers=headers,
            )
        except httpx.TransportError as exc:
            timeout = self.http.timeout.read or 0.0
            raise error_for_transport(exc, timeout) from None
        if response.is_error:
            raise error_for_response(response)
        if 300 <= response.status_code < 400:
            raise error_for_redirect(response)
        return response

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: Params | None = None,
        json: Mapping[str, Any] | None = None,
        content: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> tuple[Any, httpx.Response]:
        response = await self._request(
            method, path, params=params, json=json, content=content, headers=headers
        )
        try:
            return response.json(), response
        except ValueError:
            raise error_for_non_json() from None

    async def get(self, path: str, params: Params | None = None) -> Any:
        data, _ = await self._request_json("GET", path, params=params)
        return data

    async def get_page(self, path: str, params: Params | None = None) -> Page:
        items: list[dict[str, Any]]
        items, response = await self._request_json("GET", path, params=params)
        return Page(
            items=items,
            total=int(response.headers.get("X-WP-Total", len(items))),
            total_pages=int(response.headers.get("X-WP-TotalPages", 1)),
        )

    async def post(self, path: str, json: Mapping[str, Any]) -> Any:
        data, _ = await self._request_json("POST", path, json=json)
        return data

    async def delete(self, path: str, params: Params | None = None) -> Any:
        data, _ = await self._request_json("DELETE", path, params=params)
        return data

    async def upload(
        self,
        path: str,
        content: bytes,
        *,
        content_type: str,
        content_disposition: str,
        params: Params | None = None,
    ) -> Any:
        """POST a raw file body, e.g. to ``/media``. Extra fields go in ``params``."""
        data, _ = await self._request_json(
            "POST",
            path,
            params=params,
            content=content,
            headers={"Content-Type": content_type, "Content-Disposition": content_disposition},
        )
        return data
