#!/bin/bash
# Restore a backup made by backup.sh INTO THE RUNNING INSTALLATION (overwrites data).
# Usage: deploy/restore.sh db_YYYYMMDD_HHMM.dump.gpg dokumenti_YYYYMMDD_HHMM.tar.gpg
# Test it monthly on a separate test server, never first on production.
# Order: documents first (needs the web container), then the website is stopped so nobody writes during the
# database restore, which runs as ONE transaction: on any error nothing changes. The website is started again
# in every case.
set -euo pipefail
: "${BACKUP_PASSPHRASE_FILE:?set BACKUP_PASSPHRASE_FILE}"
DB_FILE="$1"; DOCS_FILE="$2"
COMPOSE_DIR="${COMPOSE_DIR:-$(dirname "$0")/..}"
cd "$COMPOSE_DIR"
# Both files must decrypt before anything is touched.
gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DB_FILE" > /dev/null
gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DOCS_FILE" > /dev/null

gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DOCS_FILE" \
  | docker compose exec -T web tar -C /data -xf -
docker compose stop web
trap 'docker compose start web' EXIT
gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DB_FILE" \
  | docker compose exec -T db pg_restore -U "${POSTGRES_USER:-bppz}" -d "${POSTGRES_DB:-bppz}" \
      --clean --if-exists --single-transaction --exit-on-error
echo "restore ok"
