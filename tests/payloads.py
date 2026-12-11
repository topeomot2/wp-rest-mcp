"""Realistic WordPress REST API payloads for tests."""

from typing import Any


def wp_post(**overrides: Any) -> dict[str, Any]:
    """A post as GET /wp/v2/posts/{id} returns it (view context)."""
    post: dict[str, Any] = {
        "id": 42,
        "date": "2026-11-30T09:15:00",
        "modified": "2026-12-01T10:00:00",
        "slug": "hello-world",
        "status": "publish",
        "link": "https://wp.test/hello-world/",
        "title": {"rendered": "Hello &#8220;World&#8221;"},
        "content": {
            "rendered": "<p>First <strong>paragraph</strong>.</p>\n<p>Second.</p>\n",
            "protected": False,
        },
        "excerpt": {"rendered": "<p>A short &amp; sweet intro&hellip;</p>\n", "protected": False},
        "author": 1,
        "featured_media": 0,
        "categories": [3],
        "tags": [7, 8],
    }
    post.update(overrides)
    return post


def wp_page(**overrides: Any) -> dict[str, Any]:
    """A page as GET /wp/v2/pages/{id} returns it (view context)."""
    page: dict[str, Any] = {
        "id": 12,
        "date": "2026-11-20T08:00:00",
        "modified": "2026-12-02T11:30:00",
        "slug": "team",
        "status": "publish",
        "link": "https://wp.test/about/team/",
        "title": {"rendered": "Our &amp; Team"},
        "content": {
            "rendered": "<h2>People</h2>\n<p>Meet <em>everyone</em>.</p>\n",
            "protected": False,
        },
        "excerpt": {"rendered": "<p>Who we are &amp; what we do</p>\n", "protected": False},
        "author": 1,
        "featured_media": 0,
        "parent": 10,
        "menu_order": 2,
        "template": "",
    }
    page.update(overrides)
    return page


def wp_category(**overrides: Any) -> dict[str, Any]:
    """A category as GET /wp/v2/categories/{id} returns it (view context)."""
    category: dict[str, Any] = {
        "id": 3,
        "count": 2,
        "description": "<p>Company &amp; product news</p>",
        "link": "https://wp.test/category/news/",
        "name": "News &amp; Events",
        "slug": "news",
        "taxonomy": "category",
        "parent": 0,
        "meta": [],
    }
    category.update(overrides)
    return category


def wp_tag(**overrides: Any) -> dict[str, Any]:
    """A tag as GET /wp/v2/tags/{id} returns it (view context)."""
    tag: dict[str, Any] = {
        "id": 7,
        "count": 3,
        "description": "Posts about <em>Python</em> &amp; tooling",
        "link": "https://wp.test/tag/python/",
        "name": "Python &amp; Tools",
        "slug": "python",
        "taxonomy": "post_tag",
        "meta": [],
    }
    tag.update(overrides)
    return tag


def wp_media(**overrides: Any) -> dict[str, Any]:
    """An image as GET /wp/v2/media/{id} returns it (view context)."""
    media: dict[str, Any] = {
        "id": 30,
        "date": "2026-12-05T14:00:00",
        "slug": "sunset",
        "link": "https://wp.test/sunset/",
        "title": {"rendered": "Sunset &amp; Sea"},
        "author": 1,
        "caption": {"rendered": "<p>Taken at <em>dusk</em></p>\n"},
        "alt_text": "Orange sky over the sea",
        "media_type": "image",
        "mime_type": "image/png",
        "description": {"rendered": '<p class="attachment">A calm evening.</p>\n'},
        "post": 42,
        "source_url": "https://wp.test/wp-content/uploads/2026/12/sunset.png",
        "media_details": {
            "width": 1600,
            "height": 900,
            "file": "2026/12/sunset.png",
            "filesize": 204800,
            "sizes": {
                "thumbnail": {
                    "file": "sunset-150x150.png",
                    "width": 150,
                    "height": 150,
                    "mime_type": "image/png",
                    "source_url": "https://wp.test/wp-content/uploads/2026/12/sunset-150x150.png",
                },
                "full": {
                    "file": "sunset.png",
                    "width": 1600,
                    "height": 900,
                    "mime_type": "image/png",
                    "source_url": "https://wp.test/wp-content/uploads/2026/12/sunset.png",
                },
            },
            "image_meta": {"camera": "", "keywords": []},
        },
    }
    media.update(overrides)
    return media


def wp_pdf(**overrides: Any) -> dict[str, Any]:
    """A PDF as GET /wp/v2/media/{id} returns it: no sizes, details may be an empty array."""
    return wp_media(
        **{
            "id": 31,
            "slug": "menu",
            "title": {"rendered": "Menu"},
            "media_type": "file",
            "mime_type": "application/pdf",
            "post": None,
            "source_url": "https://wp.test/wp-content/uploads/2026/12/menu.pdf",
            "media_details": [],
            **overrides,
        }
    )


def wp_search_result(**overrides: Any) -> dict[str, Any]:
    """A hit as GET /wp/v2/search returns it, links included."""
    result: dict[str, Any] = {
        "id": 42,
        "title": "Hello &#8220;World&#8221;",
        "url": "https://wp.test/2026/01/15/hello-world/",
        "type": "post",
        "subtype": "post",
        "_links": {
            "self": [{"embeddable": True, "href": "https://wp.test/wp-json/wp/v2/posts/42"}],
            "about": [{"href": "https://wp.test/wp-json/wp/v2/types/post"}],
            "collection": [{"href": "https://wp.test/wp-json/wp/v2/search"}],
        },
    }
    result.update(overrides)
    return result


def wp_term_search_result(**overrides: Any) -> dict[str, Any]:
    """A term hit from GET /wp/v2/search?type=term.

    WordPress puts the taxonomy in ``type`` and sends no ``subtype`` for terms.
    """
    result: dict[str, Any] = {
        "id": 3,
        "title": "News &amp; Events",
        "url": "https://wp.test/category/news/",
        "type": "category",
        "_links": {
            "self": [{"embeddable": True, "href": "https://wp.test/wp-json/wp/v2/categories/3"}],
            "about": [{"href": "https://wp.test/wp-json/wp/v2/taxonomies/category"}],
            "collection": [{"href": "https://wp.test/wp-json/wp/v2/search"}],
        },
    }
    result.update(overrides)
    return result


def wp_user_me(**overrides: Any) -> dict[str, Any]:
    """The signed-in admin as GET /wp/v2/users/me?context=edit returns it."""
    user: dict[str, Any] = {
        "id": 1,
        "username": "admin",
        "name": "Site Admin",
        "first_name": "Site",
        "last_name": "Admin",
        "email": "admin@example.com",
        "url": "",
        "description": "<p>Runs the site &amp; writes the news.</p>",
        "link": "https://wp.test/author/admin/",
        "locale": "en_US",
        "nickname": "admin",
        "slug": "admin",
        "roles": ["administrator"],
        "registered_date": "2026-12-10T22:13:35+00:00",
        "capabilities": {
            "switch_themes": True,
            "manage_categories": True,
            "upload_files": True,
            "edit_pages": True,
            "publish_pages": True,
            "edit_others_pages": True,
            "delete_pages": True,
            "edit_posts": True,
            "edit_others_posts": True,
            "edit_published_posts": True,
            "publish_posts": True,
            "delete_posts": True,
            "delete_published_posts": False,
            "manage_options": True,
            "level_10": True,
            "level_0": True,
            "unfiltered_upload": False,
            "administrator": True,
        },
        "extra_capabilities": {"administrator": True},
        "avatar_urls": {"96": "https://secure.gravatar.com/avatar/x?s=96"},
        "meta": {"persisted_preferences": []},
    }
    user.update(overrides)
    return user
