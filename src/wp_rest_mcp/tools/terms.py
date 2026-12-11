"""Logic shared by the category and tag tools. Registers no tools of its own."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from mcp.server.mcpserver.exceptions import ToolError

from wp_rest_mcp.client import ParamValue, WordPressClient
from wp_rest_mcp.models.common import Paginated
from wp_rest_mcp.models.terms import DeletedTerm, Term, deleted_term_from_wp

TermT = TypeVar("TermT", bound=Term)


@dataclass(frozen=True)
class Taxonomy(Generic[TermT]):
    """One taxonomy's REST base, wording and converters, e.g. tags or categories."""

    rest_base: str
    noun: str
    fields: tuple[str, ...]
    convert: Callable[[dict[str, Any]], TermT]
    page_type: type[Paginated[TermT]]
    delete_refusal: str

    @property
    def _fields(self) -> str:
        return ",".join(self.fields)

    async def list(
        self,
        client: WordPressClient,
        *,
        filters: Mapping[str, ParamValue],
        page: int,
        per_page: int,
    ) -> Paginated[TermT]:
        if filters.get("include") == []:
            # WordPress treats an empty include as no filter and returns everything.
            return self.page_type(items=[], page=page, per_page=per_page, total=0, total_pages=0)
        result = await client.get_page(
            self.rest_base,
            params={**filters, "page": page, "per_page": per_page, "_fields": self._fields},
        )
        return self.page_type(
            items=[self.convert(item) for item in result.items],
            page=page,
            per_page=per_page,
            total=result.total,
            total_pages=result.total_pages,
        )

    async def get(self, client: WordPressClient, id: int) -> TermT:
        data = await client.get(f"{self.rest_base}/{id}", params={"_fields": self._fields})
        return self.convert(data)

    async def save(
        self, client: WordPressClient, id: int | None, fields: Mapping[str, Any]
    ) -> TermT:
        """Create (no id, needs a name) or update with only the fields that are not None."""
        body = {key: value for key, value in fields.items() if value is not None}
        name = body.get("name")
        if id is None:
            if name is None or not str(name).strip():
                raise ToolError(f"Creating a {self.noun} needs a name.")
            data = await client.post(self.rest_base, json=body)
        else:
            if not body:
                raise ToolError("Nothing to update: pass at least one field to change.")
            if name is not None and not str(name).strip():
                raise ToolError(f"A {self.noun} name can't be blank.")
            data = await client.post(f"{self.rest_base}/{id}", json=body)
        return self.convert(data)

    async def delete(self, client: WordPressClient, id: int, *, force: bool) -> DeletedTerm:
        """Delete permanently; terms have no trash, so refuse unless force is True."""
        if not force:
            raise ToolError(self.delete_refusal)
        data = await client.delete(f"{self.rest_base}/{id}", params={"force": True})
        return deleted_term_from_wp(data)
