#!/bin/bash
# Restore a backup made by backup.sh INTO THE RUNNING INSTALLATION (overwrites data).
# Usage: deploy/restore.sh db_YYYYMMDD_HHMM.dump.gpg dokumenti_YYYYMMDD_HHMM.tar.gpg
# Test it monthly on a separate test server, never first on production.
set -euo pipefail  # a failing pg_dump / tar / pg_restore must fail the script, not only gpg
: "${BACKUP_PASSPHRASE_FILE:?set BACKUP_PASSPHRASE_FILE}"
DB_FILE="$1"; DOCS_FILE="$2"
COMPOSE_DIR="${COMPOSE_DIR:-$(dirname "$0")/..}"
cd "$COMPOSE_DIR"
gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DB_FILE" \
  | docker compose exec -T db pg_restore -U "${POSTGRES_USER:-bppz}" -d "${POSTGRES_DB:-bppz}" --clean --if-exists
gpg --batch --decrypt --passphrase-file "$BACKUP_PASSPHRASE_FILE" "$DOCS_FILE" \
  | docker compose exec -T web tar -C /data -xf -
echo "restore ok"
