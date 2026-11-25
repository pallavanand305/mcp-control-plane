#!/bin/sh
set -eu

: "${PGURL:?PGURL must be a libpq postgres:// URL}"
: "${BACKUP_FILE:?BACKUP_FILE must point to a pg_dump custom-format file}"

pg_restore "$BACKUP_FILE" --clean --if-exists --no-owner --dbname "$PGURL"
