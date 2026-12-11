# README template

`README.md` must follow this structure. Read this file before editing the README.
`tests/test_readme.py` checks that the README's `##` sections match the ones below, in the same
order, and that the mcp-name marker is present. `###` subsections are free.

Top of the file, in this order:

1. The title line `# wp-rest-mcp`.
2. The line `<!-- mcp-name: io.github.topeomot2/wp-rest-mcp -->`. The MCP Registry needs it to
   verify the package. Never remove it.
3. The three badges: PyPI, Python versions, CI. Don't add more.

Then these sections:

## Overview

What the server is and does in one short paragraph, and the release status.

## Requirements

Everything needed before installing: uv, WordPress version, HTTPS, a WordPress user with an
Application Password, an MCP client.

## Quick start

Numbered steps from nothing to a working setup: install uv, create an Application Password, check
the credentials with `curl` against `/wp-json/wp/v2/users/me`, run `uvx wp-rest-mcp --version`,
configure a client and confirm with `get_current_user`. Then other ways to run and upgrade.

## Client configuration

The environment variable table (every `WP_*` setting in `settings.py`), then one `###` subsection
per client with a copy-paste config.

## Tools

One table row per tool, in the order of `tools/`: name and what it does, including important
parameters, `force` behaviour for deletes and what it returns.

## Security

Short bullets: the server acts with the WordPress user's rights, use Application Passwords,
keep secrets out of version control, HTTPS, upload restrictions.

## Troubleshooting

A table of the real error messages from `errors.py` (and common client problems such as `uvx` not
on `PATH`) with what to check.

## Development

Dev commands and the local Docker WordPress site (as a `###` subsection). Point to `AGENTS.md`
for conventions and releasing.

## License

One line with the license and a link to `LICENSE`.

Style rules (plain text so the test doesn't read them as sections):

- Keep it lean: no long feature lists, no extra badges, no marketing.
- Use absolute GitHub URLs (`https://github.com/topeomot2/wp-rest-mcp/...`) for links, because
  PyPI renders this README too.
- Use placeholder values: `https://example.com`, `your-username`,
  `xxxx xxxx xxxx xxxx xxxx xxxx`. Never real credentials.
- Where a client can read the password from the environment, show that form so the password
  stays out of config files.
- Every command, setting and tool name must match the code.
