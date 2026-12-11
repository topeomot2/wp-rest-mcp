"""Current-user model and converter from WordPress JSON."""

from typing import Any

from pydantic import BaseModel, Field

from wp_rest_mcp.text import html_to_text

ME_FIELDS = (
    "id",
    "username",
    "name",
    "email",
    "slug",
    "link",
    "description",
    "roles",
    "locale",
    "registered_date",
    "capabilities",
)

# Content capabilities worth reporting, in display order. Everything else WordPress
# returns (role names, level_*, admin caps) is dropped.
CAPABILITIES = (
    "edit_posts",
    "publish_posts",
    "edit_published_posts",
    "edit_others_posts",
    "delete_posts",
    "delete_published_posts",
    "edit_pages",
    "publish_pages",
    "edit_others_pages",
    "delete_pages",
    "upload_files",
    "manage_categories",
)


class CurrentUser(BaseModel):
    """The WordPress user the configured credentials sign in as."""

    id: int = Field(description="User id; use it as author in list_posts.")
    username: str = Field(description="Login name.")
    name: str = Field(description="Display name.")
    email: str
    slug: str
    link: str = Field(description="Author archive URL.")
    description: str = Field(description="Biographical info as plain text.")
    roles: list[str]
    locale: str
    registered_date: str = Field(description="Registration date (ISO 8601).")
    capabilities: list[str] = Field(
        description="Content actions this user is allowed, e.g. publish_posts, upload_files."
    )


def current_user_from_wp(data: dict[str, Any]) -> CurrentUser:
    """Convert a users/me response. Raises KeyError naming a missing field."""
    granted: dict[str, Any] = data["capabilities"] or {}
    return CurrentUser(
        id=data["id"],
        username=data["username"],
        name=data["name"],
        email=data["email"],
        slug=data["slug"],
        link=data["link"],
        description=html_to_text(str(data["description"])),
        roles=data["roles"],
        locale=data["locale"],
        registered_date=data["registered_date"],
        capabilities=[cap for cap in CAPABILITIES if granted.get(cap) is True],
    )
