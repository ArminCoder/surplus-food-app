#!/usr/bin/env bash
#
# Daily PostgreSQL backup for the surplus food app.
#
# Dumps the "app" database from the running db container, gzips it with a dated
# filename, and deletes dumps older than 14 days. Safe to run from cron.
#
# Install (on the server, from the repo directory):
#   chmod +x deploy/backup.sh
#   crontab -e
#   # then add (runs 03:15 every night; adjust the repo path):
#   15 3 * * * cd /srv/surplus-food-app && ./deploy/backup.sh >> /var/log/surplus-backup.log 2>&1
#
# Restore the latest dump into a throwaway test database (verifies a backup):
#   docker compose -f docker-compose.prod.yml exec -T db \
#     psql -U app -d postgres -c 'CREATE DATABASE app_restore_test OWNER app;'
#   gunzip -c "$(ls -1t backups/app-*.sql.gz | head -1)" | \
#     docker compose -f docker-compose.prod.yml exec -T db psql -U app -d app_restore_test
#   docker compose -f docker-compose.prod.yml exec -T db \
#     psql -U app -d postgres -c 'DROP DATABASE app_restore_test;'

set -euo pipefail

# Run from the repo root (directory that holds docker-compose.prod.yml), so the
# script works the same from cron or by hand.
cd "$(dirname "$0")/.."

COMPOSE_FILE="docker-compose.prod.yml"
DB_USER="app"
DB_NAME="app"
BACKUP_DIR="${BACKUP_DIR:-backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

mkdir -p "$BACKUP_DIR"

STAMP="$(date +%F)"                       # YYYY-MM-DD
OUT="$BACKUP_DIR/app-$STAMP.sql.gz"
TMP="$OUT.tmp"

echo "$(date -Is) starting backup -> $OUT"

# Dump to a temp file first so a failed/partial dump never replaces a good one.
# -T: no TTY (required when run from cron).
docker compose -f "$COMPOSE_FILE" exec -T db \
    pg_dump -U "$DB_USER" -d "$DB_NAME" --clean --if-exists \
    | gzip -c > "$TMP"

mv "$TMP" "$OUT"
echo "$(date -Is) backup written: $(du -h "$OUT" | cut -f1)"

# Prune dumps older than the retention window.
find "$BACKUP_DIR" -name 'app-*.sql.gz' -type f -mtime "+$RETENTION_DAYS" -print -delete

echo "$(date -Is) backup done"
