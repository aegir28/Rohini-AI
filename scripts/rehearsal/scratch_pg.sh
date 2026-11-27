#!/usr/bin/env bash
# Start / stop a THROWAWAY local PostgreSQL 16 cluster for rehearsals (Debian/Ubuntu, run as root).
# It never touches any other cluster and never connects anywhere else. Needs postgresql-16 and postgresql-16-pgvector.
#   scripts/rehearsal/scratch_pg.sh up      -> prints the admin URL (no password, trust auth, local only)
#   scripts/rehearsal/scratch_pg.sh down    -> stops and deletes the cluster
set -euo pipefail
VER="${PGVER:-16}"; NAME="${SCRATCH_CLUSTER:-rehearsal}"; PORT="${SCRATCH_PORT:-54329}"
case "${1:-}" in
  up)
    pg_lsclusters | grep -q " $NAME " || pg_createcluster "$VER" "$NAME" -p "$PORT" -- --auth-local=trust --auth-host=trust >/dev/null
    pg_ctlcluster "$VER" "$NAME" start 2>/dev/null || true
    until su postgres -c "pg_isready -q -p $PORT"; do sleep 1; done
    echo "postgresql://postgres@127.0.0.1:$PORT/postgres" ;;
  down)
    pg_ctlcluster "$VER" "$NAME" stop 2>/dev/null || true
    pg_dropcluster "$VER" "$NAME" 2>/dev/null || true
    echo "scratch cluster $NAME removed" ;;
  *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
