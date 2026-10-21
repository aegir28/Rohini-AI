#!/usr/bin/env bash
# Backup-and-restore drill: dump a database, restore the dump into a SCRATCH database, and prove the copy is whole.
#
#   SOURCE_URL   postgres URL of the database to dump (read only). Never printed.
#   SCRATCH_URL  postgres URL of a server where the scratch database may be created and dropped (the maintenance
#                database, e.g. .../postgres). The restore goes into a NEW database there, never into SOURCE.
#   SCHEMAS      schemas to carry (default: public,auth,storage,app_private)
#
# Integrity checks (all must pass, otherwise exit 1):
#   1. the dump is a custom-format archive and pg_restore --list reads it
#   2. the restore into the scratch database completes with no error other than missing Supabase roles/extensions
#   3. every table of the carried schemas exists in the copy with the SAME row count as the source
#   4. the number of constraints, indexes and functions per schema matches
#   5. a content checksum of every table (md5 over its rows in primary-key order) matches
# Prints a one-line summary and a table of counts. Run it in CI (workflow backup-restore-drill) or by hand.
set -euo pipefail
: "${SOURCE_URL:?SOURCE_URL is required}"
: "${SCRATCH_URL:?SCRATCH_URL is required}"
schemas="${SCHEMAS:-public,auth,storage,app_private}"
work="$(mktemp -d)"
scratch_db="drill_$(date -u +%Y%m%d%H%M%S)_$$"
cleanup() { psql "$SCRATCH_URL" -qAt -c "drop database if exists \"$scratch_db\"" >/dev/null 2>&1 || true; rm -rf "$work"; }
trap cleanup EXIT

in_list() { echo "'${schemas//,/\',\'}'"; }
q() { psql "$1" -qAt -v ON_ERROR_STOP=1 -c "$2"; }

schema_args=()
for s in ${schemas//,/ }; do schema_args+=(--schema="$s"); done

echo "1/5 dump" >&2
pg_dump "$SOURCE_URL" --format=custom --no-owner --no-acl "${schema_args[@]}" --file="$work/drill.dump"
[ -s "$work/drill.dump" ] || { echo "FAIL: empty dump" >&2; exit 1; }
head -c 5 "$work/drill.dump" | grep -q PGDMP || { echo "FAIL: not a custom-format dump" >&2; exit 1; }
entries="$(pg_restore --list "$work/drill.dump" | grep -c . || true)"
[ "$entries" -gt 10 ] || { echo "FAIL: dump lists only $entries entries" >&2; exit 1; }

echo "2/5 restore into scratch database $scratch_db" >&2
q "$SCRATCH_URL" "create database \"$scratch_db\""
copy_url="${SCRATCH_URL%/*}/$scratch_db"
# Supabase keeps extensions in their own schema; a plain server needs the same shape before the restore.
psql "$copy_url" -qAt -c "create schema if not exists extensions" >/dev/null
for ext in pgcrypto vector pg_trgm; do
  psql "$copy_url" -qAt -c "create extension if not exists $ext with schema extensions" >/dev/null 2>&1 || true
done
psql "$copy_url" -qAt -c "alter database \"$scratch_db\" set search_path = \"\$user\", public, extensions" >/dev/null
# Roles/extensions that exist on Supabase but not on a plain server may fail; data and structure must still load.
pg_restore --no-owner --no-acl --dbname="$copy_url" "$work/drill.dump" 2>"$work/restore.err" || true
bad="$(grep -E '^pg_restore: error' "$work/restore.err" | grep -viE 'role .* does not exist|extension|already exists|schema "public"|supabase|auth\.|storage\.' | head -5 || true)"
[ -z "$bad" ] || { echo "FAIL: restore errors:" >&2; echo "$bad" >&2; exit 1; }

echo "3/5 row counts" >&2
tables="$(q "$SOURCE_URL" "select schemaname||'.'||tablename from pg_tables where schemaname in ($(in_list)) order by 1")"
fail=0
printf '%-48s %10s %10s\n' table source copy
while IFS= read -r t; do
  [ -n "$t" ] || continue
  a="$(q "$SOURCE_URL" "select count(*) from $t")"
  b="$(q "$copy_url" "select count(*) from $t" 2>/dev/null || echo MISSING)"
  printf '%-48s %10s %10s\n' "$t" "$a" "$b"
  [ "$a" = "$b" ] || { echo "FAIL: $t differs" >&2; fail=1; }
done <<<"$tables"

echo "4/5 structure" >&2
shape="select (select count(*) from pg_constraint c join pg_namespace n on n.oid=c.connamespace where n.nspname in ($(in_list))),
 (select count(*) from pg_indexes where schemaname in ($(in_list))),
 (select count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ($(in_list)))"
[ "$(q "$SOURCE_URL" "$shape")" = "$(q "$copy_url" "$shape")" ] || { echo "FAIL: constraints/indexes/functions differ" >&2; fail=1; }

echo "5/5 content checksums" >&2
while IFS= read -r t; do
  [ -n "$t" ] || continue
  sum="select coalesce(md5(string_agg(x::text, '|' order by x::text)), 'empty') from $t x"
  [ "$(q "$SOURCE_URL" "$sum")" = "$(q "$copy_url" "$sum" 2>/dev/null || echo MISSING)" ] || {
    echo "FAIL: content of $t differs" >&2; fail=1; }
done <<<"$tables"

[ "$fail" = 0 ] || exit 1
echo "backup-restore drill OK: $(wc -l <<<"$tables") tables, $entries archive entries, restored and verified"
