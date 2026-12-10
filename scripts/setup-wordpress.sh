#!/usr/bin/env bash
# Install and seed the local Docker WordPress, then create an Application Password
# and write the connection details to .env. Safe to re-run.
set -euo pipefail

cd "$(dirname "$0")/.."

SITE_URL="${SITE_URL:-http://localhost:8080}"
ADMIN_USER="${ADMIN_USER:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@example.com}"
APP_PASSWORD_NAME="wp-rest-mcp"

wp() { docker compose --progress quiet run --rm --no-deps -T wpcli wp "$@"; }

echo "Waiting for WordPress files..."
for _ in $(seq 1 60); do
  if docker compose exec -T wordpress test -f /var/www/html/wp-config.php 2>/dev/null; then
    break
  fi
  sleep 2
done
docker compose exec -T wordpress test -f /var/www/html/wp-config.php \
  || { echo "WordPress is not up. Run 'docker compose up -d' first." >&2; exit 1; }

if ! wp core is-installed >/dev/null 2>&1; then
  echo "Installing WordPress..."
  wp core install --url="$SITE_URL" --title="wp-rest-mcp dev" \
    --admin_user="$ADMIN_USER" --admin_password="$ADMIN_PASSWORD" \
    --admin_email="$ADMIN_EMAIL" --skip-email
fi

wp rewrite structure '/%postname%/' >/dev/null

if [ "$(wp option get wp_rest_mcp_seeded 2>/dev/null || true)" != "1" ]; then
  echo "Seeding sample content..."
  wp term create category News >/dev/null
  wp term create category Tutorials >/dev/null
  wp term create post_tag python >/dev/null
  wp term create post_tag wordpress >/dev/null
  wp term create post_tag mcp >/dev/null

  wp post create --post_type=post --post_status=publish --post_title="Hello from wp-rest-mcp" \
    --post_content="A published sample post." --post_category=News --tags_input="mcp,wordpress" >/dev/null
  wp post create --post_type=post --post_status=publish --post_title="Getting started with the REST API" \
    --post_content="Another published post." --post_category=Tutorials --tags_input="python,wordpress" >/dev/null
  wp post create --post_type=post --post_status=draft --post_title="A draft post" \
    --post_content="This one is still a draft." --post_category=News >/dev/null
  wp post create --post_type=page --post_status=publish --post_title="About" \
    --post_content="A sample page." >/dev/null
  wp post create --post_type=page --post_status=publish --post_title="Contact" \
    --post_content="Another sample page." >/dev/null

  wp option add wp_rest_mcp_seeded 1 >/dev/null
fi

# Content added after the first seed. Each step checks for its own content, so it also
# reaches sites seeded by an older version of this script.
if [ -z "$(wp post list --post_type=page --name=team --post_status=any --field=ID)" ]; then
  about_id=$(wp post list --post_type=page --name=about --post_status=any --field=ID \
    --posts_per_page=1 | tr -d '[:space:]')
  if [ -n "$about_id" ]; then
    echo "Seeding child page..."
    wp post create --post_type=page --post_status=publish --post_title="Team" \
      --post_content="A child page of About." --post_parent="$about_id" --menu_order=1 >/dev/null
  fi
fi

# Replace any earlier password with the same name, so re-runs give one fresh password.
for uuid in $(wp user application-password list "$ADMIN_USER" --name="$APP_PASSWORD_NAME" --field=uuid); do
  wp user application-password delete "$ADMIN_USER" "$uuid" >/dev/null
done
APP_PASSWORD="$(wp user application-password create "$ADMIN_USER" "$APP_PASSWORD_NAME" --porcelain | tr -d '\r')"

[ -f .env ] || cp .env.example .env
set_env() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  grep -v "^${key}=" .env > "$tmp" || true
  printf '%s="%s"\n' "$key" "$value" >> "$tmp"
  mv "$tmp" .env
}
set_env WP_URL "$SITE_URL"
set_env WP_USERNAME "$ADMIN_USER"
set_env WP_APP_PASSWORD "$APP_PASSWORD"

cat <<MSG

Local WordPress is ready.
  Site:      $SITE_URL
  wp-admin:  $SITE_URL/wp-admin  (user: $ADMIN_USER, password: $ADMIN_PASSWORD)
  REST API:  $SITE_URL/wp-json/
  .env updated with WP_URL, WP_USERNAME and a new WP_APP_PASSWORD.
MSG
