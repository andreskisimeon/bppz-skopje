#!/bin/sh
# Container start: apply migrations (and demo data in a demo installation), then serve.
set -e
sh deploy/copy_db.sh
python manage.py migrate --noinput
python manage.py import_codebooks
if [ "$DEMO_MODE" = "1" ]; then
  python manage.py setup_demo
fi
sh deploy/keep_awake.sh &
# A big PDF or an assistant answer holds one worker for up to a minute or more: with 8 the others keep working
# (measured, docs/DEPLOY.md). A worker is replaced after about 2000 pages, which gives its memory back.
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_WORKERS:-8}" --timeout 120 \
  --max-requests 2000 --max-requests-jitter 400 \
  --access-logfile - --forwarded-allow-ips="*"
