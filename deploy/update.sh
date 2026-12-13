#!/bin/bash
# Update the brigade PC from an archive made on any computer (docs/DEPLOY.md, "Updates" on the brigade PC):
#   ~/bppz-update.tar.gz  the code (git archive, without reference/ and tests/)
#   ~/bppz-tests.tar.gz   tests/ and reference/, used only by the test run, never copied into /opt/bppz
# 1. keeps the current code (/opt/bppz.prev) and image (bppz-web:prev) to go back to
# 2. tests the new image in a separate test database   3. backs up the real data
# 4. restarts and waits until the website is up        Any failure: the previous version is put back and started.
# .env, the database and the scanned documents are not touched (only migrations of the new version, after the backup).
set -euo pipefail
rm -rf ~/bppz-tests && mkdir ~/bppz-tests && tar -xzf ~/bppz-tests.tar.gz -C ~/bppz-tests
cd /opt/bppz
sudo rm -rf /opt/bppz.prev && sudo cp -a /opt/bppz /opt/bppz.prev
sudo docker tag bppz-web bppz-web:prev
rollback() {
  echo "!!! UPDATE FAILED: putting the previous version back"
  sudo cp -a /opt/bppz.prev/. /opt/bppz/
  sudo docker tag bppz-web:prev bppz-web
  sudo docker compose up -d
}
trap rollback ERR
sudo tar -xzf ~/bppz-update.tar.gz -C /opt/bppz
sudo docker compose build web
echo "=== tests (separate test database, real data not touched) ==="
# REQUIRE_TWO_STEP=1: the tests expect the default login, whatever this PC's .env says.
# TELEGRAM_BOT_TOKEN empty: the tests never reach the real Telegram bot (they use a fake one where needed).
sudo docker run --rm --network bppz_default --env-file .env -e POSTGRES_HOST=db -e DJANGO_DEBUG=1 -e REQUIRE_TWO_STEP=1 -e TELEGRAM_BOT_TOKEN= \
  -e DOCUMENTS_ROOT=/tmp/dok -v ~/bppz-tests/tests:/app/tests:ro -v ~/bppz-tests/reference:/app/reference:ro bppz-web \
  sh -c "python manage.py makemigrations --check --dry-run && python manage.py test --noinput"
echo "=== all tests passed ==="
if sudo test -s /root/.bppz-backup-pass; then
  echo "=== backup before the update ==="
  sudo BACKUP_DIR=/srv/backup BACKUP_PASSPHRASE_FILE=/root/.bppz-backup-pass COMPOSE_DIR=/opt/bppz deploy/backup.sh
fi
echo "=== restart ==="
since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
sudo docker compose up -d
for _ in $(seq 1 30); do  # migrations run first (deploy/start.sh), then the web server says "Listening at"
  sudo docker compose logs --since "$since" web 2>/dev/null | grep -q "Listening at" && break
  sleep 3
done
sudo docker compose logs --since "$since" web | grep -q "Listening at" || { sudo docker compose logs --tail 30 web; false; }
trap - ERR
# The server commands (bppz-telegram, bppz-cockpit, ...) of this version, in /usr/local/sbin as the USB install does.
sudo install -m 755 deploy/usb/bin/bppz-* /usr/local/sbin/
sudo docker compose ps
echo "=== update ok ==="
