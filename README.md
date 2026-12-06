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
