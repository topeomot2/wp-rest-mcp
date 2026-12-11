from wp_rest_mcp.client import Page
from wp_rest_mcp.models.common import Paginated


def test_paginated_from_page_takes_totals_from_the_page() -> None:
    result = Page(items=[{"id": 1}, {"id": 2}], total=12, total_pages=6)

    paginated = Paginated[int].from_page(
        result, [item["id"] for item in result.items], page=3, per_page=2
    )

    assert paginated == Paginated[int](items=[1, 2], page=3, per_page=2, total=12, total_pages=6)
