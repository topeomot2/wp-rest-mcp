"""Media tools: list_media, get_media, upload_media, update_media, delete_media."""

from functools import partial
from typing import Annotated, Any, Literal

import anyio.to_thread
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.client import ParamValue
from wp_rest_mcp.context import AppContext, get_app_settings, get_client
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.media import (
    DETAIL_FIELDS,
    SUMMARY_FIELDS,
    DeletedMedia,
    Media,
    MediaSummary,
    deleted_from_wp,
    media_from_wp,
    summary_from_wp,
)
from wp_rest_mcp.uploads import content_disposition, read_upload

Ctx = Context[AppContext, Any]
MediaId = Annotated[int, Field(description="The media item id.", ge=1)]
MediaType = Literal["image", "video", "audio", "text", "application"]

Title = Annotated[str | None, Field(description="Title.")]
AltText = Annotated[
    str | None, Field(description="Alternative text describing the image for screen readers.")
]
Caption = Annotated[str | None, Field(description="Caption shown under the media.")]
Description = Annotated[str | None, Field(description="Longer description.")]
AttachTo = Annotated[
    int | None, Field(description="Id of the post or page to attach the media to.", ge=1)
]


def _present(fields: dict[str, ParamValue]) -> dict[str, ParamValue]:
    return {key: value for key, value in fields.items() if value is not None}


def register(server: MCPServer[AppContext]) -> None:
    """Register the media tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def list_media(
        ctx: Ctx,
        search: Annotated[str | None, Field(description="Only media matching this text.")] = None,
        media_type: Annotated[
            MediaType | None,
            Field(
                description=(
                    "Only media of this kind, from the MIME type. Results still report "
                    "media_type as 'image' or 'file'."
                )
            ),
        ] = None,
        mime_type: Annotated[
            str | None, Field(description="Only media of this exact MIME type, e.g. image/png.")
        ] = None,
        parent: Annotated[
            int | None,
            Field(
                description="Only media attached to this post or page id. 0 lists unattached.", ge=0
            ),
        ] = None,
        author: Annotated[
            int | None, Field(description="Only media uploaded by this user id.")
        ] = None,
        after: Annotated[
            str | None, Field(description="Only media uploaded after this ISO 8601 date.")
        ] = None,
        before: Annotated[
            str | None, Field(description="Only media uploaded before this ISO 8601 date.")
        ] = None,
        orderby: Annotated[
            Literal["date", "modified", "title", "id", "relevance"],
            Field(description="Sort field. 'relevance' needs 'search'."),
        ] = "date",
        order: Annotated[Literal["asc", "desc"], Field(description="Sort direction.")] = "desc",
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[
            int, Field(description="Media items per page, 1 to 100.", ge=1, le=100)
        ] = 10,
    ) -> Paginated[MediaSummary]:
        """List the media library with optional search and filters, newest first by default.

        Returns one page of compact summaries (id, title, media and MIME type, upload date,
        source_url, alt text, attached post id, and width and height for images) plus total
        and total_pages, so you can request further pages. Use get_media for captions and
        image sizes.
        """
        result = await get_client(ctx).get_page(
            "/media",
            params={
                "search": search,
                "media_type": media_type,
                "mime_type": mime_type,
                "parent": parent,
                "author": author,
                "after": after,
                "before": before,
                "orderby": orderby,
                "order": order,
                "page": page,
                "per_page": per_page,
                "_fields": ",".join(SUMMARY_FIELDS),
            },
        )
        return Paginated[MediaSummary](
            items=[summary_from_wp(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_media(ctx: Ctx, id: MediaId) -> Media:
        """Get one media item by id.

        Returns the summary fields plus slug, uploader, attachment page link, caption and
        description as plain text, file size, and each generated image size with its URL.
        """
        data = await get_client(ctx).get(
            f"/media/{id}", params={"_fields": ",".join(DETAIL_FIELDS)}
        )
        return media_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=False))
    async def upload_media(
        ctx: Ctx,
        file_path: Annotated[
            str,
            Field(
                description=(
                    "Absolute path (or ~ path) of a file on this computer: an image, audio, "
                    "video, PDF or office document."
                )
            ),
        ],
        filename: Annotated[
            str | None,
            Field(
                description=(
                    "Name to store the file under, with the same extension. Defaults to the "
                    "local file name."
                )
            ),
        ] = None,
        title: Title = None,
        alt_text: AltText = None,
        caption: Caption = None,
        description: Description = None,
        post: AttachTo = None,
    ) -> Media:
        """Upload a local file to the media library and return the new media item.

        Only media files are accepted; hidden files are refused, and the server may limit
        uploads to certain folders and sizes. To make it a post's featured image, pass the
        returned id as featured_media to save_post. To show it in content, use source_url.
        """
        settings = get_app_settings(ctx)
        upload = await anyio.to_thread.run_sync(
            partial(
                read_upload,
                file_path,
                filename=filename,
                max_bytes=int(settings.max_upload_mb * 1_000_000),
                allowed_dirs=settings.upload_dirs,
            )
        )
        data = await get_client(ctx).upload(
            "/media",
            upload.content,
            content_type=upload.content_type,
            content_disposition=content_disposition(upload.filename),
            params=_present(
                {
                    "title": title,
                    "alt_text": alt_text,
                    "caption": caption,
                    "description": description,
                    "post": post,
                }
            ),
        )
        return media_from_wp(data)

    # Setting the same metadata twice has no extra effect.
    @server.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=True))
    async def update_media(
        ctx: Ctx,
        id: MediaId,
        title: Title = None,
        alt_text: AltText = None,
        caption: Caption = None,
        description: Description = None,
        post: Annotated[
            int | None,
            Field(description="Id of the post or page to attach to, 0 to detach.", ge=0),
        ] = None,
        slug: Annotated[str | None, Field(description="URL slug of the attachment page.")] = None,
    ) -> Media:
        """Update a media item's metadata. Only the fields you pass are sent.

        The file itself can't be replaced: upload a new one with upload_media instead.
        Returns the updated media item.
        """
        body = _present(
            {
                "title": title,
                "alt_text": alt_text,
                "caption": caption,
                "description": description,
                "post": post,
                "slug": slug,
            }
        )
        if not body:
            raise ToolError("Nothing to update: pass at least one field to change.")
        data = await get_client(ctx).post(f"/media/{id}", json=body)
        return media_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def delete_media(
        ctx: Ctx,
        id: MediaId,
        force: Annotated[
            bool,
            Field(
                description=("Must be true: media has no trash, so deleting is always permanent.")
            ),
        ] = False,
    ) -> DeletedMedia:
        """Delete a media item and its file permanently. WordPress media has no trash.

        Pass force=true only when the user explicitly wants the file deleted; it cannot be
        undone, and posts that use it will show a broken image. Without force=true nothing
        is deleted. Returns the id, title and result.
        """
        if not force:
            raise ToolError(
                "Media can't be moved to the trash, so deleting it is permanent. Pass "
                "force=true only if the user confirmed they want it deleted for good."
            )
        data = await get_client(ctx).delete(f"/media/{id}", params={"force": True})
        return deleted_from_wp(data)
