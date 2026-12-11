# AGENTS.md

Guidance for AI coding agents (and humans) working in this repo.

## Project overview

`wp-rest-mcp` is a local [MCP](https://modelcontextprotocol.io) server for the WordPress REST API. It is published on GitHub and PyPI, and users run it with `uvx wp-rest-mcp`, giving their site URL, username and an Application Password through environment variables.

**Current scope is Tier 1 only:** posts, pages, media, categories, tags, search and `users/me`. Do not add other endpoints (comments, plugins, themes, settings, custom types, etc.) unless asked.

## Tech stack

- Python 3.11 or newer, managed with [uv](https://docs.astral.sh/uv/) (build backend `uv_build`)
- `mcp[cli]` **v2**: the server class is `mcp.server.MCPServer`. This was `FastMCP` in v1; `mcp.server.fastmcp` no longer exists. Check the installed SDK before copying v1 examples.
- `httpx` (async) for HTTP, `pydantic` v2 for models, `pydantic-settings` for config
- Dev: `pytest`, `pytest-asyncio` (`asyncio_mode = "auto"`), `respx`, `ruff`, `pyright`

## Repo layout

```
src/wp_rest_mcp/
  server.py        # wiring only: create_server(settings=None) builds the MCPServer; main() runs stdio (or --version)
  settings.py      # Settings (WP_* env vars / .env); get_settings() is cached
  context.py       # AppContext + lifespan: shared WordPressClient + Settings; get_client(ctx), get_app_settings(ctx)
  client.py        # WordPressClient: base URL, Basic auth, timeout, get/get_page/post/delete/upload
  errors.py        # maps HTTP status / WP error bodies / connection errors to ToolError
  text.py          # html_to_text() for rendered titles, excerpts and content
  uploads.py       # read_upload() checks a local file (type, hidden, folders, size); content_disposition()
  models/          # one module per resource: compact pydantic results + from-WP converters
    common.py      # Paginated[T].from_page + shared converters (rendered_text, content_text, ...)
    terms.py       # Term + converters shared by categories and tags (tags use Term as is)
    posts.py
    pages.py
    categories.py
    media.py
    search.py      # SearchResult; term hits carry the taxonomy in WordPress's "type"
    users.py       # CurrentUser, curated CAPABILITIES
  tools/           # one module per resource, each with register(server)
    __init__.py    # register_all(server) calls every resource's register()
    posts.py       # list_posts, get_post, save_post, delete_post
    pages.py       # list_pages, get_page, save_page, delete_page
    categories.py  # list_categories, get_category, save_category, delete_category
    tags.py        # list_tags, get_tag, save_tag, delete_tag
    terms.py       # Taxonomy: list/get/save/delete logic shared by categories and tags (no tools)
    media.py       # list_media, get_media, upload_media, update_media, delete_media
    search.py      # search_site
    users.py       # get_current_user (users/me)
  __main__.py      # python -m wp_rest_mcp
  py.typed
tests/             # mirrors src/: test_client.py, test_text.py, tools/test_pages.py, ...
  conftest.py      # settings and server fixtures (open with `async with Client(server)` in the test)
  helpers.py       # error_text, request_body, list_tools_by_name for tool tests
  payloads.py      # realistic WordPress JSON builders, e.g. wp_post(**overrides), wp_page(**overrides), wp_media(**overrides)
docs/README_TEMPLATE.md      # required README structure; read before editing README.md
scripts/setup-wordpress.sh   # installs + seeds the local Docker site, writes .env
scripts/install-mcp-publisher.sh  # pinned, cosign-verified mcp-publisher for CI and releases
server.json        # MCP Registry listing (io.github.topeomot2/wp-rest-mcp); version must match pyproject.toml
.github/workflows/
  ci.yml           # ruff, pyright, pytest on Python 3.11-3.13, server.json validation; also called by release.yml
  release.yml      # on a v* tag: checks, build, TestPyPI, PyPI + MCP Registry (final versions only), GitHub Release
.github/pull_request_template.md
CHANGELOG.md       # Keep a Changelog; release notes come from here
docker-compose.yml # local WordPress + MariaDB + wpcli (profile "tools")
Makefile           # make wp-* targets
.pre-commit-config.yaml  # prek hooks: ruff + pyright via uv run
```

Adding a resource (e.g. categories): add `models/categories.py` and `tools/categories.py` with `register(server)`, call it from `tools/register_all()`, and add `tests/tools/test_categories.py`, and add the new tool names to `tests/test_smoke.py`. Reuse the converters in `models/common.py` rather than copying them, and build list results with `Paginated[X].from_page(result, items, page=..., per_page=...)`. Tool tests import `error_text`, `request_body` and `list_tools_by_name` from `tests/helpers.py` instead of redefining them. A new taxonomy (terms with no trash) defines a `Taxonomy` from `tools/terms.py` and keeps only the tool signatures and descriptions in its own module. Tools never use `httpx` directly; they call `get_client(ctx)` and convert results with the model helpers.

## Commands

```bash
uv sync                      # install deps (incl. dev group)
uv run prek install          # install the pre-commit hook (ruff check --fix, ruff format, pyright)
uv run prek run --all-files  # run the hooks on every file
uv run wp-rest-mcp           # run the server over stdio
uv run pytest                # tests
uv run ruff check .          # lint (add --fix to autofix)
uv run ruff format .         # format
uv run pyright               # type-check (strict)
uv build                     # build sdist + wheel into dist/
```

Local WordPress:

```bash
make wp-up      # docker compose up -d, then scripts/setup-wordpress.sh
make wp-setup   # re-run setup only (idempotent; rotates the app password)
make wp-shell   # bash in the wordpress container
make wp-down    # stop, keep data
make wp-reset   # stop and delete all data (volumes)
```

## Local WordPress

- Site <http://localhost:8080>, wp-admin <http://localhost:8080/wp-admin> as `admin` / `admin`.
- `WP_ENVIRONMENT_TYPE=local` is set, so Application Passwords work over plain http.
- The setup script seeds 3 posts (1 draft), 3 pages ("Team" is a child of "About"; `make wp-setup` adds it to sites seeded before it existed), 2 categories and 3 tags. It deletes and recreates the `wp-rest-mcp` Application Password on every run, then writes `WP_URL`, `WP_USERNAME` and `WP_APP_PASSWORD` to `.env`, creating it from `.env.example` if missing.
- Run WP-CLI with `docker compose run --rm wpcli wp <command>`.
- To start clean: `make wp-reset && make wp-up`.

## Coding standards

- Ruff (line length 100, rules `E W F I B UP SIM RUF ASYNC PT`) and pyright in **strict** mode must be clean. Avoid `# type: ignore` / `# pyright: ignore` unless there is no better fix, and give the specific rule.
- Full type hints everywhere, including tests. Use `X | None`, not `Optional`.
- All I/O is async: use one shared `httpx.AsyncClient`, and never call blocking `httpx` or `requests`.
- Tool inputs are typed parameters or pydantic models with `Field(description=...)`, so the generated JSON schema documents itself.
- Keep modules small and focused. No business logic in `server.py`; it only wires things together.
- Read config only through `Settings`/`get_settings()`, never `os.environ` directly.

## Tool design rules

- Group related actions into a few tools rather than one tool per endpoint, e.g. a posts tool with an `action` of `list | get | create | update | delete`, or a small set like `list_posts` / `get_post` / `save_post` / `delete_post`. Keep the total tool count low.
- Names are `snake_case` and descriptive. Descriptions say what the tool does, the important parameters, and what it returns, written for an LLM reader.
- Annotate every tool with `ToolAnnotations`. Read-only tools set `read_only_hint=True`. Tools that write must set `destructive_hint` explicitly: `True` if they can overwrite, replace or remove existing data (updates and deletes count, even when they only trash an item), and `False` only for purely additive writes. Set `idempotent_hint=False` when repeating a call has extra effects (e.g. creates a second item). `tests/tools/test_annotations.py` fails for any tool that leaves this out, and each resource's tests check its expected hints. There must be a test for every destructive tool that validates that `destructive_hint` is `True`.
- Deletes move items to the trash by default. Permanent deletion only when `force=True` is passed explicitly, and say so in the description.
- Where WordPress has no trash (media, categories, tags), the delete tool refuses unless `force=True` is passed, without calling WordPress, so permanent deletion is always explicit.
- List tools paginate: accept `page` and `per_page` (default 10, max 100), and return the total counts from `X-WP-Total` / `X-WP-TotalPages`.
- Return compact results: pick the useful fields (use `_fields` where possible), not the raw WordPress payload. Return rendered titles and excerpts as plain text.

## WordPress API conventions

- Base URL: `{WP_URL}/wp-json/wp/v2`. Build paths from `Settings.url`, and don't hardcode hosts.
- Auth: HTTP Basic with `WP_USERNAME` and `WP_APP_PASSWORD` (`app_password.get_secret_value()` only at the point of use).
- Timeouts come from `Settings.timeout`.
- Map errors to clear messages: WordPress error bodies have `code`, `message` and `data.status`. Turn 401/403/404/400 and connection errors into short, actionable errors (e.g. "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD"), never raw tracebacks.
- Discover post types and their REST bases through `/types` instead of assuming them. This is needed before supporting custom types (out of scope for now).
- Media uploads send the binary body with `Content-Disposition: attachment; filename=...` and the correct `Content-Type`, with metadata (title, alt_text, ...) as query params in the same request.
- Uploads read local files, so they go through `uploads.read_upload()`: an allow-list of media extensions (no text formats), no hidden files or folders below the home folder or the matching `WP_UPLOAD_DIRS` entry (checked after resolving symlinks), optional `WP_UPLOAD_DIRS` (matched with `samefile`, so letter case doesn't matter on macOS) and the `WP_MAX_UPLOAD_MB` cap. The file is opened once with `O_NOFOLLOW` and size-checked and read from that handle. Local file names are cleaned before they go in `Content-Disposition`. Read files off the event loop (`anyio.to_thread.run_sync`).
- Uploads use `WP_UPLOAD_TIMEOUT` (default 300 s), and an upload timeout tells the model to check `list_media` before retrying, since WordPress may already have stored the file.

## Testing

- New features and bug fixes follow the TDD skill in `.claude/skills/test-driven-development/`: write the test first, watch it fail, then implement. Mocking WordPress HTTP with respx counts as the "unavoidable" mock that skill allows, because the site is external.
- Unit tests mock HTTP with `respx`, and must never hit a real site. Test the server in-process with `mcp.Client(create_server(settings))` opened inside the test (not in an async fixture: the client's task group must enter and exit in the same task), and build `Settings` explicitly in tests (`Settings(_env_file=None)` plus `monkeypatch.setenv`) so a developer's `.env` doesn't leak in.
- Every new tool needs tests for: tool registration and schema (listed with the expected name and params), the success path (correct method, URL, params and body sent, and the compact result shape), pagination for list tools, `force` behaviour for deletes, and error mapping (at least 401 and 404).
- Use the Docker site for manual and end-to-end checks (`make wp-up`, then point an MCP client or `uv run wp-rest-mcp` at the `.env`). Any automated e2e tests must be opt-in (e.g. a marker that is skipped by default).

## Security

- Never log, print, return or commit credentials. Keep the Application Password as `SecretStr`, and don't include it in reprs, error messages or tool output.
- `.env` is gitignored and must stay that way. Only `.env.example` with placeholder values is committed.
- The Docker credentials (`admin`/`admin`, DB passwords) are for local testing only.

## Releasing

Releases are published to PyPI by `.github/workflows/release.yml` with trusted publishing (no API tokens). The `testpypi` and `pypi` GitHub environments and the matching trusted publishers on TestPyPI and PyPI must exist; `pypi` requires a manual approval. Final versions are then listed on the [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.topeomot2/wp-rest-mcp`, logging in with GitHub OIDC (no secret).

1. On a branch, bump the version with `uv version --bump patch|minor|major` (or `uv version X.Y.Z`), which also updates `uv.lock`. Set the same version in both `version` fields of `server.json`; `tests/test_server_json.py` fails until they match.
2. In `CHANGELOG.md`, move the `Unreleased` entries into a new `## [X.Y.Z] - YYYY-MM-DD` section and update the compare links at the bottom.
3. Open a PR, get the checks green and merge it.
4. Tag the merge commit on `main` and push the tag: `git tag vX.Y.Z && git push origin vX.Y.Z`. The tag must equal `v` + the project version, or the build fails.
5. The workflow runs the checks, builds and smoke-tests the package, publishes to TestPyPI, then waits for approval of the `pypi` deployment in the Actions run. After approval it publishes to PyPI, publishes `server.json` to the MCP Registry and creates the GitHub Release with the CHANGELOG section as notes.

Pre-release tags (`vX.Y.ZrcN`, `aN`, `bN`, `.devN`) go to TestPyPI only and create a GitHub pre-release; they use the CHANGELOG section of `X.Y.Z`, so add that section before tagging. A version number can only be uploaded once to each index, and a registry version's metadata can't be changed after it is published, so fix a broken release (or a wrong `server.json`) with a new version. If only the registry job fails, re-run that job.

`server.json` lists the settings clients should ask for. When a `WP_*` setting is added, renamed or gets a new default, update its `environmentVariables` entry too. To move to a newer `mcp-publisher`, change `MCP_PUBLISHER_VERSION` in `scripts/install-mcp-publisher.sh` to a release tag.

Agents never create or push tags, bump versions for release or approve deployments unless the user asks for that step.

## Definition of done and Git

A change is done when:

1. `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` and `uv run pytest` all pass.
2. New behaviour has tests (see Testing).
3. README (user-facing usage and tool list) and this file (if conventions or layout changed) are updated. When editing README.md, read `docs/README_TEMPLATE.md` first; `tests/test_readme.py` checks the section order and the mcp-name marker.

Git:

- **Do not commit, push or open PRs unless the user asks.** Never push tags unless asked: a pushed `v*` tag starts a release.
- PR descriptions follow `.github/pull_request_template.md` (Summary, Testing). No "Requested by" lines, project-thread links or "Generated with/by Claude Code" footers.
- Commit messages: short imperative subject (≤ 72 chars, e.g. "Add posts tools"), blank line, then a body explaining why when useful.
- Never commit `.env`, `dist/`, `.venv/` or caches.
