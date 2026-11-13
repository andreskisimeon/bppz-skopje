#!/bin/sh
# Nightly backup: database dump + documents, encrypted, kept 30 days.
# Run from cron on the server, e.g.:  15 2 * * *  /opt/bppz/deploy/backup.sh
# Needs: BACKUP_DIR, BACKUP_PASSPHRASE_FILE (a file with the passphrase, chmod 600),
#        and for docker compose installs COMPOSE_DIR (folder with docker-compose.yml).
set -eu
: "${BACKUP_DIR:?set BACKUP_DIR}"
: "${BACKUP_PASSPHRASE_FILE:?set BACKUP_PASSPHRASE_FILE}"
COMPOSE_DIR="${COMPOSE_DIR:-$(dirname "$0")/..}"
STAMP=$(date +%Y%m%d_%H%M)
mkdir -p "$BACKUP_DIR"
cd "$COMPOSE_DIR"

docker compose exec -T db pg_dump -U "${POSTGRES_USER:-bppz}" -Fc "${POSTGRES_DB:-bppz}" \
  | gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "$BACKUP_PASSPHRASE_FILE" \
  > "$BACKUP_DIR/db_$STAMP.dump.gpg"

docker compose exec -T web tar -C /data -cf - dokumenti \
  | gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "$BACKUP_PASSPHRASE_FILE" \
  > "$BACKUP_DIR/dokumenti_$STAMP.tar.gpg"

find "$BACKUP_DIR" -name '*.gpg' -mtime +30 -delete
echo "backup ok: $BACKUP_DIR/*_$STAMP.*"
# Copy $BACKUP_DIR to a second location (another server / NAS / S3) after this, e.g. with rclone.
