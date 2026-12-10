"""Page models and converters from WordPress JSON. Pages have no categories or tags."""

from typing import Any

from pydantic import BaseModel, Field

from wp_rest_mcp.models.common import (
    ContentFormat,
    DeleteResult,
    content_text,
    deleted_fields,
    rendered_text,
)

SUMMARY_FIELDS = (
    "id",
    "title",
    "status",
    "date",
    "modified",
    "link",
    "excerpt",
    "author",
    "parent",
    "menu_order",
)
DETAIL_FIELDS = (*SUMMARY_FIELDS, "slug", "content", "featured_media", "template")


class PageSummary(BaseModel):
    """A page as shown in lists."""

    id: int
    title: str = Field(description="Title as plain text.")
    status: str
    date: str = Field(description="Publish date in the site's timezone (ISO 8601).")
    modified: str
    link: str
    excerpt: str = Field(description="Excerpt as plain text.")
    author: int = Field(description="Author user id.")
    parent: int = Field(description="Parent page id, 0 for a top-level page.")
    menu_order: int = Field(description="Position among sibling pages, lowest first.")


class Page(PageSummary):
    """A single page with its content."""

    slug: str
    content: str = Field(description="Content as plain text, or raw block markup.")
    featured_media: int = Field(description="Featured image media id, 0 if none.")
    template: str = Field(description="Theme template file, empty for the default template.")


class DeletedPage(BaseModel):
    """Outcome of deleting a page."""

    id: int
    title: str
    result: DeleteResult


def summary_from_wp(data: dict[str, Any]) -> PageSummary:
    return PageSummary(
        id=data["id"],
        title=rendered_text(data, "title"),
        status=data["status"],
        date=data["date"],
        modified=data["modified"],
        link=data["link"],
        excerpt=rendered_text(data, "excerpt"),
        author=data["author"],
        parent=data.get("parent", 0),
        menu_order=data.get("menu_order", 0),
    )


def page_from_wp(data: dict[str, Any], content_format: ContentFormat = "text") -> Page:
    return Page(
        **summary_from_wp(data).model_dump(),
        slug=data["slug"],
        content=content_text(data, content_format),
        featured_media=data.get("featured_media", 0),
        template=data.get("template", ""),
    )


def deleted_from_wp(data: dict[str, Any]) -> DeletedPage:
    return DeletedPage(**deleted_fields(data))
