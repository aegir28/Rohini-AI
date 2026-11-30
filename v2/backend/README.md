# Rohini AI v2 backend (synthetic data only)

Python 3.13 package `rohini`: pipeline (readers, case builder, safety, reviewers, verifier, ledger, composer),
CLI, and the FastAPI server for `docs/05-api-contract.md`. Models propose, code controls. All clinical content
(safety rules, packs, Hindi/Hinglish strings) is AI-written and UNREVIEWED.

## Run the tests
```
cd v2/backend
python -m pytest -q
```
Postgres tests start a throwaway local Postgres 16 (needs `/usr/lib/postgresql/16/bin`, run as root so it can `su postgres`).
If it cannot start they are skipped with `NOT TESTED: local Postgres 16 could not be started`. No test makes a network call.
Optional env: `ROHINI_PGBIN` (Postgres bin dir), `ROHINI_SKILLPACKS_DIR` (pack dir; default `v2/shared/skillpacks`).

## CLI (evaluator contract)
```
python -m rohini.cli run --case <case_dir> --config <json|baseline_A|B_full|C_all51|ablate_<part>> \
  --gateway mock|openai --out <out_dir> [--packs <dir>] [--store <sqlite file>]
python -m rohini.cli validate-packs --dir v2/shared/skillpacks
```

## Run the server
```
export SUPABASE_JWT_SECRET=...        # HS256 secret of the Supabase project (names only here)
export DATABASE_URL=postgresql://...  # optional; unset = in-memory SQLite (dev only, lost on restart)
uvicorn rohini.api.main:app --port 8000
```
Apply `v2/supabase/migrations/0001_schema.sql` then `0002_rls.sql` to Postgres (Supabase provides `anon`, `authenticated`,
`auth.uid()`; tests use `tests/pg_shim.sql` as a stand-in). `0003_storage_policy_sketch.sql` is a NOT TESTED sketch.

## Environment variable NAMES
| Name | Use |
|---|---|
| SUPABASE_JWT_SECRET | HS256 secret to verify access tokens |
| SUPABASE_JWT_AUD | expected audience (default `authenticated`) |
| SUPABASE_JWKS_URL | optional JWKS URL for RS256/ES256 (NOT TESTED against a real endpoint) |
| DATABASE_URL | Postgres connection (psycopg); the role must NOT bypass RLS in production |
| ROHINI_STORAGE_DIR | local file storage dir (dev) |
| SUPABASE_URL, SUPABASE_SERVICE_KEY | Supabase Storage adapter (NOT TESTED); server only, never in the app |
| ROHINI_GATEWAY | `mock` (default) or `openai` |
| ROHINI_CONFIG | config name or JSON path (default `baseline_A`) |
| ROHINI_SKILLPACKS_DIR | skill pack directory |
| ROHINI_USER_BUDGET_USD | per-user spend cap (default 5) |
| ROHINI_MAX_JOBS | concurrent pipeline jobs (default 4) |
| ROHINI_PUBLIC_BASE_URL | prefix for share URLs |
| ROHINI_ALLOW_PAID | must be `1` for any paid call (only the Chief Supervisor sets this) |
| OPENAI_API_KEY, OPENAI_BASE_URL, ROHINI_MODEL | paid gateway (key from env or proxy only) |
| ROHINI_BUDGET_LEDGER | path of the US$15 hard-cap ledger |

## Layout
`rohini/api/` (app, service, repo, errors) · `rohini/auth.py` · `rohini/uploadguard.py` · `rohini/blobstore.py` ·
`rohini/db.py` + `rohini/sqlstore.py` (SQLite/Postgres) · `rohini/packscreen.py` (`screen(pack, facts)` for the pack-test runner) ·
`v2/supabase/migrations/`.
