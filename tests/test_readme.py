"""README.md must follow docs/README_TEMPLATE.md: same ## sections, same order."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
TEMPLATE = ROOT / "docs" / "README_TEMPLATE.md"
MCP_NAME_MARKER = "<!-- mcp-name: io.github.topeomot2/wp-rest-mcp -->"


def section_headings(path: Path) -> list[str]:
    """Return the level-2 headings of a Markdown file, skipping fenced code blocks."""
    headings: list[str] = []
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            headings.append(line[3:].strip())
    return headings


def test_template_defines_sections() -> None:
    assert section_headings(TEMPLATE)


def test_readme_sections_match_template() -> None:
    assert section_headings(README) == section_headings(TEMPLATE), (
        "README.md sections must match docs/README_TEMPLATE.md (same names, same order)"
    )


def test_readme_has_title_and_mcp_name_marker() -> None:
    text = README.read_text(encoding="utf-8")
    assert text.startswith("# wp-rest-mcp\n")
    assert MCP_NAME_MARKER in text, "the MCP Registry needs the mcp-name marker in README.md"
