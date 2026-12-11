#!/usr/bin/env bash
# Download a pinned mcp-publisher release into the current directory and verify its
# Sigstore bundle with cosign before extracting it. Used by ci.yml and release.yml.
#
# Bump MCP_PUBLISHER_VERSION deliberately to a release tag of
# https://github.com/modelcontextprotocol/registry; never use releases/latest.
set -euo pipefail

MCP_PUBLISHER_VERSION="${MCP_PUBLISHER_VERSION:-v1.8.26}"

os="$(uname -s | tr '[:upper:]' '[:lower:]')"
arch="$(uname -m | sed 's/x86_64/amd64/;s/aarch64/arm64/')"
archive="mcp-publisher_${os}_${arch}.tar.gz"
base_url="https://github.com/modelcontextprotocol/registry/releases/download/${MCP_PUBLISHER_VERSION}"

curl --fail --location --silent --show-error --output "$archive" "$base_url/$archive"
curl --fail --location --silent --show-error --output "$archive.sigstore.json" \
  "$base_url/$archive.sigstore.json"
cosign verify-blob \
  --bundle "$archive.sigstore.json" \
  --certificate-identity "https://github.com/modelcontextprotocol/registry/.github/workflows/release.yml@refs/tags/${MCP_PUBLISHER_VERSION}" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$archive"
tar xzf "$archive" mcp-publisher
rm -f "$archive" "$archive.sigstore.json"
./mcp-publisher --version
