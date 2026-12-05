#!/usr/bin/env bash
set -euo pipefail

cd /opt/structurebreak

BACKUP_DIR="${BACKUP_DIR:-/opt/structurebreak-backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
mkdir -p "$BACKUP_DIR"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$BACKUP_DIR/db-$STAMP.sql.gz"

docker compose exec -T db pg_dump -U structurebreak -d structurebreak | gzip > "$TARGET"
chmod 600 "$TARGET"
find "$BACKUP_DIR" -name 'db-*.sql.gz' -mtime +"$RETENTION_DAYS" -delete

echo "backup: $TARGET"
