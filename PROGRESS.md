# PROGRESS: SevoAI upgrade v2 (branch `upgrade/v2`)

Resume rule: read the brief (`sevoai-upgrade-prompt_1.md`) and this file first, then continue from the first phase that
is not marked done. Synthetic data only. No secret values are written anywhere in this file.

## Phase 0: Audit (done)

### Repo map

| Area | What exists | Size |
|---|---|---|
| `backend/` FastAPI (Python 3.12) | AI gateway (`app/ai`), document intelligence (`app/docintel`), orchestration service with 15 stages (`app/orchestration`), 51-specialist registry (`registry/agents.yaml`), journey/report builder (report.v2, 12 sections), safety lint (`app/safety`), audit, storage, workflow engine | ~28.8k lines, ~3.3k tests |
| `frontend/` Next.js 15 / React 19 / Tailwind 4 / zod | Chat-first UI, report page (A-E groups), question tracker, evidence drawer, custom-SVG visuals (timeline strip, lab trend, evidence cards, review chart, key-findings board, medication panel) | ~16.5k lines, 488 tests |
| `supabase/` | 24 migrations, 20 tables, RLS + owner columns + composite FKs, 13 pgTAP files (405 assertions) | |
| `n8n/`, `workflows/`, `registry/` | n8n master workflow reads stage descriptors from the backend; YAML registries for agents, models, prompts, policy | |
| `evals/` | Harness with 20 synthetic cases, ground-truth contract, gates (ratchet), `run_eval.py`; no model calls; **not run in CI** | |
| Deploy | Render (`render.yaml`, Docker, auto-deploy off), Netlify (`develop` = production, publishing locked by the owner), Supabase (cloud project, migrations via the manual `supabase-cloud-deploy` workflow) | |

### Brief vs repo

| Brief item | State | Decision |
|---|---|---|
| No PDF / no file export (rule 6) | Report PDF code and endpoints were already removed (PR #63). Remaining `pdf` code is reading *uploaded* PDFs (kept). No export endpoint. | Add `no-store` header, print-hide CSS, watermark, a guard test |
| Models via env, one gateway | One gateway exists, but model ids come from `registry/models.yaml` by tier, not `LLM_MODEL_*` | Add `LLM_MODEL_{FINAL,EXTRACT,VISION,SPECIALIST,ROUTER}` overrides resolved in the gateway; validated against the registry (unknown or disabled id = startup error). Luna's id stays `gpt-6-luna` as supplied by the owner on 2026-10-10 (not re-verified from provider docs: no access to them from here) |
| Structured output + validate + retry once | Exists (JSON schema mode, Pydantic, `schema_retries`) | Keep |
| Per-call log: stage, model, tokens, latency, cost, schema pass/fail | Partly (model, tokens, ms, outcome in ledger) | Add stage, cost and schema result to the log line |
| Case data model with provenance | Verified `NormalizedFact`s with doc/page/quote/confidence exist; no FHIR-like entity layer | New `app/casemodel` package built from existing verified facts |
| Classifier + authenticity flags | Upload "type" only; no authenticity detection | New deterministic authenticity scan (watermark, "sample"/"synthetic", missing signature/stamp) |
| Image checklist | Vision observations exist (`image_evidence`), no per-modality checklist | Checklist spec per modality, parsed into `item/answer/view/bbox/agrees_with_report/confidence` |
| Rule engine R01-R12 | Only record-vs-record conflicts, cross-checks image vs description. No date-order, identity, views, laterality, impossible-value, authenticity or duplicate-test rules | New pure-Python rule engine with unit tests |
| Router 1-3 specialists (+ Medication Safety) | `plan: all_enabled` runs all 51 on every case (owner's explicit requirement on 2026-10-11); `plan: routed` exists | Keep all 51 as the default; add env switch `SEVOAI_SPECIALIST_PLAN=routed` with a lean cap (max 3 + Medication Safety, hard max 5). **Conflict noted**: the two briefs disagree; the default stays the safer, already-accepted behaviour |
| Interim reviewer on `LLM_MODEL_FINAL` | Interim Doctor assessment + chunked reconciliation exist (high effort) | Route its tasks via `LLM_MODEL_FINAL` |
| Second-opinion layer | Partial (second-opinion summary + questions) | New: usual-practice (rule packs), which specialist, what to bring, doctor view |
| Question engine, 5 + 5 scored | Deterministic 3-5 total (owner's 2026-10-11 brief) | **Conflict noted**: the newest brief wins: scored engine, 5 per doctor when triggers allow, semantic dedupe kept, behind `SEVOAI_QUESTIONS=v2` |
| Viz engine + specs | Frontend has several fixed visuals; no spec layer | New spec selector (code) + SVG components: range bullets, trend, swimlane, medication gantt, status checklist, conflict cards, stacked bar, image viewer |
| Safety guard | Output lint (medication directives, doctor verdicts, certainty, diagnosis) + traceability gate | Add guard for dosing, unknown medicine names, new diagnoses, urgent banner, uncertainty badges |
| Eval harness, 20 cases, CI | Harness + 20 cases exist (`evals/`); no CI job; no rule-engine metrics | Keep `evals/` (better than a new folder), add rule-engine cases incl. SEVO-SYN-ACC-001, metrics, and a CI job |

### Committed secrets scan (working tree + all 251 commits on all branches)

* **No real secret found.** Patterns checked: provider API keys (OpenAI/Anthropic-style `sk-`, Google `AIza`, AWS `AKIA`,
  GitHub tokens, Slack tokens), PEM private keys, JWT-shaped tokens, age private keys.
* Working tree: no match.
* History: matches only in three unit-test files that use obviously fake canary strings
  (`backend/tests/unit/test_ai_config.py`, `test_openrouter_provider.py`, `test_n8n_cloud_build.py`). They are test
  fixtures, not credentials.
* No `.env` / `.pem` / `.key` file was ever committed (history checked for deleted files). `backend/.env.example` and
  `frontend/.env.example` hold names with empty values. `frontend/src/lib/auth/credentials.ts` is a client-side
  validation helper (no credential).
* Repo guard `scripts/repo_guards.py` (secrets rule) passes. Keys live only in Render/Netlify/Supabase settings.
* Action for the owner: none required. Rotating the Supabase/OpenAI keys is only needed if they were ever pasted into a
  chat or log outside those dashboards.

### Known weaknesses behind the "inconsistent quality" complaint (from the 2026-10-11 live run)

Specialist lost to a safety-lint rejection with no re-ask; reconciliation overran its output budget; 17 near-duplicate
questions; irrelevant labs explained. All four were fixed in PR #64 (included in this branch's base).

### Migration plan

1. Gateway env overrides + log fields (no schema change).
2. `app/casemodel` (entities, authenticity, doc-meta extractor, rules, builder, viz, questions, second-opinion, guard,
   report builder), all pure code with unit tests.
3. Pipeline: one new stage `case_report` after `final_report`, behind `SEVOAI_CASE_REPORT` (default off in production
   until verified), stored as a run artifact (existing RLS table, so no data migration); one additive migration for
   `eval_runs`.
4. API `GET /analysis/{run_id}/case-report` (no-store) and the React report tabs.
5. Eval cases + CI job; full verification; deploy notes.

## Phase log
