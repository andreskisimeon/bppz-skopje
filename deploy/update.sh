#!/bin/bash
# Update the brigade PC from an archive made on any computer (docs/DEPLOY.md, "Updates" on the brigade PC):
#   ~/bppz-update.tar.gz  the code (git archive, without reference/ and tests/)
#   ~/bppz-tests.tar.gz   tests/ and reference/, used only by the test run, never copied into /opt/bppz
# The tests run in a separate test database first; the system restarts only when all of them pass.
# Code only: .env, the database and the scanned documents are not touched.
set -euo pipefail
rm -rf ~/bppz-tests && mkdir ~/bppz-tests && tar -xzf ~/bppz-tests.tar.gz -C ~/bppz-tests
cd /opt/bppz
sudo tar -xzf ~/bppz-update.tar.gz -C /opt/bppz
sudo docker compose build web
echo "=== tests (separate test database, real data not touched) ==="
# REQUIRE_TWO_STEP=1: the tests expect the default login, whatever this PC's .env says.
sudo docker run --rm --network bppz_default --env-file .env -e POSTGRES_HOST=db -e DJANGO_DEBUG=1 -e REQUIRE_TWO_STEP=1 \
  -e DOCUMENTS_ROOT=/tmp/dok -v ~/bppz-tests/tests:/app/tests:ro -v ~/bppz-tests/reference:/app/reference:ro bppz-web \
  sh -c "python manage.py makemigrations --check --dry-run && python manage.py test --noinput"
echo "=== all tests passed: restart ==="
sudo docker compose up -d
sleep 20
sudo docker compose ps
sudo docker compose logs --tail 5 web
