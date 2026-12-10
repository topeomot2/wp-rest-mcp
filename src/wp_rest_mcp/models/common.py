"""Models shared by every resource."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Paginated(BaseModel, Generic[T]):
    """One page of results plus the totals WordPress reports."""

    items: list[T]
    page: int = Field(description="Page number returned, starting at 1.")
    per_page: int = Field(description="Maximum items per page.")
    total: int = Field(description="Total matching items across all pages.")
    total_pages: int = Field(description="Total number of pages.")
