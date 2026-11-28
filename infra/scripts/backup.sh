#!/usr/bin/env bash
# Automated daily backup script for SmartResume on Lenovo Legion 5 (PostgreSQL + RustFS S3 data)
# Cron example (daily at 03:00 AM):
#   0 3 * * * /home/zen/server-infra/app/infra/scripts/backup.sh >> /home/zen/server-infra/backups/backup.log 2>&1

set -euo pipefail

APP_DIR="${APP_DIR:-/home/zen/server-infra/app}"
BACKUP_DIR="${BACKUP_DIR:-/home/zen/server-infra/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TS="$(date -u +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"

PG_USER="smartresume"
PG_DB="smartresume"
if [ -f "$APP_DIR/.env" ]; then
  PG_USER="$(grep -E '^POSTGRES_USER=' "$APP_DIR/.env" | head -n1 | cut -d= -f2- | tr -d '"\r\n' || echo smartresume)"
  PG_DB="$(grep -E '^POSTGRES_DB=' "$APP_DIR/.env" | head -n1 | cut -d= -f2- | tr -d '"\r\n' || echo smartresume)"
fi
PG_USER="${PG_USER:-smartresume}"
PG_DB="${PG_DB:-smartresume}"

echo "[$TS] Starting SmartResume backup..."

# 1. PostgreSQL dump
PG_FILE="$BACKUP_DIR/smartresume_pg_${TS}.sql.gz"
docker exec smartresume_postgres pg_dump -U "$PG_USER" -d "$PG_DB" | gzip > "$PG_FILE"
echo "✓ Saved Postgres backup: $PG_FILE ($(du -h "$PG_FILE" | cut -f1))"

# 2. RustFS S3 data volume snapshot (resumes & proofs)
S3_FILE="$BACKUP_DIR/smartresume_s3_${TS}.tar.gz"
S3_VOL="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' smartresume_rustfs 2>/dev/null || true)"
if [ -n "$S3_VOL" ]; then
  docker run --rm -v "${S3_VOL}:/data:ro" -v "${BACKUP_DIR}:/backup" alpine:3.20 \
    tar czf "/backup/smartresume_s3_${TS}.tar.gz" -C /data .
  echo "✓ Saved RustFS backup: $S3_FILE ($(du -h "$S3_FILE" | cut -f1))"
else
  echo "ℹ Skipping RustFS volume snapshot (container/volume not found)"
fi

# 3. Rotate backups older than RETENTION_DAYS
find "$BACKUP_DIR" -type f \( -name 'smartresume_pg_*.sql.gz' -o -name 'smartresume_s3_*.tar.gz' \) -mtime +"$RETENTION_DAYS" -delete
echo "✓ Backup complete (retention: ${RETENTION_DAYS} days)"
