#!/usr/bin/env bash
# Prints the Supabase SHARED SESSION POOLER connection URL (port 5432) of the fixed AdvisorAI project, for
# `supabase ... --db-url`. GitHub-hosted runners have no IPv6, and the direct host (db.<ref>.supabase.co) is
# IPv6-only, so the cloud workflow connects through the pooler instead and NEVER falls back to the direct host.
#
# The pooler host is not guessed: it is read from the project's own Connect configuration (the Management API's
# pooler config, the same data as the dashboard's Connect panel). Needs SUPABASE_ACCESS_TOKEN, SUPABASE_PROJECT_REF
# and SUPABASE_DB_PASSWORD in the environment. stdout is ONLY the URL (it contains the URL-encoded password: capture
# it in a variable and mask it, never print it); every diagnostic goes to stderr and carries no credential.
# SUPABASE_API_URL exists only so tests can point this at a local stand-in server.
set -euo pipefail

: "${SUPABASE_PROJECT_REF:?SUPABASE_PROJECT_REF is required}"
: "${SUPABASE_DB_PASSWORD:?SUPABASE_DB_PASSWORD is required}"
api="${SUPABASE_API_URL:-https://api.supabase.com}"
# The exact host may instead be given as SUPABASE_POOLER_HOST (a repository VARIABLE, not a secret: copy it from the
# project's Connect panel -> Session pooler). It is validated the same way. Otherwise it is read from the project's own
# pooler configuration through the Management API, which needs the token permission database_pooling_config_read.
out="$(mktemp)"
trap 'rm -f "$out"' EXIT

if [ -n "${SUPABASE_POOLER_HOST:-}" ]; then
  host="$SUPABASE_POOLER_HOST"
  user="postgres.${SUPABASE_PROJECT_REF}"
else
  : "${SUPABASE_ACCESS_TOKEN:?SUPABASE_ACCESS_TOKEN is required when SUPABASE_POOLER_HOST is not set}"
  code="$(curl -sS -o "$out" -w '%{http_code}' -H "Authorization: Bearer ${SUPABASE_ACCESS_TOKEN}" \
    "${api}/v1/projects/${SUPABASE_PROJECT_REF}/config/database/pooler")" || {
    echo "::error::Could not reach the Supabase Management API." >&2
    exit 1
  }
  if [ "$code" != "200" ]; then
    # The API's error text names a missing permission; it never contains a credential.
    msg="$(jq -r '.message // empty' "$out" 2>/dev/null || true)"
    echo "::error::Reading the pooler configuration failed (HTTP ${code}): ${msg:-no message}. Either give the token that permission or set the repository variable SUPABASE_POOLER_HOST." >&2
    exit 1
  fi
  host="$(jq -r '(if type=="array" then . else [.] end) | map(select((.database_type // "PRIMARY") == "PRIMARY")) | .[0].db_host // empty' "$out")"
  user="$(jq -r '(if type=="array" then . else [.] end) | map(select((.database_type // "PRIMARY") == "PRIMARY")) | .[0].db_user // empty' "$out")"
fi
[ -n "$host" ] || { echo "::error::No session pooler host is available." >&2; exit 1; }

# The host must be a Supabase pooler host. Anything else (in particular the IPv6-only direct host) is refused.
printf '%s' "$host" | grep -Eq '^[a-z0-9-]+\.pooler\.supabase\.com$' || {
  echo "::error::Refusing a non-pooler host from the project configuration." >&2
  exit 1
}
[ "$user" = "postgres.${SUPABASE_PROJECT_REF}" ] || {
  echo "::error::The pooler user does not match the fixed project." >&2
  exit 1
}

echo "Session pooler: host=${host} port=5432 user=${user} (shared session pooler, never the direct host)" >&2
pw="$(jq -rn --arg p "$SUPABASE_DB_PASSWORD" '$p|@uri')"
printf 'postgresql://%s:%s@%s:5432/postgres?sslmode=require\n' "$user" "$pw" "$host"
