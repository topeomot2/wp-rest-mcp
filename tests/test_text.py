import pytest

from wp_rest_mcp.text import html_to_text


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<p>Hello <strong>world</strong></p>\n", "Hello world"),
        ("It&#8217;s &amp; more&hellip;", "It\u2019s & more\u2026"),
        ("<p>One</p>\n\n<p>Two   three</p>", "One Two three"),
        ("<p>Line<br>break</p>", "Line break"),
        ("", ""),
        ("Plain text", "Plain text"),
    ],
)
def test_html_to_text(html: str, expected: str) -> None:
    assert html_to_text(html) == expected


def test_html_to_text_drops_script_and_style() -> None:
    html = "<style>p{color:red}</style><p>Kept</p><script>alert(1)</script>"
    assert html_to_text(html) == "Kept"
