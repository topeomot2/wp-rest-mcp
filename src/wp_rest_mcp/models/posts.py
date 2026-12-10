"""Post models and converters from WordPress JSON."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from wp_rest_mcp.text import html_to_text

ContentFormat = Literal["text", "raw"]

SUMMARY_FIELDS = (
    "id",
    "title",
    "status",
    "date",
    "modified",
    "link",
    "excerpt",
    "author",
    "categories",
    "tags",
)
DETAIL_FIELDS = (*SUMMARY_FIELDS, "slug", "content", "featured_media")


class PostSummary(BaseModel):
    """A post as shown in lists."""

    id: int
    title: str = Field(description="Title as plain text.")
    status: str
    date: str = Field(description="Publish date in the site's timezone (ISO 8601).")
    modified: str
    link: str
    excerpt: str = Field(description="Excerpt as plain text.")
    author: int = Field(description="Author user id.")
    categories: list[int]
    tags: list[int]


class Post(PostSummary):
    """A single post with its content."""

    slug: str
    content: str = Field(description="Content as plain text, or raw block markup.")
    featured_media: int = Field(description="Featured image media id, 0 if none.")


class DeletedPost(BaseModel):
    """Outcome of deleting a post."""

    id: int
    title: str
    result: Literal["trashed", "deleted"]


def _rendered_text(data: dict[str, Any], field: str) -> str:
    value: Any = data.get(field) or {}
    return html_to_text(str(value.get("rendered", "")))


def summary_from_wp(data: dict[str, Any]) -> PostSummary:
    return PostSummary(
        id=data["id"],
        title=_rendered_text(data, "title"),
        status=data["status"],
        date=data["date"],
        modified=data["modified"],
        link=data["link"],
        excerpt=_rendered_text(data, "excerpt"),
        author=data["author"],
        categories=data.get("categories", []),
        tags=data.get("tags", []),
    )


def post_from_wp(data: dict[str, Any], content_format: ContentFormat = "text") -> Post:
    content: dict[str, Any] = data.get("content") or {}
    if content_format == "raw":
        text = str(content.get("raw", ""))
    else:
        text = html_to_text(str(content.get("rendered", "")))
    return Post(
        **summary_from_wp(data).model_dump(),
        slug=data["slug"],
        content=text,
        featured_media=data.get("featured_media", 0),
    )


def deleted_from_wp(data: dict[str, Any]) -> DeletedPost:
    if data.get("deleted") is True:
        previous: dict[str, Any] = data["previous"]
        return DeletedPost(
            id=previous["id"], title=_rendered_text(previous, "title"), result="deleted"
        )
    return DeletedPost(id=data["id"], title=_rendered_text(data, "title"), result="trashed")
