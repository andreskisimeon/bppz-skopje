#!/bin/bash
# Nightly backup: database dump + documents, encrypted, kept 30 days.
# Run from cron on the server, e.g.:  15 2 * * *  /opt/bppz/deploy/backup.sh
# Needs: BACKUP_DIR, BACKUP_PASSPHRASE_FILE (a file with the passphrase, chmod 600),
#        and for docker compose installs COMPOSE_DIR (folder with docker-compose.yml).
# BACKUP_DIR must be a mounted disk (the backup mirror), so backups never land on the system disk by accident;
# BACKUP_ANY_DIR=1 allows a plain folder (a server without a separate backup disk).
# A failure leaves a warning at login (screen and SSH) until the next good backup.
set -euo pipefail  # a failing pg_dump / tar / gpg must fail the script
: "${BACKUP_DIR:?set BACKUP_DIR}"
: "${BACKUP_PASSPHRASE_FILE:?set BACKUP_PASSPHRASE_FILE}"
COMPOSE_DIR="${COMPOSE_DIR:-$(dirname "$0")/..}"
STAMP=$(date +%Y%m%d_%H%M)
MARK="!!! РЕЗЕРВНА КОПИЈА BPPZ"  # not "!!! BPPZ": bppz-raid-check clears that one

warn() {  # at login on the PC and over SSH; needs root (cron), silently skipped otherwise
  local msg="$MARK НЕ УСПЕА ($STAMP): $1. Записи: /var/log/bppz-backup.log"
  for f in /etc/motd /etc/issue; do
    { sed -i "/$MARK/d" "$f" && printf '\n%s\n\n' "$msg" >> "$f"; } 2>/dev/null || true
  done
  logger -t bppz-backup "backup failed: $1" 2>/dev/null || true
  echo "backup FAILED: $1" >&2
}
trap 'rm -f "$BACKUP_DIR"/*_"$STAMP".*.part; warn "грешка на ред $LINENO"' ERR

if [ "${BACKUP_ANY_DIR:-0}" != 1 ] && ! mountpoint -q "$BACKUP_DIR"; then
  trap - ERR
  warn "дискот за копии не е приклучен ($BACKUP_DIR)"
  exit 1
fi
cd "$COMPOSE_DIR"

# Written as .part and renamed only when complete: a cut-off file never looks like a good backup.
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-bppz}" -Fc "${POSTGRES_DB:-bppz}" \
  | gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "$BACKUP_PASSPHRASE_FILE" \
  > "$BACKUP_DIR/db_$STAMP.dump.gpg.part"

docker compose exec -T web tar -C /data -cf - dokumenti \
  | gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "$BACKUP_PASSPHRASE_FILE" \
  > "$BACKUP_DIR/dokumenti_$STAMP.tar.gpg.part"

# Never delete old backups after a suspiciously small new one (an empty dump encrypts to a few hundred bytes).
# Only the database: the documents folder is legitimately tiny until the first scan.
if [ "$(stat -c%s "$BACKUP_DIR/db_$STAMP.dump.gpg.part")" -lt 10000 ]; then
  false  # -> ERR trap: warning, .part files removed, old backups kept
fi
mv "$BACKUP_DIR/db_$STAMP.dump.gpg.part" "$BACKUP_DIR/db_$STAMP.dump.gpg"
mv "$BACKUP_DIR/dokumenti_$STAMP.tar.gpg.part" "$BACKUP_DIR/dokumenti_$STAMP.tar.gpg"
find "$BACKUP_DIR" -name '*.gpg' -mtime +30 -delete
for f in /etc/motd /etc/issue; do sed -i "/$MARK/d" "$f" 2>/dev/null || true; done
echo "backup ok: $BACKUP_DIR/*_$STAMP.*"
