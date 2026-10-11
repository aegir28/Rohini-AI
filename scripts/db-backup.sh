#!/usr/bin/env bash
# One-time ENCRYPTED logical backup of the AdvisorAI Postgres database (schemas public, auth, storage metadata).
#
#   DB_URL                postgres URL of the SESSION POOLER (from scripts/supabase-pooler-url.sh); never printed
#   BACKUP_AGE_RECIPIENT  the age PUBLIC key (age1...) the backup is encrypted to. Only its owner can decrypt.
#   OUT_DIR               where the encrypted file and the manifest are written (default ./backup-out)
#
# The dump is written to RAM-backed storage (/dev/shm, mode 0700) only long enough to be checked, then encrypted;
# the plaintext is removed on exit and is NEVER written to OUT_DIR. OUT_DIR receives only:
#   sevoai-db-<UTC time>.dump.age   the encrypted custom-format dump
#   manifest.json                   hashes, sizes, tool versions, table list and row counts (no row contents)
#   SHA256SUMS                      sha256 of the encrypted file
# It reads the database (pg_dump, SELECT count(*)) and changes nothing. Credentials are never echoed.
set -euo pipefail
umask 077

: "${DB_URL:?DB_URL is required}"
: "${BACKUP_AGE_RECIPIENT:?BACKUP_AGE_RECIPIENT (an age public key) is required}"
out="${OUT_DIR:-backup-out}"
pg_dump_bin="${PG_DUMP:-pg_dump}"
pg_restore_bin="${PG_RESTORE:-pg_restore}"
psql_bin="${PSQL:-psql}"

printf '%s' "$BACKUP_AGE_RECIPIENT" | grep -Eq '^age1[0-9a-z]{58}$' || {
  echo "::error::BACKUP_AGE_RECIPIENT is not an age public key (age1..., 62 characters)." >&2
  exit 1
}

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
work="$(mktemp -d -p "${SHM_DIR:-/dev/shm}" sevoai-backup.XXXXXX)"
chmod 700 "$work"
cleanup() { find "$work" -type f -exec rm -f {} + 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT
mkdir -p "$out"
plain="$work/plain.dump"

echo "Dumping schemas public, auth and storage (custom format, no owners or grants)..." >&2
"$pg_dump_bin" "$DB_URL" --format=custom --no-owner --no-acl \
  --schema=public --schema=auth --schema=storage --file="$plain"
[ -s "$plain" ] || { echo "::error::The dump is empty." >&2; exit 1; }

# --- integrity checks on the plaintext (it is only ever in RAM) -----------------------------------------------
toc="$work/toc.txt"
"$pg_restore_bin" --list "$plain" > "$toc" || { echo "::error::pg_restore cannot read the dump." >&2; exit 1; }
entries="$(grep -cvE '^;|^$' "$toc" || true)"
[ "$entries" -ge 10 ] || { echo "::error::The dump table of contents is implausibly small ($entries entries)." >&2; exit 1; }
for table in "public cases" "public documents" "public workflow_runs" "public model_usage"; do
  grep -Eq "TABLE DATA ${table} " "$toc" || { echo "::error::The dump has no data entry for ${table}." >&2; exit 1; }
done
head -c 5 "$plain" | grep -q '^PGDMP' || { echo "::error::The file is not a custom-format dump." >&2; exit 1; }
plain_sha="$(sha256sum "$plain" | cut -d' ' -f1)"
plain_bytes="$(wc -c < "$plain" | tr -d ' ')"

# Row counts read at the same time (informational: they match a restore only if nothing was written in between).
counts="{}"
for t in public.cases public.documents public.workflow_runs public.model_usage auth.users storage.objects; do
  n="$("$psql_bin" "$DB_URL" -X -At -c "select count(*) from ${t}")"
  counts="$(jq -c --arg t "$t" --argjson n "$n" '. + {($t): $n}' <<<"$counts")"
done
tables="$(grep -E 'TABLE DATA' "$toc" | awk '{print $6"."$7}' | sort | jq -R . | jq -sc .)"

# --- encrypt, then verify the encrypted file ---------------------------------------------------------------------
enc="$out/sevoai-db-${stamp}.dump.age"
age -r "$BACKUP_AGE_RECIPIENT" -o "$enc" "$plain"
[ -s "$enc" ] || { echo "::error::The encrypted file is empty." >&2; exit 1; }
head -c 21 "$enc" | grep -q '^age-encryption.org/v1' || { echo "::error::The output is not an age file." >&2; exit 1; }
if head -c 5 "$enc" | grep -q '^PGDMP'; then echo "::error::The output looks like a plaintext dump." >&2; exit 1; fi
enc_sha="$(sha256sum "$enc" | cut -d' ' -f1)"
enc_bytes="$(wc -c < "$enc" | tr -d ' ')"
( cd "$out" && sha256sum "$(basename "$enc")" > SHA256SUMS && sha256sum --check --status SHA256SUMS )

jq -n --arg stamp "$stamp" --arg enc "$(basename "$enc")" --arg enc_sha "$enc_sha" --argjson enc_bytes "$enc_bytes" \
  --arg plain_sha "$plain_sha" --argjson plain_bytes "$plain_bytes" --argjson entries "$entries" \
  --argjson counts "$counts" --argjson tables "$tables" \
  --arg pg_dump "$("$pg_dump_bin" --version)" --arg age "$(age --version)" \
  --arg commit "${GITHUB_SHA:-unknown}" \
  '{created_utc:$stamp, file:$enc, encrypted_sha256:$enc_sha, encrypted_bytes:$enc_bytes,
    plaintext_sha256:$plain_sha, plaintext_bytes:$plain_bytes, toc_entries:$entries, schemas:["public","auth","storage"],
    table_data_entries:$tables, row_counts:$counts, tools:{pg_dump:$pg_dump, age:$age}, workflow_commit:$commit,
    format:"pg_dump custom (-Fc), no owners, no grants, age-encrypted"}' > "$out/manifest.json"

echo "Backup written: $(basename "$enc") (${enc_bytes} bytes, sha256 ${enc_sha}); plaintext was never stored." >&2
