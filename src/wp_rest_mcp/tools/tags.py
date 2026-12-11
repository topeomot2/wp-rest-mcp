"""Tag tools: list_tags, get_tag, save_tag, delete_tag."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.terms import TERM_FIELDS, DeletedTerm, Term, term_from_wp
from wp_rest_mcp.tools.terms import Taxonomy

Ctx = Context[AppContext, Any]
TagId = Annotated[int, Field(description="The tag id.", ge=1)]
TAGS = Taxonomy(
    rest_base="/tags",
    noun="tag",
    fields=TERM_FIELDS,
    convert=term_from_wp,
    page_type=Paginated[Term],
    delete_refusal=(
        "Tags can't be moved to the trash, so deleting is permanent and removes the tag "
        "from every post: pass force=true only if the user explicitly wants it deleted."
    ),
)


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
        return await TAGS.list(
            get_client(ctx),
            filters={
                "search": search,
                "post": post,
                "include": include,
                "slug": slug,
                "hide_empty": hide_empty,
                "orderby": orderby,
                "order": order,
            },
            page=page,
            per_page=per_page,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_tag(ctx: Ctx, id: TagId) -> Term:
        """Get one tag by id: name, slug, description, post count and link."""
        return await TAGS.get(get_client(ctx), id)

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
        return await TAGS.save(
            get_client(ctx), id, {"name": name, "slug": slug, "description": description}
        )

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
        return await TAGS.delete(get_client(ctx), id, force=force)
