# wp-rest-mcp

<!-- mcp-name: io.github.topeomot2/wp-rest-mcp -->

[![PyPI](https://img.shields.io/pypi/v/wp-rest-mcp)](https://pypi.org/project/wp-rest-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/wp-rest-mcp)](https://pypi.org/project/wp-rest-mcp/)
[![CI](https://github.com/topeomot2/wp-rest-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/topeomot2/wp-rest-mcp/actions/workflows/ci.yml)

A local [Model Context Protocol](https://modelcontextprotocol.io) server for the WordPress REST API.

> Status: alpha. 23 tools cover posts, pages, media (including uploads), categories, tags, site search and the signed-in user.

## Install

The server runs on your computer and talks to your site over its REST API. The easiest way to run it is with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
# macOS and Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then `uvx` downloads and runs the latest release, with no separate install step. MCP clients start it for you (see [Client setup](https://github.com/topeomot2/wp-rest-mcp#client-setup)); to try it by hand:

```bash
uvx wp-rest-mcp --version
```

Other ways to run it:

- `pipx run wp-rest-mcp`
- `pip install wp-rest-mcp`, then run `wp-rest-mcp`
- Pin a version: `uvx wp-rest-mcp@0.1.0`
- Upgrade to the newest release: `uvx wp-rest-mcp@latest` (uvx otherwise reuses the version it has cached)

It needs Python 3.11 or newer; uv installs a suitable Python for you if needed.

## Configuration

Set these environment variables (or put them in a `.env` file in the working directory):

| Variable          | Description                                                     |
| ----------------- | --------------------------------------------------------------- |
| `WP_URL`          | Your site URL, e.g. `https://example.com`                       |
| `WP_USERNAME`     | The WordPress user the server acts as                           |
| `WP_APP_PASSWORD` | An [Application Password](https://make.wordpress.org/core/2020/11/05/application-passwords-integration-guide/) for that user |
| `WP_TIMEOUT`      | Optional HTTP timeout in seconds (default `30`)                 |
| `WP_UPLOAD_TIMEOUT` | Optional HTTP timeout for `upload_media`, in seconds (default `300`). WordPress resizes images before it answers, so large uploads take longer. |
| `WP_MAX_UPLOAD_MB` | Optional largest file `upload_media` will send, in MB (default `50`). The site's own upload limit still applies. |
| `WP_UPLOAD_DIRS`  | Optional folders `upload_media` may read from, separated like `PATH` (`:` on macOS and Linux, `;` on Windows). Unset allows any folder. |

Create an Application Password in wp-admin under **Users → Profile → Application Passwords**.

## Client setup

Every client starts the server with `uvx wp-rest-mcp` and passes the settings from [Configuration](https://github.com/topeomot2/wp-rest-mcp#configuration) as environment variables. Replace the example values with your own.

### Claude Desktop

Edit the config file (Settings → Developer → Edit Config):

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

Restart Claude Desktop completely after saving.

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

Add it to `.vscode/mcp.json` in your workspace. VS Code uses a `servers` key, and an input lets it prompt for the Application Password instead of storing it in the file:

```json
{
  "inputs": [
    {
      "type": "promptString",
      "id": "wp-app-password",
      "description": "WordPress Application Password",
      "password": true
    }
  ],
  "servers": {
    "wordpress": {
      "type": "stdio",
      "command": "uvx",
      "args": ["wp-rest-mcp"],
      "env": {
        "WP_URL": "https://example.com",
        "WP_USERNAME": "your-username",
        "WP_APP_PASSWORD": "${input:wp-app-password}"
      }
    }
  }
}
```

## Security

- The server can do anything the WordPress user can do, including editing and deleting content. Use a dedicated user with the lowest role that covers your work (for example Author or Editor rather than Administrator).
- Use an Application Password, never the account's login password. Give it a name you will recognise, and revoke it under **Users → Profile → Application Passwords** when you stop using it or if it may have leaked.
- Use HTTPS. Application Passwords are sent with every request, and WordPress only allows them over plain http on local development sites.
- Keep config files that hold the password out of version control.

## Tools

| Tool          | What it does |
| ------------- | ------------ |
| `list_posts`  | List posts with search and filters (status, categories, tags, author, date range), sorting and pagination (`page`, `per_page` up to 100). Returns compact summaries plus `total` and `total_pages`. |
| `get_post`    | Get one post by id. `content_format="text"` (default) returns plain text; `"raw"` returns the stored block markup for editing. |
| `save_post`   | Create a post, or update one when `id` is given. Only the fields you pass are sent. |
| `delete_post` | Move a post to the trash. Pass `force=true` to delete it permanently. |
| `list_pages`  | List pages with search and filters (status, `parent` for the page hierarchy with `0` for top-level pages, author, date range), sorting (including `menu_order`) and pagination. Returns compact summaries plus `total` and `total_pages`. |
| `get_page`    | Get one page by id, with its template and parent. `content_format` works as in `get_post`. |
| `save_page`   | Create a page, or update one when `id` is given. Supports `excerpt`, `parent`, `menu_order` and `template`. Only the fields you pass are sent. |
| `delete_page` | Move a page to the trash. Pass `force=true` to delete it permanently; child pages move up to its parent. |
| `list_categories` | List categories with search and filters (`parent` with `0` for top level, `post`, `include` ids, `slug`, `hide_empty`), sorting and pagination. Returns id, name, slug, description, post count, link and parent, plus `total` and `total_pages`. |
| `get_category` | Get one category by id. |
| `save_category` | Create a category (needs `name`), or update one when `id` is given. Only the fields you pass are sent. A duplicate name returns the existing category's id. |
| `delete_category` | Delete a category permanently. Categories have no trash, so it requires `force=true`; posts left without a category move to the default category. |
| `list_tags`   | List tags with search and filters (`post`, `include` ids, `slug`, `hide_empty`), sorting and pagination. Returns id, name, slug, description, post count and link, plus `total` and `total_pages`. |
| `get_tag`     | Get one tag by id. |
| `save_tag`    | Create a tag (needs `name`), or update one when `id` is given. Only the fields you pass are sent. A duplicate name returns the existing tag's id. |
| `delete_tag`  | Delete a tag permanently and remove it from every post. Tags have no trash, so it requires `force=true`. |
| `list_media`  | List the media library with search and filters (`media_type`, `mime_type`, `parent` post with `0` for unattached, author, date range), sorting and pagination. Returns compact summaries (with `source_url`, and width and height for images) plus `total` and `total_pages`. |
| `get_media`   | Get one media item by id, with caption, description, file size and every generated image size. |
| `upload_media` | Upload a file from this computer by absolute path, with optional `title`, `alt_text`, `caption`, `description` and `post` to attach it to. Use the returned id as `featured_media` in `save_post` or `save_page`. |
| `update_media` | Update a media item's title, alt text, caption, description, attached post or slug. Only the fields you pass are sent. |
| `delete_media` | Delete a media item and its file. WordPress has no trash for media, so this always needs `force=true` and is permanent. |
| `search_site` | Search published posts and pages (`type="post"`, default) or categories and tags (`type="term"`) by text in one call, optionally limited to `subtypes` and skipping `exclude` ids. Returns id, title, url, type and subtype per hit plus `total` and `total_pages`. Drafts aren't searched: use `list_posts` with `status="any"` for those. |
| `get_current_user` | Get the user the credentials sign in as: id, username, display name, email, roles and granted content capabilities (e.g. `publish_posts`, `upload_files`). Use the id as `author` in `list_posts`; also a quick connection and credentials check. |

`upload_media` only sends media files (images, audio, video, PDF and office documents), and refuses hidden files and anything inside a hidden folder such as `~/.ssh`. Dot folders above your home folder or above a `WP_UPLOAD_DIRS` entry are fine. Set `WP_UPLOAD_DIRS` to limit uploads to the folders you choose.

Errors come back as short messages, e.g. "Authentication failed: check WP_USERNAME and WP_APP_PASSWORD."

## Development

Requires [uv](https://docs.astral.sh/uv/). See [AGENTS.md](https://github.com/topeomot2/wp-rest-mcp/blob/main/AGENTS.md) for conventions and the release process.

```bash
uv sync
uv run prek install       # git hook: ruff + pyright on every commit
uv run prek run --all-files  # run the hooks by hand
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run pyright
```

Run the server locally over stdio:

```bash
uv run wp-rest-mcp
```

### Local WordPress

A Docker setup in [`docker-compose.yml`](https://github.com/topeomot2/wp-rest-mcp/blob/main/docker-compose.yml) gives you a throwaway WordPress site for manual testing at <http://localhost:8080>.

```bash
make wp-up        # docker compose up -d + ./scripts/setup-wordpress.sh
```

The setup script installs the site, adds sample posts, pages, categories and tags, creates an Application Password for `admin`, and writes `WP_URL`, `WP_USERNAME` and `WP_APP_PASSWORD` to `.env`. It is safe to re-run; each run replaces the Application Password.

- wp-admin: <http://localhost:8080/wp-admin> (user `admin`, password `admin`)
- REST API: <http://localhost:8080/wp-json/>
- `make wp-shell` opens a shell in the WordPress container; run WP-CLI with `docker compose run --rm wpcli wp <command>`
- `make wp-down` stops it and keeps data; `make wp-reset` deletes all data

The site sets `WP_ENVIRONMENT_TYPE=local`, which lets Application Passwords work over plain http. Never use this setup in production.

## License

MIT. See [LICENSE](https://github.com/topeomot2/wp-rest-mcp/blob/main/LICENSE).
