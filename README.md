# wp-rest-mcp

<!-- mcp-name: io.github.topeomot2/wp-rest-mcp -->

[![PyPI](https://img.shields.io/pypi/v/wp-rest-mcp)](https://pypi.org/project/wp-rest-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/wp-rest-mcp)](https://pypi.org/project/wp-rest-mcp/)
[![CI](https://github.com/topeomot2/wp-rest-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/topeomot2/wp-rest-mcp/actions/workflows/ci.yml)

## Overview

wp-rest-mcp is a [Model Context Protocol](https://modelcontextprotocol.io) server that lets an AI assistant work with a WordPress site through the WordPress REST API. It runs on your computer over stdio, signs in as one WordPress user with an Application Password, and gives the assistant 23 tools for posts, pages, media (including uploads), categories, tags, site search and the signed-in user.

Status: alpha. Tool names and inputs may still change before 1.0.

## Requirements

- **uv**, to run the server with `uvx` ([install uv](https://docs.astral.sh/uv/getting-started/installation/)). uv fetches Python 3.11 or newer for you if you don't have it. `uvx` must be on the `PATH` your MCP client sees: desktop apps may not read your shell profile (see [Troubleshooting](https://github.com/topeomot2/wp-rest-mcp#troubleshooting)). `pipx` or `pip` work too (see [Quick start](https://github.com/topeomot2/wp-rest-mcp#quick-start)).
- **A WordPress site, version 5.6 or newer**, with the REST API reachable at `https://your-site/wp-json/`. Self-hosted WordPress and WordPress.com plans that allow plugins both work, as long as Application Passwords are not turned off by a security plugin or host.
- **HTTPS.** WordPress only accepts Application Passwords over HTTPS, except on sites set up as local development sites.
- **A WordPress user** for the server to act as, and an **Application Password** for that user. This is a separate password WordPress generates for apps, not the user's login password.
- **An MCP client**, such as Claude Desktop, Claude Code, Cursor, VS Code or Codex.

## Quick start

1. Install uv:

   ```bash
   # macOS and Linux
   curl -LsSf https://astral.sh/uv/install.sh | sh
   # Windows (PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Create an Application Password. In wp-admin, go to **Users → Profile → Application Passwords**, enter a name such as `wp-rest-mcp`, and click **Add New Application Password**. Copy the password it shows (it looks like `abcd EFGH 1234 ijkl MNOP 5678`); WordPress shows it only once.

3. Check that the credentials work before you configure a client:

   ```bash
   curl -u "your-username:abcd EFGH 1234 ijkl MNOP 5678" \
     "https://example.com/wp-json/wp/v2/users/me?context=edit"
   ```

   A JSON object with your user's `id` and `roles` means you're ready. An error here will also be an error in the server; see [Troubleshooting](https://github.com/topeomot2/wp-rest-mcp#troubleshooting).

4. Check that the server runs:

   ```bash
   uvx wp-rest-mcp --version
   ```

5. Add the server to your client using [Client configuration](https://github.com/topeomot2/wp-rest-mcp#client-configuration), restart the client, and ask the assistant: *"Who am I signed in as on WordPress?"* It should call `get_current_user` and answer with your username and roles. Then ask: *"List the five latest posts on my WordPress site."* It should call `list_posts` and list them.

Other ways to run it: `pipx run wp-rest-mcp`, or `pip install wp-rest-mcp` and then `wp-rest-mcp`. `uvx` reuses the version it has cached, so use `uvx wp-rest-mcp@latest` to upgrade, or `uvx wp-rest-mcp@0.1.0` to pin a version.

## Client configuration

Every client starts the server with `uvx wp-rest-mcp` and passes these settings as environment variables. The server also reads a `.env` file in its working directory.

| Variable            | Required | Description |
| ------------------- | -------- | ----------- |
| `WP_URL`            | Yes      | Your site's address, e.g. `https://example.com` |
| `WP_USERNAME`       | Yes      | The WordPress user the server acts as |
| `WP_APP_PASSWORD`   | Yes      | An [Application Password](https://make.wordpress.org/core/2020/11/05/application-passwords-integration-guide/) for that user, not the login password |
| `WP_TIMEOUT`        | No       | HTTP timeout in seconds (default `30`) |
| `WP_UPLOAD_TIMEOUT` | No       | HTTP timeout for `upload_media`, in seconds (default `300`). WordPress resizes images before it answers, so large uploads take longer. |
| `WP_MAX_UPLOAD_MB`  | No       | Largest file `upload_media` will send, in MB (default `50`). The site's own upload limit still applies. |
| `WP_UPLOAD_DIRS`    | No       | Folders `upload_media` may read from, separated like `PATH` (`:` on macOS and Linux, `;` on Windows). Unset allows any folder. |

Each client's section below gives the config file location and format: JSON for Claude Desktop, Cursor and VS Code, a TOML file or a CLI command for Codex, and a CLI command for Claude Code. The examples name the server `wordpress`. Replace the example values with your own.

### Claude Desktop

Open the config file from **Settings → Developer → Edit Config**:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "wordpress": {
      "command": "uvx",
      "args": ["wp-rest-mcp"],
      "env": {
        "WP_URL": "https://example.com",
        "WP_USERNAME": "your-username",
        "WP_APP_PASSWORD": "xxxx xxxx xxxx xxxx xxxx xxxx"
      }
    }
  }
}
```

Quit and reopen Claude Desktop completely after saving.

### Claude Code

```bash
claude mcp add --transport stdio --scope user \
  --env WP_URL=https://example.com \
  --env WP_USERNAME=your-username \
  --env "WP_APP_PASSWORD=xxxx xxxx xxxx xxxx xxxx xxxx" \
  wordpress -- uvx wp-rest-mcp
```

Leave out `--scope user` to add it to the current project only. Check it with `claude mcp list`.

### Cursor

Add it to `.cursor/mcp.json` in your project, or to `~/.cursor/mcp.json` for every project:

```json
{
  "mcpServers": {
    "wordpress": {
      "command": "uvx",
      "args": ["wp-rest-mcp"],
      "env": {
        "WP_URL": "https://example.com",
        "WP_USERNAME": "your-username",
        "WP_APP_PASSWORD": "xxxx xxxx xxxx xxxx xxxx xxxx"
      }
    }
  }
}
```

### VS Code

Add it to `.mcp.json` in the root of your workspace. `${WP_APP_PASSWORD}` reads the Application Password from your environment, so it isn't stored in the file:

```json
{
  "mcpServers": {
    "wordpress": {
      "type": "stdio",
      "command": "uvx",
      "args": ["wp-rest-mcp"],
      "env": {
        "WP_URL": "https://example.com",
        "WP_USERNAME": "your-username",
        "WP_APP_PASSWORD": "${WP_APP_PASSWORD}"
      }
    }
  }
}
```

### Codex

Add it from the command line:

```bash
codex mcp add wordpress \
  --env WP_URL=https://example.com \
  --env WP_USERNAME=your-username \
  --env "WP_APP_PASSWORD=xxxx xxxx xxxx xxxx xxxx xxxx" \
  -- uvx wp-rest-mcp
```

Or add it to `~/.codex/config.toml`. `env_vars` forwards `WP_APP_PASSWORD` from your environment, so it isn't stored in the file:

```toml
[mcp_servers.wordpress]
command = "uvx"
args = ["wp-rest-mcp"]
env = { WP_URL = "https://example.com", WP_USERNAME = "your-username" }
env_vars = ["WP_APP_PASSWORD"]
```

Check it with `codex mcp list`, or `/mcp` inside Codex.

## Tools

| Tool          | What it does |
| ------------- | ------------ |
| `list_posts`  | List posts with search and filters (status, categories, tags, author, date range), sorting and pagination (`page`, `per_page` up to 100). Returns compact summaries plus `total` and `total_pages`. |
| `get_post`    | Get one post by id. `content_format="text"` (default) returns plain text; `"raw"` returns the stored block markup for editing. |
| `save_post`   | Create a post, or update one when `id` is given. Only the fields you pass are sent. New posts are drafts unless you pass `status="publish"`; use `status="future"` with a `date` to schedule. |
| `delete_post` | Move a post to the trash. Pass `force=true` to delete it permanently. |
| `list_pages`  | List pages with search and filters (status, `parent` for the page hierarchy with `0` for top-level pages, author, date range), sorting (including `menu_order`) and pagination. Returns compact summaries plus `total` and `total_pages`. |
| `get_page`    | Get one page by id, with its template and parent. `content_format` works as in `get_post`. |
| `save_page`   | Create a page, or update one when `id` is given. Supports `excerpt`, `parent`, `menu_order` and `template`. Only the fields you pass are sent. New pages are drafts unless you pass `status="publish"`; use `status="future"` with a `date` to schedule. |
| `delete_page` | Move a page to the trash. Pass `force=true` to delete it permanently; child pages move up to its parent. |
| `list_media`  | List the media library with search and filters (`media_type`, `mime_type`, `parent` post with `0` for unattached, author, date range), sorting and pagination. Returns compact summaries (with `source_url`, and width and height for images) plus `total` and `total_pages`. |
| `get_media`   | Get one media item by id, with caption, description, file size and every generated image size. |
| `upload_media` | Upload a file from this computer by absolute path, with optional `title`, `alt_text`, `caption`, `description` and `post` to attach it to. Use the returned id as `featured_media` in `save_post` or `save_page`. |
| `update_media` | Update a media item's title, alt text, caption, description, attached post or slug. Only the fields you pass are sent. |
| `delete_media` | Delete a media item and its file. WordPress has no trash for media, so this always needs `force=true` and is permanent. |
| `list_categories` | List categories with search and filters (`parent` with `0` for top level, `post`, `include` ids, `slug`, `hide_empty`), sorting and pagination. Returns id, name, slug, description, post count, link and parent, plus `total` and `total_pages`. |
| `get_category` | Get one category by id. |
| `save_category` | Create a category (needs `name`), or update one when `id` is given. Only the fields you pass are sent. A duplicate name returns the existing category's id. |
| `delete_category` | Delete a category permanently. Categories have no trash, so it requires `force=true`; posts left without a category move to the default category. |
| `list_tags`   | List tags with search and filters (`post`, `include` ids, `slug`, `hide_empty`), sorting and pagination. Returns id, name, slug, description, post count and link, plus `total` and `total_pages`. |
| `get_tag`     | Get one tag by id. |
| `save_tag`    | Create a tag (needs `name`), or update one when `id` is given. Only the fields you pass are sent. A duplicate name returns the existing tag's id. |
| `delete_tag`  | Delete a tag permanently and remove it from every post. Tags have no trash, so it requires `force=true`. |
| `search_site` | Search published posts and pages (`type="post"`, default) or categories and tags (`type="term"`) by text in one call, optionally limited to `subtypes` and skipping `exclude` ids. Returns id, title, url, type and subtype per hit plus `total` and `total_pages`. Drafts aren't searched: use `list_posts` with `status="any"` for those. |
| `get_current_user` | Get the user the credentials sign in as: id, username, display name, email, roles and granted content capabilities (e.g. `publish_posts`, `upload_files`). Use the id as `author` in `list_posts`; also a quick connection and credentials check. |

## Security

- **The server can do whatever its WordPress user can do**, including publishing and permanently deleting content. Create a dedicated user with the lowest role that covers your work (Author or Editor rather than Administrator), and review what the assistant plans before you approve destructive tool calls.
- **Use an Application Password, never the login password.** Give each client its own named password so you can revoke one without the others, under **Users → Profile → Application Passwords**. Revoke it when you stop using it or if it may have leaked.
- **Keep the password out of version control.** Prefer the environment-variable forms above (VS Code's `${WP_APP_PASSWORD}`, Codex's `env_vars`), and don't commit config files or `.env` files that contain it.
- **Use HTTPS.** The Application Password is sent with every request.
- **Uploads read local files.** `upload_media` only sends media files (images, audio, video, PDF and office documents) and refuses hidden files and anything inside a hidden folder such as `~/.ssh`. Set `WP_UPLOAD_DIRS` to limit uploads to the folders you choose.

## Troubleshooting

Tool errors come back as short messages. The common ones:

| Message or symptom | What to check |
| ------------------ | ------------- |
| `Authentication failed: check WP_USERNAME and WP_APP_PASSWORD.` | Use the Application Password, not the login password, and the username (not the email or display name). Run the `curl` check from [Quick start](https://github.com/topeomot2/wp-rest-mcp#quick-start). If that also fails over HTTPS, a security plugin or the host may be turning off Application Passwords or stripping the `Authorization` header. |
| `Permission denied: ...` | The user's role can't do this, for example an Author editing someone else's post. Call `get_current_user` to see its roles and capabilities. |
| `WordPress redirected the request ...` | Set `WP_URL` to the site's exact address, including `https` and `www` if the site uses them. |
| `Could not reach your WordPress site ...` | Check `WP_URL` and that the site is up from this computer. |
| `WordPress returned a non-JSON response ...` | `WP_URL` may point to the wrong place, or a security plugin, firewall or maintenance page is blocking `/wp-json/`. |
| `The upload timed out ...` | WordPress may have saved the file anyway: check `list_media` before retrying. Raise `WP_UPLOAD_TIMEOUT` for large files. |
| `The file is larger than your WordPress site accepts ...` | Raise the site's upload limit (PHP `upload_max_filesize` and `post_max_size`) or upload a smaller file. |
| The client can't start the server (`spawn uvx ENOENT` or similar) | Desktop apps may not see your shell's `PATH`. Use the full path from `which uvx` (macOS and Linux) or `where uvx` (Windows) as `command`. |
| New tools or fixes don't show up | `uvx` reuses its cached version. Use `uvx wp-rest-mcp@latest` once, then restart the client. |

## Development

Requires [uv](https://docs.astral.sh/uv/). See [AGENTS.md](https://github.com/topeomot2/wp-rest-mcp/blob/main/AGENTS.md) for conventions and the release process.

```bash
uv sync
uv run prek install          # git hook: ruff + pyright on every commit
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run wp-rest-mcp           # run the server from source over stdio
```

### Local WordPress

[`docker-compose.yml`](https://github.com/topeomot2/wp-rest-mcp/blob/main/docker-compose.yml) gives you a throwaway WordPress site at <http://localhost:8080> for manual testing:

```bash
make wp-up        # docker compose up -d, then ./scripts/setup-wordpress.sh
```

The setup script installs the site, adds sample posts, pages, categories and tags, creates an Application Password for `admin`, and writes `WP_URL`, `WP_USERNAME` and `WP_APP_PASSWORD` to `.env`. It is safe to re-run; each run replaces the Application Password.

- wp-admin: <http://localhost:8080/wp-admin> (user `admin`, password `admin`)
- REST API: <http://localhost:8080/wp-json/>
- `make wp-shell` opens a shell in the WordPress container; run WP-CLI with `docker compose run --rm wpcli wp <command>`
- `make wp-down` stops it and keeps data; `make wp-reset` deletes all data

The site sets `WP_ENVIRONMENT_TYPE=local`, which lets Application Passwords work over plain http. Never use this setup in production.

## License

MIT. See [LICENSE](https://github.com/topeomot2/wp-rest-mcp/blob/main/LICENSE).
