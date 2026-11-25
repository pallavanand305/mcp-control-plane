#!/bin/sh
set -eu

: "${PGURL:?PGURL must be a libpq postgres:// URL}"
: "${BACKUP_DIR:-./backups}"

mkdir -p "$BACKUP_DIR"
file="$BACKUP_DIR/mcp-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_dump "$PGURL" --format=custom --no-owner --file "$file"
printf '%s\n' "$file"
