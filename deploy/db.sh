#!/usr/bin/env bash
# deploy/db.sh — idempotent: creates the product's own Postgres cluster (if missing), a non-superuser app role and its
# database. Never drops anything. Tables are created by the owner's backend on start (additive create_all).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
set -a; . "$HERE/deploy/aether.env"; set +a
PG_SOCK=${PG_SOCK:-/mnt/nvme4t7/aether/runtime/_nw6/sock/$PG_PORT}; mkdir -p "$PG_SOCK"
PGBIN=${PGBIN:-/usr/lib/postgresql/14/bin}
umask 077; mkdir -p "$RUNTIME/pg" "$RUNTIME/logs"
[ -f "$RUNTIME/secrets.env" ] || echo "DB_PASSWORD=$(python3 -c 'import secrets;print(secrets.token_hex(16))')" > "$RUNTIME/secrets.env"
. "$RUNTIME/secrets.env"
if [ ! -f "$PG_DATA/PG_VERSION" ]; then
  "$PGBIN/initdb" -D "$PG_DATA" -U aether --auth-local=trust --auth-host=scram-sha-256 -E UTF8 >"$RUNTIME/logs/initdb.log"
fi
"$PGBIN/pg_ctl" -D "$PG_DATA" status >/dev/null 2>&1 || \
  "$PGBIN/pg_ctl" -D "$PG_DATA" -o "-p $PG_PORT -k $PG_SOCK -c listen_addresses=127.0.0.1" -l "$RUNTIME/logs/pg.log" -w start >/dev/null
Q() { psql -h "$PG_SOCK" -p "$PG_PORT" -U aether -d postgres -Atc "$1"; }
[ "$(Q "select 1 from pg_roles where rolname='$DB_ROLE'")" = 1 ] || Q "create role $DB_ROLE login password '$DB_PASSWORD'"
[ "$(Q "select 1 from pg_database where datname='$DB_NAME'")" = 1 ] || Q "create database $DB_NAME owner $DB_ROLE"
echo "db ready: $DB_NAME on 127.0.0.1:$PG_PORT (role $DB_ROLE)"
