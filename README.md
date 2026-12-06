# wp-rest-mcp

A local [Model Context Protocol](https://modelcontextprotocol.io) server for the WordPress REST API.

> Status: early scaffold. The server starts but exposes no tools yet.

## Configuration

Set these environment variables (or put them in a `.env` file in the working directory):

| Variable          | Description                                                     |
| ----------------- | --------------------------------------------------------------- |
| `WP_URL`          | Your site URL, e.g. `https://example.com`                       |
| `WP_USERNAME`     | The WordPress user the server acts as                           |
| `WP_APP_PASSWORD` | An [Application Password](https://make.wordpress.org/core/2020/11/05/application-passwords-integration-guide/) for that user |
| `WP_TIMEOUT`      | Optional HTTP timeout in seconds (default `30`)                 |

Create an Application Password in wp-admin under **Users → Profile → Application Passwords**.

## Usage with an MCP client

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

## Local WordPress

A Docker setup in `docker-compose.yml` gives you a throwaway WordPress site for manual testing at <http://localhost:8080>.

```bash
make wp-up        # docker compose up -d + ./scripts/setup-wordpress.sh
```

The setup script installs the site, adds sample posts, pages, categories and tags, creates an Application Password for `admin`, and writes `WP_URL`, `WP_USERNAME` and `WP_APP_PASSWORD` to `.env`. It is safe to re-run; each run replaces the Application Password.

- wp-admin: <http://localhost:8080/wp-admin> (user `admin`, password `admin`)
- REST API: <http://localhost:8080/wp-json/>
- `make wp-shell` opens a shell in the WordPress container; run WP-CLI with `docker compose run --rm wpcli wp <command>`
- `make wp-down` stops it and keeps data; `make wp-reset` deletes all data

The site sets `WP_ENVIRONMENT_TYPE=local`, which lets Application Passwords work over plain http. Never use this setup in production.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run pyright
```

Run the server locally over stdio:

```bash
uv run wp-rest-mcp
```

## License

MIT
