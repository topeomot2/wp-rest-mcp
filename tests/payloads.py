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
