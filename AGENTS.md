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
  server.py        # create_server() builds the MCPServer; main() is the console script (stdio)
  settings.py      # Settings (WP_* env vars / .env); get_settings() is cached
  __main__.py      # python -m wp_rest_mcp
  py.typed
tests/             # pytest; test_smoke.py covers server startup and settings
scripts/setup-wordpress.sh   # installs + seeds the local Docker site, writes .env
docker-compose.yml # local WordPress + MariaDB + wpcli (profile "tools")
Makefile           # make wp-* targets
```

Planned, not yet present: an HTTP client module (e.g. `client.py`) wrapping httpx, and a `tools/` package with one module per resource group (`posts.py`, `media.py`, ...), each registering its tools on the server from `create_server()`.

## Commands

```bash
uv sync                      # install deps (incl. dev group)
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
- The setup script seeds 3 posts (1 draft), 2 pages, 2 categories and 3 tags. It deletes and recreates the `wp-rest-mcp` Application Password on every run, then writes `WP_URL`, `WP_USERNAME` and `WP_APP_PASSWORD` to `.env`, creating it from `.env.example` if missing.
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
- Deletes move items to the trash by default. Permanent deletion only when `force=True` is passed explicitly, and say so in the description.
- List tools paginate: accept `page` and `per_page` (default 10, max 100), and return the total counts from `X-WP-Total` / `X-WP-TotalPages`.
- Return compact results: pick the useful fields (use `_fields` where possible), not the raw WordPress payload. Return rendered titles and excerpts as plain text.

## WordPress API conventions

- Base URL: `{WP_URL}/wp-json/wp/v2`. Build paths from `Settings.url`, and don't hardcode hosts.
- Auth: HTTP Basic with `WP_USERNAME` and `WP_APP_PASSWORD` (`app_password.get_secret_value()` only at the point of use).
- Timeouts come from `Settings.timeout`.
- Map errors to clear messages: WordPress error bodies have `code`, `message` and `data.status`. Turn 401/403/404/400 and connection errors into short, actionable errors (e.g. "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD"), never raw tracebacks.
- Discover post types and their REST bases through `/types` instead of assuming them. This is needed before supporting custom types (out of scope for now).
- Media uploads send the binary body with `Content-Disposition: attachment; filename=...` and the correct `Content-Type`.

## Testing

- New features and bug fixes follow the TDD skill in `.claude/skills/test-driven-development/`: write the test first, watch it fail, then implement. Mocking WordPress HTTP with respx counts as the "unavoidable" mock that skill allows, because the site is external.
- Unit tests mock HTTP with `respx`, and must never hit a real site. Test the server in-process with `mcp.Client(create_server())`, and build `Settings` explicitly in tests (`Settings(_env_file=None)` plus `monkeypatch.setenv`) so a developer's `.env` doesn't leak in.
- Every new tool needs tests for: tool registration and schema (listed with the expected name and params), the success path (correct method, URL, params and body sent, and the compact result shape), pagination for list tools, `force` behaviour for deletes, and error mapping (at least 401 and 404).
- Use the Docker site for manual and end-to-end checks (`make wp-up`, then point an MCP client or `uv run wp-rest-mcp` at the `.env`). Any automated e2e tests must be opt-in (e.g. a marker that is skipped by default).

## Security

- Never log, print, return or commit credentials. Keep the Application Password as `SecretStr`, and don't include it in reprs, error messages or tool output.
- `.env` is gitignored and must stay that way. Only `.env.example` with placeholder values is committed.
- The Docker credentials (`admin`/`admin`, DB passwords) are for local testing only.

## Definition of done and Git

A change is done when:

1. `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` and `uv run pytest` all pass.
2. New behaviour has tests (see Testing).
3. README (user-facing usage and tool list) and this file (if conventions or layout changed) are updated.

Git:

- **Do not commit, push or open PRs unless the user asks.**
- Commit messages: short imperative subject (≤ 72 chars, e.g. "Add posts tools"), blank line, then a body explaining why when useful.
- Never commit `.env`, `dist/`, `.venv/` or caches.
