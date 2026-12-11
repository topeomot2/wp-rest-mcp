"""Tag tools: list_tags, get_tag, save_tag, delete_tag."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.terms import (
    TERM_FIELDS,
    DeletedTerm,
    Term,
    deleted_term_from_wp,
    term_from_wp,
)

Ctx = Context[AppContext, Any]
TagId = Annotated[int, Field(description="The tag id.", ge=1)]
_FIELDS = ",".join(TERM_FIELDS)


def register(server: MCPServer[AppContext]) -> None:
    """Register the tag tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def list_tags(
        ctx: Ctx,
        search: Annotated[
            str | None, Field(description="Only tags whose name or slug matches this text.")
        ] = None,
        post: Annotated[
            int | None, Field(description="Only tags assigned to this post id.", ge=1)
        ] = None,
        include: Annotated[
            list[int] | None,
            Field(description="Only these tag ids, e.g. the ids a post lists."),
        ] = None,
        slug: Annotated[str | None, Field(description="Only the tag with this exact slug.")] = None,
        hide_empty: Annotated[
            bool, Field(description="True skips tags that have no posts.")
        ] = False,
        orderby: Annotated[
            Literal["name", "id", "slug", "count"], Field(description="Sort field.")
        ] = "name",
        order: Annotated[Literal["asc", "desc"], Field(description="Sort direction.")] = "asc",
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[int, Field(description="Tags per page, 1 to 100.", ge=1, le=100)] = 10,
    ) -> Paginated[Term]:
        """List tags, sorted by name by default.

        Returns one page of tags (id, name, slug, plain-text description, post count, link)
        plus total and total_pages, so you can request further pages.
        Use include to turn the tag ids from list_posts or get_post into names.
        """
        if include == []:
            # WordPress treats an empty include as no filter and returns everything.
            return Paginated[Term](items=[], page=page, per_page=per_page, total=0, total_pages=0)
        result = await get_client(ctx).get_page(
            "/tags",
            params={
                "search": search,
                "post": post,
                "include": include,
                "slug": slug,
                "hide_empty": hide_empty,
                "orderby": orderby,
                "order": order,
                "page": page,
                "per_page": per_page,
                "_fields": _FIELDS,
            },
        )
        return Paginated[Term](
            items=[term_from_wp(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_tag(ctx: Ctx, id: TagId) -> Term:
        """Get one tag by id: name, slug, description, post count and link."""
        data = await get_client(ctx).get(f"/tags/{id}", params={"_fields": _FIELDS})
        return term_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=False))
    async def save_tag(
        ctx: Ctx,
        id: Annotated[
            int | None,
            Field(description="Tag id to update. Leave out to create a new tag.", ge=1),
        ] = None,
        name: Annotated[str | None, Field(description="Tag name. Required to create.")] = None,
        slug: Annotated[str | None, Field(description="URL slug.")] = None,
        description: Annotated[str | None, Field(description="Tag description.")] = None,
    ) -> Term:
        """Create a tag, or update one when id is given.

        Only the fields you pass are sent, so an update leaves everything else as it is.
        Renaming a tag or changing its slug changes it on every post that uses it.
        Creating needs a name; if a tag with that name already exists, the error gives its
        id so you can use it instead. Returns the saved tag.
        """
        fields: dict[str, Any] = {"name": name, "slug": slug, "description": description}
        body = {key: value for key, value in fields.items() if value is not None}
        if id is None:
            if name is None:
                raise ToolError("Creating a tag needs a name.")
            data = await get_client(ctx).post("/tags", json=body)
        else:
            if not body:
                raise ToolError("Nothing to update: pass at least one field to change.")
            data = await get_client(ctx).post(f"/tags/{id}", json=body)
        return term_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def delete_tag(
        ctx: Ctx,
        id: TagId,
        force: Annotated[
            bool,
            Field(description="Must be true: tags cannot be trashed, so deleting is permanent."),
        ] = False,
    ) -> DeletedTerm:
        """Delete a tag permanently. Tags have no trash, so this cannot be undone.

        Pass force=true only when the user explicitly wants the tag deleted; without it
        nothing is deleted. The tag is removed from every post that uses it.
        Returns the id, name and result "deleted".
        """
        if not force:
            raise ToolError(
                "Tags can't be moved to the trash, so deleting is permanent and removes the tag "
                "from every post: pass force=true only if the user explicitly wants it deleted."
            )
        data = await get_client(ctx).delete(f"/tags/{id}", params={"force": True})
        return deleted_term_from_wp(data)
