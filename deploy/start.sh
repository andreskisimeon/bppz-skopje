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
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_WORKERS:-3}" --timeout 120 \
  --access-logfile - --forwarded-allow-ips="*"
