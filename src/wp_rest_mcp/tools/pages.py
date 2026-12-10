"""Page tools: list_pages, get_page, save_page, delete_page."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.common import ContentFormat, Paginated
from wp_rest_mcp.models.pages import (
    DETAIL_FIELDS,
    SUMMARY_FIELDS,
    DeletedPage,
    Page,
    PageSummary,
    deleted_from_wp,
    page_from_wp,
    summary_from_wp,
)

Ctx = Context[AppContext, Any]
PageId = Annotated[int, Field(description="The page id.", ge=1)]
WriteStatus = Literal["publish", "draft", "pending", "private", "future"]


def register(server: MCPServer[AppContext]) -> None:
    """Register the page tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def list_pages(
        ctx: Ctx,
        search: Annotated[str | None, Field(description="Only pages matching this text.")] = None,
        status: Annotated[
            WriteStatus | Literal["any"],
            Field(description="Page status to list. 'any' lists every status except trash."),
        ] = "publish",
        parent: Annotated[
            int | None,
            Field(
                description=(
                    "Only direct children of this page id. 0 lists top-level pages only. "
                    "Leave out to list pages at every level."
                ),
                ge=0,
            ),
        ] = None,
        author: Annotated[int | None, Field(description="Only pages by this user id.")] = None,
        after: Annotated[
            str | None, Field(description="Only pages published after this ISO 8601 date.")
        ] = None,
        before: Annotated[
            str | None, Field(description="Only pages published before this ISO 8601 date.")
        ] = None,
        orderby: Annotated[
            Literal["date", "modified", "title", "id", "relevance", "menu_order", "parent"],
            Field(
                description=(
                    "Sort field. 'menu_order' follows the site's page order; "
                    "'relevance' needs 'search'."
                )
            ),
        ] = "date",
        order: Annotated[Literal["asc", "desc"], Field(description="Sort direction.")] = "desc",
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[
            int, Field(description="Pages per result page, 1 to 100.", ge=1, le=100)
        ] = 10,
    ) -> Paginated[PageSummary]:
        """List pages with optional search and filters, newest first by default.

        Returns one page of compact page summaries (id, title, status, dates, link,
        plain-text excerpt, author, parent page id and menu_order) plus total and
        total_pages, so you can request further pages. Use parent to walk the page
        hierarchy, and get_page for content.
        """
        result = await get_client(ctx).get_page(
            "/pages",
            params={
                "search": search,
                "status": status,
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
        return Paginated[PageSummary](
            items=[summary_from_wp(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_page(
        ctx: Ctx,
        id: PageId,
        content_format: Annotated[
            ContentFormat,
            Field(
                description=(
                    "'text' returns the content as plain text for reading. 'raw' returns the "
                    "stored block markup, which is what to edit and send back to save_page."
                )
            ),
        ] = "text",
    ) -> Page:
        """Get one page by id, including its content, slug, template and featured image id."""
        params: dict[str, str] = {"_fields": ",".join(DETAIL_FIELDS)}
        if content_format == "raw":
            params["context"] = "edit"
        data = await get_client(ctx).get(f"/pages/{id}", params=params)
        return page_from_wp(data, content_format)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=False))
    async def save_page(
        ctx: Ctx,
        id: Annotated[
            int | None,
            Field(description="Page id to update. Leave out to create a new page.", ge=1),
        ] = None,
        title: Annotated[str | None, Field(description="Page title.")] = None,
        content: Annotated[
            str | None, Field(description="Page content as HTML or block markup.")
        ] = None,
        excerpt: Annotated[str | None, Field(description="Short summary.")] = None,
        status: Annotated[
            WriteStatus | None,
            Field(description="Status. New pages default to 'draft' when left out."),
        ] = None,
        slug: Annotated[str | None, Field(description="URL slug.")] = None,
        parent: Annotated[
            int | None,
            Field(description="Parent page id, 0 to make it a top-level page.", ge=0),
        ] = None,
        menu_order: Annotated[
            int | None, Field(description="Position among sibling pages, lowest first.")
        ] = None,
        template: Annotated[
            str | None,
            Field(
                description=(
                    "Theme template file, e.g. 'page-full-width.php'. Empty string for the "
                    "default template. Must be a template the active theme provides."
                )
            ),
        ] = None,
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
    ) -> Page:
        """Create a page, or update one when id is given.

        Only the fields you pass are sent, so an update leaves everything else as it is.
        Creating needs a title or content. Returns the saved page with content as plain text.
        """
        fields: dict[str, Any] = {
            "title": title,
            "content": content,
            "excerpt": excerpt,
            "status": status,
            "slug": slug,
            "parent": parent,
            "menu_order": menu_order,
            "template": template,
            "featured_media": featured_media,
            "date": date,
        }
        body = {key: value for key, value in fields.items() if value is not None}
        if id is None:
            if title is None and content is None:
                raise ToolError("Creating a page needs a title or content.")
            data = await get_client(ctx).post("/pages", json=body)
        else:
            if not body:
                raise ToolError("Nothing to update: pass at least one field to change.")
            data = await get_client(ctx).post(f"/pages/{id}", json=body)
        return page_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def delete_page(
        ctx: Ctx,
        id: PageId,
        force: Annotated[
            bool,
            Field(description="True deletes permanently instead of moving to the trash."),
        ] = False,
    ) -> DeletedPage:
        """Delete a page. By default it moves to the trash and can be restored in wp-admin.

        Pass force=true only when the user explicitly wants the page deleted permanently;
        that cannot be undone. Child pages are not deleted with it: on permanent deletion
        WordPress moves them up to the deleted page's parent. Returns the id, title and
        whether it was trashed or deleted.
        """
        params = {"force": True} if force else None
        data = await get_client(ctx).delete(f"/pages/{id}", params=params)
        return deleted_from_wp(data)
