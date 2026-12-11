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
