"""Async HTTP client for the WordPress REST API (wp/v2)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self

import httpx

from wp_rest_mcp.errors import error_for_response, error_for_transport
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

    def __init__(self, http: httpx.AsyncClient, site_url: str) -> None:
        self.http = http
        self._site_url = site_url

    @classmethod
    def from_settings(cls, settings: Settings) -> Self:
        site_url = str(settings.url)
        http = httpx.AsyncClient(
            base_url=site_url.rstrip("/") + "/wp-json/wp/v2",
            auth=httpx.BasicAuth(settings.username, settings.app_password.get_secret_value()),
            timeout=settings.timeout,
            headers={"Accept": "application/json"},
        )
        return cls(http, site_url)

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
    ) -> httpx.Response:
        try:
            response = await self.http.request(
                method, path, params=_encode_params(params), json=json
            )
        except httpx.TransportError as exc:
            timeout = self.http.timeout.read or 0.0
            raise error_for_transport(exc, self._site_url, timeout) from None
        if response.is_error:
            raise error_for_response(response)
        return response

    async def get(self, path: str, params: Params | None = None) -> Any:
        return (await self._request("GET", path, params=params)).json()

    async def get_page(self, path: str, params: Params | None = None) -> Page:
        response = await self._request("GET", path, params=params)
        items: list[dict[str, Any]] = response.json()
        return Page(
            items=items,
            total=int(response.headers.get("X-WP-Total", len(items))),
            total_pages=int(response.headers.get("X-WP-TotalPages", 1)),
        )

    async def post(self, path: str, json: Mapping[str, Any]) -> Any:
        return (await self._request("POST", path, json=json)).json()

    async def delete(self, path: str, params: Params | None = None) -> Any:
        return (await self._request("DELETE", path, params=params)).json()
