#!/bin/sh
# One-time copy of the demo data into a new database (e.g. Neon) when EXTERNAL_DATABASE_URL is set.
# Runs only when the new database is still empty and the old one (DATABASE_URL) has data; otherwise it
# does nothing. The copy is one transaction: if anything fails, the new database stays empty and the
# site starts with fresh demo data instead.
OLD="$DATABASE_URL"
NEW="$EXTERNAL_DATABASE_URL"
[ -n "$OLD" ] && [ -n "$NEW" ] && [ "$OLD" != "$NEW" ] || exit 0

has_tables() { psql "$1" -tAc "select to_regclass('public.django_migrations') is not null" 2>/dev/null; }

if [ "$(has_tables "$NEW")" != "f" ]; then
  echo "copy_db: new database already has tables (or cannot be reached), nothing to copy."
  exit 0
fi
if [ "$(has_tables "$OLD")" != "t" ]; then
  echo "copy_db: old database is empty or gone, starting with fresh data."
  exit 0
fi

echo "copy_db: copying the old database into the new one..."
# transaction_timeout is written by pg_dump 17 and unknown to PostgreSQL 16 servers.
if pg_dump --no-owner --no-acl "$OLD" | sed '/^SET transaction_timeout/d' \
   | psql -q -v ON_ERROR_STOP=1 --single-transaction "$NEW" >/dev/null; then
  echo "copy_db: done."
else
  echo "copy_db: copy FAILED, the new database was left empty; the site starts with fresh demo data."
fi
exit 0
