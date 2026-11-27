#!/usr/bin/env bash
# Migration + rollback rehearsal on a THROWAWAY Postgres. NEVER point ADMIN_URL at production (it drops and recreates
# the database named REHEARSAL_DB). Steps, each logged with a timestamp:
#   1 apply stub (auth/storage/roles) + every supabase/migrations/*.sql + seed, record a schema fingerprint
#   2 run every supabase/rollback/*.down.sql in REVERSE order (newest first), each in its own transaction
#   3 re-apply every migration that has a rollback file (in order) and compare the fingerprint with step 1
# Usage: ADMIN_URL=postgresql://postgres@127.0.0.1:54329/postgres scripts/rehearsal/migrate_rollback_rehearsal.sh
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(cd "$here/../.." && pwd)"
ADMIN_URL="${ADMIN_URL:?set ADMIN_URL to a throwaway server}"; DB="${REHEARSAL_DB:-rehearsal_migr}"
case "$ADMIN_URL" in *supabase.co*|*pooler*|*render.com*) echo "REFUSED: that looks like a hosted database" >&2; exit 3;; esac
base="${ADMIN_URL%/*}"; DBURL="$base/$DB"; tmp="$(mktemp -d)"
log() { echo "[$(date -u +%H:%M:%S)] $*"; }
q()  { psql "$DBURL" -v ON_ERROR_STOP=1 -X -q -At "$@"; }
fp() { q -c "select 'tables='||count(*) from information_schema.tables where table_schema='public'
  union all select 'columns='||count(*) from information_schema.columns where table_schema='public'
  union all select 'functions='||count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public'
  union all select 'policies='||count(*) from pg_policies where schemaname='public'
  union all select 'rls_tables='||count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' and c.relrowsecurity
  union all select 'indexes='||count(*) from pg_indexes where schemaname='public'
  union all select 'constraints='||count(*) from pg_constraint c join pg_namespace n on n.oid=c.connamespace where n.nspname='public'"; }
fail=0
log "DROP+CREATE $DB on the throwaway server"
psql "$ADMIN_URL" -X -q -c "drop database if exists $DB" -c "create database $DB encoding 'UTF8' template template0" || exit 1
psql "$ADMIN_URL" -X -q -c "alter database $DB set search_path = \"\$user\", public, extensions"
log "STEP 1: stub + migrations + seed"
q -f "$root/supabase/native/stub_supabase.sql" >/dev/null || { log "stub FAILED"; exit 1; }
q -c "create extension if not exists pgcrypto with schema extensions" >/dev/null 2>&1
n=0
for f in "$root"/supabase/migrations/*.sql; do
  if q -f "$f" >/dev/null 2>"$tmp/err"; then n=$((n+1)); else log "MIGRATION FAILED: $(basename "$f")"; cat "$tmp/err"; fail=1; break; fi
done
log "applied $n migrations"
q -f "$root/supabase/seed.sql" >/dev/null && log "seed applied" || { log "seed FAILED"; fail=1; }
fp > "$tmp/before"; log "fingerprint after full apply:"; sed 's/^/    /' "$tmp/before"
log "STEP 2: rollbacks in reverse order (newest first)"
ok=0; bad=0
for f in $(ls "$root"/supabase/rollback/*.down.sql | sort -r); do
  if (echo "begin;"; cat "$f"; echo "commit;") | psql "$DBURL" -v ON_ERROR_STOP=1 -X -q >/dev/null 2>"$tmp/err"; then ok=$((ok+1)); echo "  rolled back  $(basename "$f")"; else bad=$((bad+1)); echo "  FAILED       $(basename "$f")"; sed 's/^/      /' "$tmp/err" | head -4; fi
done
log "rollbacks ok=$ok failed=$bad"; [ "$bad" -eq 0 ] || fail=1
fp > "$tmp/rolled"; log "fingerprint after rollbacks:"; sed 's/^/    /' "$tmp/rolled"
log "STEP 2b: compare with a reference database built only from the migrations that have NO rollback file"
REF="${DB}_ref"; psql "$ADMIN_URL" -X -q -c "drop database if exists $REF" -c "create database $REF encoding 'UTF8' template template0" 2>/dev/null
psql "$ADMIN_URL" -X -q -c "alter database $REF set search_path = \"\$user\", public, extensions"
RURL="$base/$REF"; psql "$RURL" -v ON_ERROR_STOP=1 -X -q -f "$root/supabase/native/stub_supabase.sql" >/dev/null
psql "$RURL" -X -q -c "create extension if not exists pgcrypto with schema extensions" >/dev/null 2>&1
for f in "$root"/supabase/migrations/*.sql; do
  [ -f "$root/supabase/rollback/$(basename "$f" .sql).down.sql" ] && continue
  psql "$RURL" -v ON_ERROR_STOP=1 -X -q -f "$f" >/dev/null 2>&1 || { log "reference build FAILED at $(basename "$f")"; fail=1; }
done
DBURL_SAVE="$DBURL"; DBURL="$RURL"; fp > "$tmp/ref"; DBURL="$DBURL_SAVE"; psql "$ADMIN_URL" -X -q -c "drop database if exists $REF" 2>/dev/null
if diff -q "$tmp/ref" "$tmp/rolled" >/dev/null; then log "RESULT: schema after full rollback equals the reference (rollbacks are complete)"; else log "RESULT: schema after rollback DIFFERS from reference"; diff "$tmp/ref" "$tmp/rolled"; fail=1; fi
log "STEP 3: re-apply the migrations that have a rollback file, in order"
re=0
for d in $(ls "$root"/supabase/rollback/*.down.sql | sort); do
  m="$(basename "$d" .down.sql)"
  if q -f "$root/supabase/migrations/$m.sql" >/dev/null 2>"$tmp/err"; then re=$((re+1)); else log "RE-APPLY FAILED: $m"; head -3 "$tmp/err"; fail=1; fi
done
log "re-applied $re"
fp > "$tmp/after"; log "fingerprint after re-apply:"; sed 's/^/    /' "$tmp/after"
if diff -q "$tmp/before" "$tmp/after" >/dev/null; then log "RESULT: fingerprint after re-apply equals the original"; else log "RESULT: fingerprint DIFFERS after re-apply"; diff "$tmp/before" "$tmp/after"; fail=1; fi
rm -rf "$tmp"
if [ "$fail" -eq 0 ]; then log "REHEARSAL PASSED"; else log "REHEARSAL HAD FAILURES"; fi
exit "$fail"
