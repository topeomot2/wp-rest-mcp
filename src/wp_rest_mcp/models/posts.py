"""Post models and converters from WordPress JSON."""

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
    result: DeleteResult


def summary_from_wp(data: dict[str, Any]) -> PostSummary:
    return PostSummary(
        id=data["id"],
        title=rendered_text(data, "title"),
        status=data["status"],
        date=data["date"],
        modified=data["modified"],
        link=data["link"],
        excerpt=rendered_text(data, "excerpt"),
        author=data["author"],
        categories=data.get("categories", []),
        tags=data.get("tags", []),
    )


def post_from_wp(data: dict[str, Any], content_format: ContentFormat = "text") -> Post:
    return Post(
        **summary_from_wp(data).model_dump(),
        slug=data["slug"],
        content=content_text(data, content_format),
        featured_media=data.get("featured_media", 0),
    )


def deleted_from_wp(data: dict[str, Any]) -> DeletedPost:
    return DeletedPost(**deleted_fields(data))
