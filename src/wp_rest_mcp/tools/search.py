"""Search tool: search_site."""

from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from wp_rest_mcp.context import AppContext, get_client
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.search import (
    SEARCH_FIELDS,
    SearchResult,
    SearchType,
    search_result_from_wp,
)

Ctx = Context[AppContext, Any]
Subtype = Literal["post", "page", "category", "post_tag"]
_FIELDS = ",".join(SEARCH_FIELDS)
_SUBTYPE_TYPE: dict[Subtype, SearchType] = {
    "post": "post",
    "page": "post",
    "category": "term",
    "post_tag": "term",
}


def _check_subtypes(type: SearchType, subtypes: list[Subtype]) -> None:
    """Raise when a subtype belongs to the other search type: WordPress rejects the mix."""
    wrong = [subtype for subtype in subtypes if _SUBTYPE_TYPE[subtype] != type]
    if wrong:
        other = "term" if type == "post" else "post"
        needs = "subtypes {} need" if len(wrong) > 1 else "subtype {} needs"
        raise ToolError(f"{needs.format(', '.join(wrong))} type '{other}'.")


def register(server: MCPServer[AppContext]) -> None:
    """Register the search tool."""

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    async def search_site(
        ctx: Ctx,
        query: Annotated[str, Field(description="Text to search for.", min_length=1)],
        type: Annotated[
            SearchType,
            Field(description="post searches posts and pages; term searches categories and tags."),
        ] = "post",
        subtypes: Annotated[
            list[Subtype] | None,
            Field(
                description=(
                    "Limit to these subtypes. post and page go with type 'post'; category "
                    "and post_tag go with type 'term'. Leave out to search all of the type."
                )
            ),
        ] = None,
        exclude: Annotated[
            list[int] | None, Field(description="Ids to leave out of the results.")
        ] = None,
        page: Annotated[int, Field(description="Page number, starting at 1.", ge=1)] = 1,
        per_page: Annotated[
            int, Field(description="Results per page, 1 to 100.", ge=1, le=100)
        ] = 10,
    ) -> Paginated[SearchResult]:
        """Search published posts and pages, or categories and tags, by text in one call.

        Returns one page of hits (id, title, url, type, subtype) plus total and total_pages.
        Only published content is searched: to find drafts, use list_posts with search and
        status='any'. Use get_post (or the matching get tool) with the id for full details.
        """
        if subtypes:
            _check_subtypes(type, subtypes)
        result = await get_client(ctx).get_page(
            "/search",
            params={
                "search": query,
                "type": type,
                "subtype": ",".join(subtypes) if subtypes else None,
                "exclude": exclude or None,
                "page": page,
                "per_page": per_page,
                "_fields": _FIELDS,
            },
        )
        return Paginated[SearchResult](
            items=[search_result_from_wp(item, type) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )
