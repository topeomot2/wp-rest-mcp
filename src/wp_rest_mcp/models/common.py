"""Models and converters shared by every resource."""

from typing import TYPE_CHECKING, Any, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, Field

from wp_rest_mcp.text import html_to_text

if TYPE_CHECKING:
    from wp_rest_mcp.client import Page

T = TypeVar("T")

ContentFormat = Literal["text", "raw"]
DeleteResult = Literal["trashed", "deleted"]


class Paginated(BaseModel, Generic[T]):
    """One page of results plus the totals WordPress reports."""

    items: list[T]
    page: int = Field(description="Page number returned, starting at 1.")
    per_page: int = Field(description="Maximum items per page.")
    total: int = Field(description="Total matching items across all pages.")
    total_pages: int = Field(description="Total number of pages.")

    @classmethod
    def from_page(cls, result: "Page", items: list[T], *, page: int, per_page: int) -> Self:
        """Wrap converted items with the totals the list response reported."""
        return cls(
            items=items,
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )


def rendered_text(data: dict[str, Any], field: str) -> str:
    """Plain text of a ``{"rendered": ...}`` field such as title or excerpt."""
    value: Any = data.get(field) or {}
    return html_to_text(str(value.get("rendered", "")))


def content_text(data: dict[str, Any], content_format: ContentFormat) -> str:
    """The content as plain text, or as stored block markup for ``raw``."""
    content: dict[str, Any] = data.get("content") or {}
    if content_format == "raw":
        return str(content.get("raw", ""))
    return html_to_text(str(content.get("rendered", "")))


def deleted_fields(data: dict[str, Any]) -> dict[str, Any]:
    """id, title and result of a DELETE response, trashed or permanently deleted."""
    if data.get("deleted") is True:
        previous: dict[str, Any] = data["previous"]
        return {
            "id": previous["id"],
            "title": rendered_text(previous, "title"),
            "result": "deleted",
        }
    return {"id": data["id"], "title": rendered_text(data, "title"), "result": "trashed"}
