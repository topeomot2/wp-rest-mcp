"""Category models and converters from WordPress JSON."""

from typing import Any

from pydantic import Field

from wp_rest_mcp.models.terms import TERM_FIELDS, Term, term_fields

CATEGORY_FIELDS = (*TERM_FIELDS, "parent")


class Category(Term):
    """A post category."""

    parent: int = Field(description="Parent category id, 0 for a top-level category.")


def category_from_wp(data: dict[str, Any]) -> Category:
    return Category(**term_fields(data), parent=data.get("parent", 0))
