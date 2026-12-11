# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `server.json` for listing the server on the MCP Registry as `io.github.topeomot2/wp-rest-mcp`,
  with its required and optional `WP_*` settings.
- The release workflow publishes each final version to the MCP Registry after PyPI, using
  GitHub OIDC. CI validates `server.json` against the registry schema.

## [0.1.0] - 2026-12-11

First release on PyPI. Covers the core WordPress content endpoints: posts, pages, media,
categories, tags, search and the current user.

### Added

- Posts: `list_posts`, `get_post`, `save_post`, `delete_post` (trash by default, `force=true`
  to delete permanently).
- Pages: `list_pages`, `get_page`, `save_page`, `delete_page`, with parent, menu order and
  template support.
- Media: `list_media`, `get_media`, `upload_media` (local files, with an allow-list of media
  types, hidden-file checks, optional `WP_UPLOAD_DIRS` and a `WP_MAX_UPLOAD_MB` cap),
  `update_media`, `delete_media` (always needs `force=true`).
- Categories: `list_categories`, `get_category`, `save_category`, `delete_category`.
- Tags: `list_tags`, `get_tag`, `save_tag`, `delete_tag`.
- `search_site` for posts, pages and terms in one call.
- `get_current_user` for the signed-in user's roles and capabilities.
- Configuration through `WP_URL`, `WP_USERNAME`, `WP_APP_PASSWORD` and optional `WP_TIMEOUT`,
  `WP_UPLOAD_TIMEOUT`, `WP_MAX_UPLOAD_MB` and `WP_UPLOAD_DIRS`.
- `wp-rest-mcp --version` prints the installed version.
- Packaging for PyPI: project URLs, classifiers, the license file in the sdist and wheel, and a
  release workflow that publishes to TestPyPI and PyPI with trusted publishing.

### Changed

- The runtime dependency is now `mcp` instead of `mcp[cli]`, so installs no longer pull in the
  MCP command-line extras.
- CI runs on Python 3.11, 3.12 and 3.13.

[Unreleased]: https://github.com/topeomot2/wp-rest-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/topeomot2/wp-rest-mcp/releases/tag/v0.1.0
