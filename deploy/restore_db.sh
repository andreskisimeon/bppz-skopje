#!/bin/bash
# Put a database dump (pg_dump -Fc, on standard input) in place of the running database. Used by restore.sh and by
# update.sh when an update fails. Stop the website first (docker compose stop web).
# The dump goes into a new database beside the current one, and the two change places only when it is complete: on any
# error the current data stays as it is. A dump of an older version works too (its missing tables are added at the
# next start). The replaced database is kept as <name>_old until the next restore.
set -euo pipefail
cd "${COMPOSE_DIR:-$(dirname "$0")/..}"
U="${POSTGRES_USER:-bppz}"; D="${POSTGRES_DB:-bppz}"
db() { docker compose exec -T db "$@"; }
db dropdb -U "$U" --if-exists "${D}_restore" </dev/null
db createdb -U "$U" "${D}_restore" </dev/null
db pg_restore -U "$U" -d "${D}_restore" --single-transaction --exit-on-error
db dropdb -U "$U" --if-exists "${D}_old" </dev/null
db psql -q -U "$U" -d postgres -v ON_ERROR_STOP=1 --single-transaction \
  -c "ALTER DATABASE \"$D\" RENAME TO \"${D}_old\"" -c "ALTER DATABASE \"${D}_restore\" RENAME TO \"$D\"" </dev/null
