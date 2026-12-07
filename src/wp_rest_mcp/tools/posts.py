"""Post tools: list_posts, get_post, save_post, delete_post."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.posts import (
    DETAIL_FIELDS,
    SUMMARY_FIELDS,
    ContentFormat,
    DeletedPost,
    Post,
    PostSummary,
    deleted_from_wp,
    post_from_wp,
    summary_from_wp,
)

Ctx = Context[AppContext, Any]
PostId = Annotated[int, Field(description="The post id.", ge=1)]
WriteStatus = Literal["publish", "draft", "pending", "private", "future"]
IdList = list[int] | None


def register(server: MCPServer[AppContext]) -> None:
    """Register the post tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def list_posts(
        ctx: Ctx,
        search: Annotated[str | None, Field(description="Only posts matching this text.")] = None,
        status: Annotated[
            WriteStatus | Literal["any"],
            Field(description="Post status to list. 'any' lists every status except trash."),
        ] = "publish",
        categories: Annotated[
            IdList, Field(description="Only posts in these category ids.")
        ] = None,
        tags: Annotated[IdList, Field(description="Only posts with these tag ids.")] = None,
        author: Annotated[int | None, Field(description="Only posts by this user id.")] = None,
        after: Annotated[
            str | None, Field(description="Only posts published after this ISO 8601 date.")
        ] = None,
        before: Annotated[
            str | None, Field(description="Only posts published before this ISO 8601 date.")
        ] = None,
        orderby: Annotated[
            Literal["date", "modified", "title", "id", "relevance"],
            Field(description="Sort field. 'relevance' needs 'search'."),
        ] = "date",
        order: Annotated[Literal["asc", "desc"], Field(description="Sort direction.")] = "desc",
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[int, Field(description="Posts per page, 1 to 100.", ge=1, le=100)] = 10,
    ) -> Paginated[PostSummary]:
        """List posts with optional search and filters, newest first by default.

        Returns one page of compact post summaries (id, title, status, dates, link,
        plain-text excerpt, author, category and tag ids) plus total and total_pages,
        so you can request further pages. Use get_post for a post's full content.
        """
        result = await get_client(ctx).get_page(
            "/posts",
            params={
                "search": search,
                "status": status,
                "categories": categories,
                "tags": tags,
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
        return Paginated[PostSummary](
            items=[summary_from_wp(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_post(
        ctx: Ctx,
        id: PostId,
        content_format: Annotated[
            ContentFormat,
            Field(
                description=(
                    "'text' returns the content as plain text for reading. 'raw' returns the "
                    "stored block markup, which is what to edit and send back to save_post."
                )
            ),
        ] = "text",
    ) -> Post:
        """Get one post by id, including its content, slug and featured image id."""
        params: dict[str, str] = {"_fields": ",".join(DETAIL_FIELDS)}
        if content_format == "raw":
            params["context"] = "edit"
        data = await get_client(ctx).get(f"/posts/{id}", params=params)
        return post_from_wp(data, content_format)

    @server.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=False))
    async def save_post(
        ctx: Ctx,
        id: Annotated[
            int | None,
            Field(description="Post id to update. Leave out to create a new post.", ge=1),
        ] = None,
        title: Annotated[str | None, Field(description="Post title.")] = None,
        content: Annotated[
            str | None, Field(description="Post content as HTML or block markup.")
        ] = None,
        excerpt: Annotated[str | None, Field(description="Short summary.")] = None,
        status: Annotated[
            WriteStatus | None,
            Field(description="Status. New posts default to 'draft' when left out."),
        ] = None,
        slug: Annotated[str | None, Field(description="URL slug.")] = None,
        categories: Annotated[
            IdList, Field(description="Category ids (replaces the list).")
        ] = None,
        tags: Annotated[IdList, Field(description="Tag ids (replaces the list).")] = None,
        featured_media: Annotated[
            int | None, Field(description="Media id of the featured image, 0 to remove.")
        ] = None,
        date: Annotated[
            str | None,
            Field(
                description=(
                    "Publish date (ISO 8601). A future date with status 'future' schedules it."
                )
            ),
        ] = None,
    ) -> Post:
        """Create a post, or update one when id is given.

        Only the fields you pass are sent, so an update leaves everything else as it is.
        Creating needs a title or content. Returns the saved post with content as plain text.
        """
        fields: dict[str, Any] = {
            "title": title,
            "content": content,
            "excerpt": excerpt,
            "status": status,
            "slug": slug,
            "categories": categories,
            "tags": tags,
            "featured_media": featured_media,
            "date": date,
        }
        body = {key: value for key, value in fields.items() if value is not None}
        if id is None:
            if title is None and content is None:
                raise ToolError("Creating a post needs a title or content.")
            data = await get_client(ctx).post("/posts", json=body)
        else:
            if not body:
                raise ToolError("Nothing to update: pass at least one field to change.")
            data = await get_client(ctx).post(f"/posts/{id}", json=body)
        return post_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def delete_post(
        ctx: Ctx,
        id: PostId,
        force: Annotated[
            bool,
            Field(description="True deletes permanently instead of moving to the trash."),
        ] = False,
    ) -> DeletedPost:
        """Delete a post. By default it moves to the trash and can be restored in wp-admin.

        Pass force=true only when the user explicitly wants the post deleted permanently;
        that cannot be undone. Returns the id, title and whether it was trashed or deleted.
        """
        params = {"force": True} if force else None
        data = await get_client(ctx).delete(f"/posts/{id}", params=params)
        return deleted_from_wp(data)
