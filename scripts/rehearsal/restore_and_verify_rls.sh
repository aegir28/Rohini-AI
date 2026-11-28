#!/usr/bin/env bash
# Restore rehearsal: dump SOURCE_URL (read only; a COPY or the throwaway rehearsal database, never a live one you
# are not allowed to read), restore into a NEW scratch database, then verify
#   1 row count per table equals the source
#   2 RLS: the set of tables with row level security ON, and the list of policies, equal the source
#   3 behaviour: as role "authenticated" with no user claims and as "anon", a read of owner-scoped tables returns 0 rows
# Usage: SOURCE_URL=postgresql://.../db ADMIN_URL=postgresql://.../postgres scripts/rehearsal/restore_and_verify_rls.sh
# Prints no connection strings and no row data (counts only).
set -uo pipefail
: "${SOURCE_URL:?}"; : "${ADMIN_URL:?}"
case "$ADMIN_URL" in *supabase.co*|*pooler*|*render.com*) echo "REFUSED: ADMIN_URL must be a scratch server" >&2; exit 3;; esac
schemas="${SCHEMAS:-public,auth,storage,app_private}"
tmp="$(mktemp -d)"; scratch="restore_$(date -u +%Y%m%d%H%M%S)_$$"; base="${ADMIN_URL%/*}"; COPY="$base/$scratch"
trap 'psql "$ADMIN_URL" -qAt -c "drop database if exists \"$scratch\"" >/dev/null 2>&1; rm -rf "$tmp"' EXIT
log() { echo "[$(date -u +%H:%M:%S)] $*"; }
q() { psql "$1" -qAt -X -v ON_ERROR_STOP=1 -c "$2"; }
fail=0; sargs=(); for s in ${schemas//,/ }; do sargs+=(--schema="$s"); done
log "dump (custom format, no owner, grants kept)"; pg_dump "$SOURCE_URL" --format=custom --no-owner "${sargs[@]}" --file="$tmp/d.dump" || exit 1
log "dump size bytes: $(stat -c %s "$tmp/d.dump"), sha256: $(sha256sum "$tmp/d.dump" | cut -c1-16)..."
log "restore into new database $scratch"
q "$ADMIN_URL" "create database \"$scratch\"" >/dev/null
psql "$COPY" -qAt -X -c "create schema if not exists extensions" >/dev/null
for e in pgcrypto vector pg_trgm; do psql "$COPY" -qAt -X -c "create extension if not exists $e with schema extensions" >/dev/null 2>&1; done
psql "$COPY" -qAt -X -c "alter database \"$scratch\" set search_path = \"\$user\", public, extensions" >/dev/null
# the roles anon/authenticated/service_role must exist on the target (they do on Supabase; the stub creates them locally)
pg_restore --no-owner --dbname="$COPY" "$tmp/d.dump" 2>"$tmp/err"; log "pg_restore exit=$? ; error lines: $(grep -c "^pg_restore: error" "$tmp/err")"; grep -A2 "^pg_restore: error" "$tmp/err" | head -4 | sed "s/^/    /"
inl="'${schemas//,/\',\'}'"
log "1. row counts per table"
mismatch=0; n=0
for t in $(q "$SOURCE_URL" "select schemaname||'.'||tablename from pg_tables where schemaname in ($inl) order by 1"); do
  a="$(q "$SOURCE_URL" "select count(*) from $t")"; b="$(q "$COPY" "select count(*) from $t" 2>/dev/null || echo MISSING)"; n=$((n+1))
  [ "$a" = "$b" ] || { echo "  MISMATCH $t source=$a copy=$b"; mismatch=$((mismatch+1)); }
done
log "tables compared: $n, mismatches: $mismatch"; [ "$mismatch" -eq 0 ] || fail=1
log "2. RLS flags and policies"
rls="select n.nspname||'.'||c.relname||':'||c.relrowsecurity::text||':'||c.relforcerowsecurity::text from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and n.nspname in ($inl) order by 1"
pol="select schemaname||'.'||tablename||'.'||policyname||'.'||cmd from pg_policies where schemaname in ($inl) order by 1"
[ "$(q "$SOURCE_URL" "$rls")" = "$(q "$COPY" "$rls")" ] && log "RLS flags identical ($(q "$COPY" "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and c.relrowsecurity and n.nspname in ($inl)") tables with RLS on)" || { log "RLS flags DIFFER"; fail=1; }
[ "$(q "$SOURCE_URL" "$pol")" = "$(q "$COPY" "$pol")" ] && log "policies identical ($(q "$COPY" "select count(*) from pg_policies where schemaname in ($inl)") policies)" || { log "policies DIFFER"; fail=1; }
log "3. behaviour as anon and authenticated without a user (must read 0 rows)"
for role in anon authenticated; do
  for t in public.cases public.documents public.patients public.profiles; do
    c="$(psql "$COPY" -qAt -X -c "set role $role; select count(*) from $t" 2>&1 | tail -1)"
    case "$c" in 0) echo "  $role  $t -> 0 rows (ok)";; *permission*denied*) echo "  $role  $t -> permission denied (ok)";; *) echo "  $role  $t -> UNEXPECTED: $c"; fail=1;; esac
  done
done
log "3b. owner isolation: the owner of a case sees it, a different user sees none (RLS, grants kept)"
owner="$(q "$COPY" "select owner_user_id from public.cases limit 1")"
if [ -n "$owner" ]; then
  mine="$(psql "$COPY" -qAt -X -c "set role authenticated; select set_config('request.jwt.claim.sub','$owner',false); select count(*) from public.cases" 2>&1 | tail -1)"
  other="$(psql "$COPY" -qAt -X -c "set role authenticated; select set_config('request.jwt.claim.sub','99999999-9999-4999-8999-999999999999',false); select count(*) from public.cases" 2>&1 | tail -1)"
  echo "  owner sees $mine case(s); a stranger sees $other"
  { [ "$mine" -ge 1 ] 2>/dev/null && [ "$other" = 0 ]; } || { echo "  UNEXPECTED isolation result"; fail=1; }
else echo "  (no case rows in the source; skipped)"; fi
if [ "$fail" -eq 0 ]; then log "RESTORE REHEARSAL PASSED"; else log "RESTORE REHEARSAL HAD FAILURES"; fi
exit "$fail"
