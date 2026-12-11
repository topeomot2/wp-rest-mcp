"""server.json (the MCP Registry listing) must agree with pyproject.toml and the README."""

import json
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SERVER_JSON = ROOT / "server.json"
PYPROJECT = ROOT / "pyproject.toml"
README = ROOT / "README.md"


def load_server_json() -> dict[str, Any]:
    return json.loads(SERVER_JSON.read_text(encoding="utf-8"))


def project_metadata() -> dict[str, Any]:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]


def test_versions_match_pyproject() -> None:
    server = load_server_json()
    version = project_metadata()["version"]
    assert server["version"] == version, "bump server.json version with pyproject.toml"
    assert [p["version"] for p in server["packages"]] == [version], (
        "bump packages[0].version in server.json with pyproject.toml"
    )


def test_package_is_this_pypi_project() -> None:
    (package,) = load_server_json()["packages"]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == project_metadata()["name"]


def test_name_matches_readme_marker() -> None:
    name = load_server_json()["name"]
    assert f"<!-- mcp-name: {name} -->" in README.read_text(encoding="utf-8")


def test_description_fits_registry_limit() -> None:
    assert len(load_server_json()["description"]) <= 100
