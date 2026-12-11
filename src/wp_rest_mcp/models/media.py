"""Media (attachment) models and converters from WordPress JSON."""

from typing import Any, cast

from pydantic import BaseModel, Field

from wp_rest_mcp.models.common import DeleteResult, deleted_fields, rendered_text

SUMMARY_FIELDS = (
    "id",
    "title",
    "media_type",
    "mime_type",
    "date",
    "source_url",
    "alt_text",
    "post",
    # WordPress ignores nested _fields such as media_details.width, so the whole object
    # is fetched; only width and height are kept.
    "media_details",
)
DETAIL_FIELDS = (*SUMMARY_FIELDS, "slug", "author", "link", "caption", "description")


class MediaSummary(BaseModel):
    """A media item as shown in lists."""

    id: int
    title: str = Field(description="Title as plain text.")
    media_type: str = Field(description="'image' for images, 'file' for everything else.")
    mime_type: str
    date: str = Field(description="Upload date in the site's timezone (ISO 8601).")
    source_url: str = Field(description="Direct URL of the full-size file.")
    alt_text: str
    post: int | None = Field(description="Id of the post or page it is attached to, if any.")
    width: int | None = Field(description="Width in pixels, for images.")
    height: int | None = Field(description="Height in pixels, for images.")


class MediaSize(BaseModel):
    """One image size WordPress generated, such as 'thumbnail' or 'large'."""

    name: str
    width: int
    height: int
    url: str


class Media(MediaSummary):
    """A single media item with its metadata."""

    slug: str
    author: int = Field(description="Uploader user id.")
    link: str = Field(description="URL of the attachment page.")
    caption: str = Field(description="Caption as plain text.")
    description: str = Field(description="Description as plain text.")
    filesize: int | None = Field(description="File size in bytes, when WordPress reports it.")
    sizes: list[MediaSize] = Field(description="Generated image sizes, empty for other files.")


class DeletedMedia(BaseModel):
    """Outcome of deleting a media item."""

    id: int
    title: str
    result: DeleteResult


def _details(data: dict[str, Any]) -> dict[str, Any]:
    # WordPress sends an empty JSON array instead of an object when there are no details.
    details: object = data.get("media_details")
    return cast("dict[str, Any]", details) if isinstance(details, dict) else {}


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _sizes(details: dict[str, Any]) -> list[MediaSize]:
    sizes: object = details.get("sizes")
    if not isinstance(sizes, dict):
        return []
    result: list[MediaSize] = []
    for name, size in cast("dict[str, Any]", sizes).items():
        if isinstance(size, dict):
            entry = cast("dict[str, Any]", size)
            result.append(
                MediaSize(
                    name=name,
                    width=entry.get("width", 0),
                    height=entry.get("height", 0),
                    url=entry.get("source_url", ""),
                )
            )
    return result


def summary_from_wp(data: dict[str, Any]) -> MediaSummary:
    details = _details(data)
    return MediaSummary(
        id=data["id"],
        title=rendered_text(data, "title"),
        media_type=data["media_type"],
        mime_type=data["mime_type"],
        date=data["date"],
        source_url=data["source_url"],
        alt_text=data.get("alt_text", ""),
        post=data.get("post") or None,
        width=_int_or_none(details.get("width")),
        height=_int_or_none(details.get("height")),
    )


def media_from_wp(data: dict[str, Any]) -> Media:
    details = _details(data)
    return Media(
        **summary_from_wp(data).model_dump(),
        slug=data["slug"],
        author=data["author"],
        link=data["link"],
        caption=rendered_text(data, "caption"),
        description=rendered_text(data, "description"),
        filesize=_int_or_none(details.get("filesize")),
        sizes=_sizes(details),
    )


def deleted_from_wp(data: dict[str, Any]) -> DeletedMedia:
    return DeletedMedia(**deleted_fields(data))
