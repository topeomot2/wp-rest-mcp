"""Search result model and converter from WordPress JSON."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from wp_rest_mcp.text import html_to_text

SEARCH_FIELDS = ("id", "title", "url", "type", "subtype")

SearchType = Literal["post", "term"]


class SearchResult(BaseModel):
    """One hit from /wp/v2/search."""

    id: int = Field(description="Id of the post, page or term.")
    title: str = Field(description="Title or term name as plain text.")
    url: str = Field(description="Public URL.")
    type: SearchType = Field(description="post for posts and pages, term for terms.")
    subtype: str = Field(
        description=(
            "post, page, category or post_tag. With no subtypes filter it can also be a "
            "custom post type or taxonomy registered on the site."
        )
    )


def search_result_from_wp(data: dict[str, Any], search_type: SearchType) -> SearchResult:
    """Convert one hit. WordPress puts the taxonomy in ``type`` for term hits and sends no
    ``subtype``, so the search type is passed in and the taxonomy becomes the subtype."""
    subtype = data.get("type") if search_type == "term" else data.get("subtype")
    return SearchResult(
        id=data["id"],
        title=html_to_text(str(data.get("title", ""))),
        url=str(data.get("url", "")),
        type=search_type,
        subtype=str(subtype or ""),
    )
