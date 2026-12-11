"""Models shared by taxonomy terms (categories and tags) and converters from WordPress JSON."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from wp_rest_mcp.text import html_to_text

TERM_FIELDS = ("id", "name", "slug", "description", "count", "link")


class Term(BaseModel):
    """A taxonomy term such as a category or tag."""

    id: int
    name: str = Field(description="Name as plain text.")
    slug: str
    description: str = Field(description="Description as plain text, empty if none.")
    count: int = Field(description="Number of published posts using it.")
    link: str


class DeletedTerm(BaseModel):
    """Outcome of deleting a term. Terms cannot be trashed, so deletion is always permanent."""

    id: int
    name: str
    result: Literal["deleted"]


def term_fields(data: dict[str, Any]) -> dict[str, Any]:
    """The ``Term`` fields of a WordPress term, with name and description as plain text."""
    return {
        "id": data["id"],
        "name": html_to_text(str(data.get("name", ""))),
        "slug": data["slug"],
        "description": html_to_text(str(data.get("description", ""))),
        "count": data.get("count", 0),
        "link": data["link"],
    }


def term_from_wp(data: dict[str, Any]) -> Term:
    return Term(**term_fields(data))


def deleted_term_from_wp(data: dict[str, Any]) -> DeletedTerm:
    """Convert the ``{"deleted": true, "previous": {...}}`` body of a forced term delete."""
    previous: dict[str, Any] = data.get("previous") or data
    return DeletedTerm(
        id=previous["id"], name=html_to_text(str(previous.get("name", ""))), result="deleted"
    )
