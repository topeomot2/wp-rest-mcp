"""Category tools: list_categories, get_category, save_category, delete_category."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.categories import CATEGORY_FIELDS, Category, category_from_wp
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.terms import DeletedTerm, deleted_term_from_wp

Ctx = Context[AppContext, Any]
CategoryId = Annotated[int, Field(description="The category id.", ge=1)]
_FIELDS = ",".join(CATEGORY_FIELDS)


def register(server: MCPServer[AppContext]) -> None:
    """Register the category tools."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def list_categories(
        ctx: Ctx,
        search: Annotated[
            str | None, Field(description="Only categories whose name or slug matches this text.")
        ] = None,
        parent: Annotated[
            int | None,
            Field(description="Only direct children of this category id. 0 lists top level.", ge=0),
        ] = None,
        post: Annotated[
            int | None, Field(description="Only categories assigned to this post id.", ge=1)
        ] = None,
        include: Annotated[
            list[int] | None,
            Field(description="Only these category ids, e.g. the ids a post lists."),
        ] = None,
        hide_empty: Annotated[
            bool, Field(description="True skips categories that have no posts.")
        ] = False,
        orderby: Annotated[
            Literal["name", "id", "slug", "count"], Field(description="Sort field.")
        ] = "name",
        order: Annotated[Literal["asc", "desc"], Field(description="Sort direction.")] = "asc",
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[
            int, Field(description="Categories per page, 1 to 100.", ge=1, le=100)
        ] = 10,
    ) -> Paginated[Category]:
        """List categories, sorted by name by default.

        Returns one page of categories (id, name, slug, plain-text description, post count,
        link, parent id) plus total and total_pages, so you can request further pages.
        Use include to turn the category ids from list_posts or get_post into names.
        """
        if include == []:
            # WordPress treats an empty include as no filter and returns everything.
            return Paginated[Category](
                items=[], page=page, per_page=per_page, total=0, total_pages=0
            )
        result = await get_client(ctx).get_page(
            "/categories",
            params={
                "search": search,
                "parent": parent,
                "post": post,
                "include": include,
                "hide_empty": hide_empty,
                "orderby": orderby,
                "order": order,
                "page": page,
                "per_page": per_page,
                "_fields": _FIELDS,
            },
        )
        return Paginated[Category](
            items=[category_from_wp(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def get_category(ctx: Ctx, id: CategoryId) -> Category:
        """Get one category by id: name, slug, description, post count, link and parent id."""
        data = await get_client(ctx).get(f"/categories/{id}", params={"_fields": _FIELDS})
        return category_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True, idempotent_hint=False))
    async def save_category(
        ctx: Ctx,
        id: Annotated[
            int | None,
            Field(description="Category id to update. Leave out to create a new category.", ge=1),
        ] = None,
        name: Annotated[str | None, Field(description="Category name. Required to create.")] = None,
        slug: Annotated[str | None, Field(description="URL slug.")] = None,
        description: Annotated[str | None, Field(description="Category description.")] = None,
        parent: Annotated[
            int | None,
            Field(description="Parent category id, 0 to make it a top-level category.", ge=0),
        ] = None,
    ) -> Category:
        """Create a category, or update one when id is given.

        Only the fields you pass are sent, so an update leaves everything else as it is.
        Creating needs a name; if a category with that name already exists under the same
        parent, the error gives its id so you can use it instead. Returns the saved category.
        """
        fields: dict[str, Any] = {
            "name": name,
            "slug": slug,
            "description": description,
            "parent": parent,
        }
        body = {key: value for key, value in fields.items() if value is not None}
        if id is None:
            if name is None:
                raise ToolError("Creating a category needs a name.")
            data = await get_client(ctx).post("/categories", json=body)
        else:
            if not body:
                raise ToolError("Nothing to update: pass at least one field to change.")
            data = await get_client(ctx).post(f"/categories/{id}", json=body)
        return category_from_wp(data)

    @server.tool(annotations=ToolAnnotations(destructive_hint=True))
    async def delete_category(
        ctx: Ctx,
        id: CategoryId,
        force: Annotated[
            bool,
            Field(
                description=(
                    "Must be true: categories cannot be trashed, so deleting is permanent."
                )
            ),
        ] = False,
    ) -> DeletedTerm:
        """Delete a category permanently. Categories have no trash, so this cannot be undone.

        Pass force=true only when the user explicitly wants the category deleted; without it
        nothing is deleted. Posts left with no category move to the site's default category,
        and the default category itself (usually Uncategorized) cannot be deleted.
        Returns the id, name and result "deleted".
        """
        if not force:
            raise ToolError(
                "Categories can't be moved to the trash, so deleting is permanent: pass "
                "force=true only if the user explicitly wants this category deleted."
            )
        data = await get_client(ctx).delete(f"/categories/{id}", params={"force": True})
        return deleted_term_from_wp(data)
