# Rohini AI: project map

Medical-records assistant (patient app + FastAPI backend). Synthetic data only. Paths are from the repo root.

## Top level
- `backend/` FastAPI app (`backend/app/`), tests in `backend/tests/`, config `backend/pyproject.toml` (uv)
- `frontend/` Next.js app, `mobile/` Capacitor Android wrapper, `supabase/` DB, `registry/` clinical YAML
- `ROHINI_BENCH/` benchmark, `evals/`, `docs/` (start with `docs/ai-architecture.md`, `docs/case-model.md`, `docs/deployment.md`)
- `company/` agent/business docs, `review/`, `evidence/`, `n8n/`, `workflows/`, `scripts/`, `render.yaml`, `PROGRESS.md`

## Backend pipeline (`backend/app/`)
Order: document reading → case building → Interim Doctor → routing → specialists → synthesis → guard → report.

| Step | Key file(s) |
| --- | --- |
| Stage list / fan-out definitions | `orchestration/workflows.py` (`StageDef`), run by `orchestration/runner.py` (`LocalRunner`) and `orchestration/service.py` |
| 1 Document reading (OCR, fact extraction) | `orchestration/reader.py`, `docintel/` (`extract.py`, `normalize.py`, `validate.py`, `evidence_stage.py`), `orchestration/image_evidence.py` |
| 2 Case building | `casemodel/build.py` (`build_case`), `casemodel/adapter.py`, `labparse.py`, `rxparse.py`, `entities.py` |
| 3 Interim Doctor | `orchestration/interim_doctor.py` (assessment + comparison models), prompts `interim_assessment_v*.md`, `interim_comparison_v1.md`, `interim_review_v1.md` |
| 4 Routing | `router/router.py` (`route`), `router/signals.py`, `router/strategies.py`, `router/guardrails.py`; agent catalog `agents/registry.py`, `agents/catalogs.py` |
| 5 Specialists | `agents/prompts/<specialty>/` (52 dirs), base prompt `orchestration/prompts/specialist_base_v*.md`, context `orchestration/specialist_context.py`, cross-review `orchestration/crossreview.py` |
| 6 Synthesis | `orchestration/results.py`, `orchestration/report.py`, `orchestration/journey*.py` (patient journey/perspectives), `orchestration/questions.py` |
| 7 Guard | `casemodel/guard.py` (`enforce`), `orchestration/claimcheck.py`, `quality_gate.py`, `casemodel/grounding.py` |
| 8 Report | `casemodel/report.py`, `casemodel/cards.py`, `casemodel/advice.py`, `casemodel/translate.py`, `safety/output_lint.py` |

- **team_findings** ({default, details}) is built in `casemodel/team.py` (~line 40-85, added to the report).
- API routes: `api/*.py` (e.g. `orchestration.py`, `analysis.py`, `chat.py`, `results.py`); app entry `main.py`.
- Other packages: `chat/` (case chat), `auth/`, `billing/`, `credits/`, `db/`, `storage/`, `push/`, `reminders/`, `audit/`, `ai/` (gateway/providers), `workflow/`.

## Prompts
- Pipeline prompts: `backend/app/orchestration/prompts/*.md`, versioned by suffix (`fact_extraction_v4`, `interim_assessment_v5`, `specialist_base_v4`, `challenger_v1`, `case_chat_v1`, `second_opinion_v1`, ...). Add a new `_vN` file rather than editing a shipped one. Loaders: `orchestration/prompt_registry.py`, `promptstore.py`.
- Per-specialty prompts: `backend/app/agents/prompts/<specialty>/`.

## Registry (`registry/`)
YAML: `agents.yaml`, `case_types.yaml`, `analysis_profiles.yaml`, `clinical_context.yaml`, `evidence_library.yaml`, `evidence_scopes.yaml`, `explanations.yaml`, `interactions.yaml`, `lab_ranges.yaml`, `lessons.yaml`, `abbreviations.yaml`; sources in `registry/_src/` (e.g. `medicines*.yaml/txt`). Read by `casemodel/registries.py`, `ranges.py`, `knowledge.py`. See `registry/README.md`.

## Safety modules
- `backend/app/chat/safety.py` urgent-category detection for chat (`urgent_category`)
- `backend/app/safety/red_flags.py` red-flag text check (`check`); also `output_lint.py`, `local_lint.py`, `patient_surface.py`, `plainer.py`, `readability.py`, `deidentify.py`
- `backend/app/casemodel/guard.py` final report guard (`enforce`, `find_red_flags`, `team_emergency_evidence`)
- Safety changes need tests; never weaken a red-flag rule to make a test pass.

## Bench (`ROHINI_BENCH/`)
- Synthetic ground truth + live runs; layout table in `ROHINI_BENCH/README.md`. Rebuild/validate: `python3 ROHINI_BENCH/tools/build.py` (free).
- Run Rohini on cases (PAID, calls OpenAI): `ROHINI_BENCH/tools/run_rohini.sh --n 24 --parallel 3 --budget-usd 2` (flags: `--cases`, `--run-id`, `--case-budget-usd`, `--external <file>`, `--allow-blind`). Needs `backend/.venv`.
- Results go to `ROHINI_BENCH/13_RUNS/<run_id>/` (baseline, `RERUN*-2026-12-07`, etc.). Scoring is separate: `tools/score_external.sh`, `tools/node_eval.sh`; reports via `tools/report.py`.
- Blind answers live in `_restricted_blind/`; do not read them.
- CI: `.github/workflows/rohini-bench.yml`, `accuracy-gate.yml`, `eval.yml`.

## Frontend (`frontend/`, Next.js)
`src/app/` routes (`(public)`, `(rh)`, `(ops)`), `src/v2/` (current screens, `screens/`, `state/`, `ui/`, `auth/`, `lib/`), `src/features/`, `src/components/`, `src/i18n/`, `src/domain/`, `src/lib/`, `src/__tests__/`.
Commands (in `frontend/`): `npm run dev | lint | typecheck | test | build | check:bundle`.

## Mobile (`mobile/`)
Capacitor Android app bundling the frontend (`NEXT_PUBLIC_TARGET=app`). `android/`, `scripts/` (`check-config`, `build-web`, `release`), `RELEASE.md`. Commands: `npm run check | sync | apk:debug | bundle:release | apk:release`.

## Tests
- Backend (in `backend/`): `uv run --no-sync ruff check . && uv run --no-sync ruff format --check .`, `uv run --no-sync mypy`, `uv run --no-sync pytest <path>`. Run only the relevant test files (`backend/tests/`).
- Frontend: `npm test` (vitest), `npm run typecheck`, `npm run lint`.
- DB: pgTAP in `supabase/tests/database/*.test.sql`. CI in `.github/workflows/` (`backend.yml`, `frontend.yml`, `supabase.yml`, `guards.yml`).

## Deploy
- Backend: Render web service `advisorai-backend` (`render.yaml`, Docker `backend/Dockerfile`, health `/api/v1/health`), deployed from `develop`. Env vars set in the Render dashboard.
- DB: Supabase migrations in `supabase/migrations/*.sql` (forward-only, timestamp-named, RLS in the same file). Cloud apply via `.github/workflows/supabase-cloud-deploy.yml` (real deploys only from `develop`). Do not apply live migrations without being asked.
- Android app: built from `frontend/` + `mobile/`; no hosted website. See `docs/deployment.md`.

## Working rules for Claude

RULES:
- Branch: start from origin/claude/nifty-goldberg-lsvfuh (fetch it; create a new branch claude/<topic> from it).
- Do not use subagents.
- Do not run the full backend suite or the paid bench.
- End with: files changed, anything left undone.
- Commit and push.

CREDITS:
- Save credits and tokens on every step.
- Keep replies short: no long explanations, plans or recaps.
- Read only the parts of files you need (grep, line ranges); never re-read a file you already read.
- Batch related edits into one change.
- Don't re-run tests that already pass.
- If the task grows beyond what is written here, stop and ask instead of exploring.
