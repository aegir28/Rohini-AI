# .github

CI workflows (`workflows/`):

| Workflow | Runs |
| --- | --- |
| `backend.yml` | `uv lock --check`, `ruff`, `mypy`, `pytest` on Python 3.12 and 3.13 from the lockfile; the frontend fixture drift check. Integration tests skip here (no database). |
| `frontend.yml` | `npm ci`, typecheck, lint, tests (wire parity with the backend API-surface snapshot, safety-rule parity, secret-hygiene tests), production build. |
| `guards.yml` | `scripts/repo_guards.py`: the project name, no committed secrets, and the temporary no-AI-yet boundary. |
| `supabase.yml` | The real local Supabase stack: `supabase db reset` from a clean database, `db lint`, **pgTAP / RLS tests**, then the backend **integration tests** (two users, anon, the user-context mechanism, audit, signed URLs). |

## When they run (to keep GitHub Actions minutes down)

Nothing here is a weaker check: only *when* and *how* the same jobs run changed.

* **Pull requests: only into `develop`** (`branches: [develop]`), and only when a file the workflow reads changed (path filters).
  A docs-only change runs `guards` and `gitleaks` and nothing else.
* **Concurrency:** a newer push to the same branch or pull request cancels the older run of the same workflow.
* **Heavy jobs** (`backend`, `supabase`, `frontend`, `backend-image`) run on pull requests into `develop`, **not on every push to
  `develop`** (the pull request already ran them on the same code), plus **weekly** on `develop` (Monday, which also refreshes
  the caches pull requests start from) and **by hand** (Actions -> the workflow -> Run workflow).
* **Cheap safety gates** (`guards`, `accuracy-gate`, `regressions`, `case-model eval`, `gitleaks`) also run on every push to
  `develop`, so a commit pushed straight to `develop` still meets them.
* **Dependency audits** (`dependency-audits`) run when a lockfile or manifest changes, weekly, and by hand.
* Linux runners only (`ubuntu-latest`); no Windows or macOS. Dependencies are cached (uv, npm, the Next.js build cache, the
  Docker layer cache). Long jobs have a `timeout-minutes`.
* `supabase-cloud-deploy`, `supabase-db-backup` and `accuracy-report` are manual and never cancel a run in progress.
