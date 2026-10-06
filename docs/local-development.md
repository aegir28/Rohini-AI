# Local development

```bash
# backend (Python 3.12+, uv)
cd backend && uv sync --locked --extra dev
uv run --no-sync pytest                     # unit tests (no database needed)
uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy app tests

# database-backed tests: a local Supabase stack, or the labelled native substitute without Docker
supabase/native/run.sh up                   # prints ADVISORAI_TEST_ADMIN_DATABASE_URL
supabase/native/run.sh pgtap                # database tests (RLS, privileges, functions)
ADVISORAI_TEST_ADMIN_DATABASE_URL=... uv run --no-sync pytest tests/integration

# the provider-free end-to-end acceptance test (real Postgres, fake provider)
uv run --no-sync pytest tests/integration/test_acceptance_e2e.py

# evaluation (offline, synthetic) with the regression gates
.venv/bin/python ../evals/run_eval.py --gate

# frontend
cd frontend && npm ci && npm run typecheck && npm run lint && npm test && npm run build
```

Repo guards (naming, secrets, AI boundary, cloud deploy, n8n): `python3 scripts/repo_guards.py`.
The pgvector tests need the `vector` extension on the local Postgres (`apt install postgresql-16-pgvector`).
