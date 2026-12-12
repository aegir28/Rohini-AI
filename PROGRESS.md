# PROGRESS: Rohini AI upgrade v2 (branch `upgrade/v2`)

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

### Phase 1: gateway, env models, logging (done)
* `LLM_MODEL_{FINAL,EXTRACT,VISION,SPECIALIST,ROUTER}` resolve through the one gateway (`app/ai/registry.py with_role_models`); an unknown or disabled id is a startup error. Per-call log: stage, model, tokens, latency, cost, schema pass/fail; never document text.
* Files: `app/ai/{registry,factory,gateway}.py`, `app/core/config.py`, `render.yaml`, `backend/.env.example`, `tests/unit/test_llm_model_roles.py`.
* Test: `pytest tests/unit/test_llm_model_roles.py`.

### Phase 2: migrations (done, additive only)
* `supabase/migrations/20261018000001_eval_runs.sql` (owner-only table, no app role can read or write it), rollback `supabase/rollback/20261018000001_eval_runs.down.sql`, pgTAP `14_eval_runs.test.sql`. The case model itself needs no new data table: run artifacts are stored in the existing `analysis_artifacts` (RLS). No existing table or row is touched.

### Phases 3-4: classifier, case model, rule engine (done)
* New `backend/app/casemodel/` (entities, docmeta, checklist, classify, build, rules R01-R12, packs, adapter) and `registry/rulepacks/`. Image vision prompt v2 adds printed marks without names.
* Test: `pytest tests/unit/casemodel`. Fixture SEVO-SYN-ACC-001 fires R01, R02, R03, R06 (and R10/R11), glucose is `not_classifiable`.

### Phases 5-7: second-opinion layer, questions, charts, guard, report JSON (done)
* `second_opinion.py`, `questions.py` (3*safety + 2*impact + 2*specificity + concern - 2*overlap, 5 per doctor, second list opens "I have the full records of my treatment so far..."), `viz.py` (<= 6 chart specs), `guard.py`, `report.py` (`case_report.v3`), new pipeline stage `case_report` (non-critical, after `final_report`), `GET .../results/case-report`.
* **Decisions / conflicts**: the owner's 2026-10-11 rule (all enabled specialists on every case) stays the default; `SEVOAI_SPECIALIST_PLAN=routed` gives the brief's lean plan (3 + Medication Safety, cap 5). The interim reviewer already runs on the FINAL role model. The new question engine only feeds the new report; the existing question flow is unchanged.
* **Limits**: Hindi/Hinglish wording of rule text was written by engineers and has not had a native-speaker medical review; chart titles, usual-practice text and questions are English only (the page says so). Rule packs are `clinically_reviewed: false`.

### Phase 8: frontend (done)
* `src/components/casereport/*`: Case report / Doctor view tabs, English / Hindi / Hinglish and Detailed / Simple (age 9-10) switches from the same JSON, evidence chips that open the exact quote, "Explain this", 11 SVG chart components (range bullets, trend line, swimlane timeline, medicine gantt, symptom line, body map, image viewer with toggleable observations, compare slider, conflict cards, status checklist, 100% stacked bar), copy buttons, emergency banner (112).
* **No file export anywhere**: the contract has no download/export key, the Print buttons were removed, `@media print` blanks the page with a notice, light watermark with the viewer's name and case id, `Cache-Control: no-store` from the API. A screenshot or a copy of the text cannot be blocked and the page does not claim it can.
* The image viewer shows observations in words; it draws boxes only when the report carries a box (none yet) and shows the picture only when a short-lived signed URL is supplied (none yet in this version).
* Test: `cd frontend && npx vitest run src/__tests__/ui/case-report.test.tsx`.

### Phase 9: evaluation (done)
* 20 synthetic cases (`evals/casemodel/`: orthopaedics, cardiology, diabetes, thyroid, pregnancy, neurology, kidney, paediatrics, dermatology, general) with 1-2 planted errors each, `expected.json`, scorer `backend/app/casemodel/evaluate.py`, CLI `backend/scripts/casemodel_eval.py`, CI `.github/workflows/eval.yml`.
* Scores: classifier 1.0, extraction 1.0, uncited claims 0, planted caught 20/20 cases (100%), false alarms 0, banned phrases 0, chart correctness 1.0, question relevance 1.0. **Caveat**: the facts are supplied by hand and the cases were written by the same team as the rules, so this is a regression harness, not clinical validation.


### Phase 10: verification and release notes
* Verified on `upgrade/v2` (commit pushed): backend unit + contract suite all pass (4 failures found on the way were fixed: stage count x2, render.yaml guard wording, a `[:5]` slice guard), integration 226 passed / 2 skipped (need Storage API), pgTAP 413 assertions pass on a fresh Postgres 17 with all 25 migrations, ruff/format/mypy clean, repo guards ok, frontend 510+ vitest tests, tsc, eslint, `next build` all clean, case-model eval 20/20 cases and every gate met, `--record` writes one `eval_runs` row.
* **Smoke test on the fixture**: SEVO-SYN-ACC-001 through the real scripted pipeline (`tests/unit/test_case_report_stage.py`) and through the eval. A live run with the real model provider was NOT done here (it needs the owner's keys and costs money).
* **Not merged to `develop`**: the merge was blocked by the environment's permission check, so it is left for the owner. `upgrade/v2` includes PR #64's commits (it was branched from them).
* Not done by me, owner-controlled: Render deploy (auto-deploy is off; a workspace must be chosen), Netlify publish (locked), applying `20261018000001_eval_runs.sql` to Supabase (use the `supabase-cloud-deploy` workflow, dry run first; it only adds one table and has a rollback).

#### Settings to check
* Render: nothing is required (`SEVOAI_CASE_REPORT` defaults to on). Optional: `LLM_MODEL_FINAL` etc. `SEVOAI_SPECIALIST_PLAN=routed` is NOT set, so all enabled specialists still run.
* Netlify / Supabase: no new variables. Supabase: apply the one additive migration only if you want `eval_runs`; the report does not need it.

## Round 2 (brief revision 2): dashboard, language, theme, calm waiting, specialist recovery
Branch: committed on `develop` (authorised). See `docs/sevoai-upgrade-brief.md` for the requirements and where each lives.

* **Backend**: migration `20261019000001_case_report_language.sql` (+ rollback, pgTAP) adds `cases.report_language`; `PUT /cases/{id}/report-language`; `NewCaseInput.report_language`; `GET /cases/{id}/documents/{doc}/view-url` (short-lived signed address for the image viewer); migration `20261019000002_admin_run_diagnostics.sql` (+ rollback) and `GET /admin/runs/{run}/diagnostics`; specialist background recovery in the collect stage (relevant specialists only, silent skip for the rest); `case_report.v3` gains `lang`, `cards`, `bullets`, `bar_compare`, `donut`, translation pass (`translate.py`, prompt `report_translate_v1`); packet-splitting adapter.
* **Frontend**: dashboard (ECharts + Framer Motion, cross-filtering, drill-down, mobile), language question at case start and in Profile, Light/Dark/System theme (saved per user), heartbeat waiting animation, no failure wording anywhere on the waiting screen, "Try again" resumes the run. Removed the yellow box, doctor view, language/level switches and source chips.
* **Tests**: backend unit (chart choice, language, translation fall-backs, specialist failure cases: recovered, never works, irrelevant), frontend unit (chart options, language, theme, dashboard content, animation text), pgTAP, eval harness gets `bullets_ok`.
* **Live model run NOT done**: this sandbox has no model key (keys live only in Render), so SEVO-SYN-ACC-001 was run through the real pipeline with the scripted (fake) model. The report from that run shows: image dated before the accident, name mismatch, report lists 3 views vs the picture's 2, missing prescription, no follow-up X-ray; glucose cannot be judged. "Normal blood values" is shown by the eval fixture path (its lab sheet prints reference ranges); the golden PDF used by the scripted pipeline test prints none, so there it is correctly not claimed. Please run the fixture once on the deployed site.
* **Honest limits**: Hindi/Hinglish wording of rules is engineer-written and not reviewed by a native speaker; translated questions come from the model and are checked only for numbers and the safety lint; the older `report.v2` written report (kept only as a fallback for runs made before this change) stays English; the image viewer shows the picture only when storage is configured, and draws boxes only when the report carries one (none yet).

## Round 3 – visual restyle (design/sevoai-design.md)

Visual change only; no feature, page, flow, data or API changed.
- Tokens (dark default, light) mapped onto the existing shadcn variable names; Manrope / Inter / Noto Sans Devanagari; flat 16px cards, pill buttons and inputs, dashed drop zone, status colours only as dots, badges, chart marks and 3px left borders.
- Landing (hero, top bar transparent → blurred card on scroll), login/signup, upload, composer, dashboard (KPI cards, themed ECharts, pill question tabs with copy), review animation (teal heartbeat on dark canvas), reduced-motion pulse.
- Dark is now the default theme; Light / Dark / System still saved per user.
- Notes: the hero uses a calm CSS gradient because no photograph is bundled; the app has no sidebar, so navigation is unchanged.
- Checked at desktop and 390px mobile in dark and light; vitest 518 pass, eslint, tsc and build clean.


## Round 4 - images, wording and speed

- Images: the X-ray did not load because the Content-Security-Policy `img-src` did not allow the Supabase storage
  origin the signed address points to (next.config.ts). Fixed, with a test; a failed load asks for one fresh address
  and then falls back to the written observations.
- Wording: the small info boxes inside conflict cards are gone; internal ids (IMG-001) and type codes (imaging_report)
  never reach a person (`casemodel/names.py`: plain names, a final scrub of the whole report); AI observations are 2-4
  short points.
- Speed: see docs/performance.md (live timing table, what changed, the env vars to set).


## Round 5 - mistake learning, question quality, re-analysis

- Part A fixes (prescription photos read as prescriptions with per-field confidence, Indian lab units and ranges, name matching, timeline from "day 4 of fever", who-to-see decided from the whole case, small bugs): see docs/mistake-learning.md.
- Regression library (`evals/regressions/`, CI-gated), `registry/lessons.yaml` injected into prompts, final quality checker with admin log, admin "Report an error", `/admin/errors` dashboard, feedback-to-regression script.
- Questions: five per doctor, one short case-specific question each, never about reading a document; summary explains findings first.
- Re-analyse (quick/full, note, versions, "What changed"), admin batch re-analysis.
- Prompts changed with new versions: image_analysis v3, interim_assessment v2.
- **Not done**: no live model run (no key in this sandbox); the fever case is a synthetic reproduction.


## Round 6 - user feedback: symptoms, simple explanations, download, simple view, the right analysis

- Symptoms found by Rohini AI in every source (symptoms.py + registry/abbreviations.yaml); "What doctors usually consider" (Interim Doctor prompt v3, code baseline, guard blocks "you have X").
- Separate "Your prescription" and "Your test reports" cards with reviewed plain-language lines (registry/explanations.yaml, EN/HI/Hinglish).
- Analysis profiles per item and per case type (registry/analysis_profiles.yaml, casemodel/profiles.py); specialists are told the case type.
- Simple default report view; details behind one remembered toggle; mobile first.
- Report download via a print view + audit log (`report_downloads`, migration 20261021000001); admin-only full analysis; the old print block is gone.
- New regression cases FEVER-002 and DM-001, lessons L017-L019, tests on both sides. docs/mistake-learning.md has the Round 6 table.
- Not done: no live model run (no key in the sandbox).


## Round 7 - short, simple reports for any case

- New `casemodel/brief.py`: the limits of the default view (4 summary lines, 8 symptoms, 3 conditions, 3 next steps, 5 + 5 questions of at most 20 words, about two phone screens), banned labels, no unsupported frequency words, plain symptom phrases, one timeline in days, right counts, nothing dropped silently, title from the main problem; `enforce` fixes hits automatically and logs codes for the admin only.
- Report builder: compact prescription lines with the course status once, only results that need attention plus one "All your other N results are normal" line, one line per scan/ECG, full lists only in the details toggle; on screen and in the PDF.
- Case title after a review ("Fever and cough (13 Oct)") unless the person named the case (`cases.title_source`, migration 20261022000001).
- Lessons L020-L025; regression cases FEVER-003 (the noisy fever report), PREG-001, HEART-001, KID-001; every regression case checks the limits; limits also hold for the 20 synthetic cases and in Hindi and Hinglish.
- Prompt `interim_assessment` v4. Not done: no live model run (no key in the sandbox).

## Fix - Re-analyse "request did not match the expected format"

- Cause: the frontend sent `note: null` for an empty note and the backend wire models reject an explicit null. Fixed on both sides: the app leaves an empty note out; `ReanalysisIn` now accepts a null or empty note and the spellings auto / automatic / default / quick / full in any capitals. A friendly message replaces the technical one.
- Contract test: `backend/tests/fixtures/reanalysis-requests.json` is validated by `tests/contract/test_reanalysis_request.py` and replayed by the frontend `reanalysis-request.test.ts` for all three modes, with and without a note.

## Round 8 - accuracy: facts by code, read twice, verified, measured

- **Registries** (`registry/`, reviewed and versioned, each item `draft` until a doctor approves it): `medicines.yaml` (311 medicines and brands, generated from `registry/_src/medicines.txt` by `backend/scripts/build_medicines_registry.py`), `lab_ranges.yaml` (69 tests, age and sex aware, synonyms), `units.yaml` (Indian count units, conversions), `red_flags.yaml` (warning signs per case type), `case_types.yaml` (urgent text, gaps never raised, body map). Loaders and tests: `casemodel/registries.py`, `tests/unit/casemodel/test_registries.py`.
- **Code decides facts**: `casemodel/ranges.py` (printed range, else the usual range "compared with usual ranges", else none; word and index results follow the lab's own word), `labs.py` (unit conversion), `rxparse.days_of` (x 5/7, weeks), course end dates and counts in `cards.py`/`sections.py`.
- **Read twice**: `labparse.py` (many lab layouts: pipes, columns, two-row, tabs, brackets, ranges in every format, comments are notes, kit lines hidden), `rxparse.py` (Indian shorthand), `crosscheck.py` (the code's reading of the text against the model's facts: agree -> accept, parser-only -> kept (a CRP the model skipped), model-only -> kept only if found in the document, disagree -> optional focused re-read hook, else `unreadable`, counted and said once). `imagequality.py` checks blur, darkness, tilt and cut-off before a photo is read (a severely poor one is not guessed at). Wired into `adapter`/`service._build_case_report`; the admin quality log records agreed, recovered, dropped and unreadable counts.
- **Verified before showing**: `grounding.py` recomputes every test card, medicine card, count and number with a unit from the data and the registries, fixes or removes, and logs to the admin view; medicine purposes come from the reviewed list (a medicine not in it is logged for review).
- **Part 0 fixes**: symptom wording kept (persistent / intermittent / occasional, affects sleep), poor sleep, tests pending are only ordered tests (suggestions go to things to ask about), gaps and urgent-help text fit the case type, no "both head" body map, main problem follows the current situation, the disclaimer once, dextromethorphan and povidone-iodine described correctly, case types detected from the document text too.
- **Measured**: `evals/gold/` (151 synthetic cases in Indian lab and prescription layouts, noisy extraction, poor quality, missing information; `expected.json` written from the numbers the text was printed from), `casemodel/goldscore.py` (accuracy, coverage, hallucinations per field and case type), `backend/scripts/gold_eval.py` (`--gate`), CI `accuracy-gate.yml` (accuracy >= 98 %, no hallucination, no failing regression, lab range/status and medicine purpose >= 99 %), manual `accuracy-report.yml` -> `docs/accuracy.md`.
- **Admin**: `/admin/accuracy` (per field, per case type, over time, doctors' ratings), `/admin/clinical-review` (approve registry items, rate random synthetic reports); migration `20261023000001_accuracy_and_clinical_review.sql` (+ rollback + pgTAP); `publish_eval.py` stores a gold run, `apply_reviews.py` writes approvals back into the registry files.
- Regression case ACC-002 and lessons L026-L030. Models: `LLM_MODEL_EXTRACT` / `_VISION` / `_SPECIALIST` already select separate models per role.
- **Not done**: no live model run (no key in the sandbox); the focused re-read is a hook, not yet a model call; Hindi/Hinglish for the new medicine lines is unreviewed; no clinician has reviewed any registry item or the gold ground truth.

## Round 9 - universal accuracy: one fact ledger, units, completeness, consistency, medicine and specialist knowledge

- **Fact Ledger** (`casemodel/ledger.py`): every lab value, medicine, symptom, diagnosis, imaging finding and event is an entry with value and unit, normalised value and unit, document / page / quote, producer, status (verified / unverified / conflicting / unreadable) and confidence. A sentence of the report may stand only on verified entries (`ledger.enforce`); the ledger is stored as the `fact_ledger` artifact. An image-only reading by a model is `unverified` and shown only with its AI label.
- **Units and ranges**: absolute counts per µL / cumm / x10^3/µL, x10^6/µL and x10^12/L RBC, x10^9/L, K/µL, lakh; the range source order is printed next to the value, printed elsewhere on the report (a "Reference ranges" table; its rows are not results), then the registry by age and sex. A printed range that is off by a power of ten is re-scaled. Critical limits give `critical`. Abbreviated names ("Abs. Lymphocytes") resolve to the absolute count. Duplicate rows of one result on one date are one result; kit controls and wordy lab comments stay out of the results.
- **Symptoms and medicines**: each symptom keeps its own wording, duration and links ("poor sleep because of the cough"), Hinglish symptom words are understood, "morning and night" is two doses a day, a duration after a frequency ("TDS x 3 days") is kept (a real bug: it was dropped when a dose came first), medicine count = cards = extracted lines.
- **Checkers**: `consistency.py` (counts add up, "X of N need attention" names every flagged result or "A, B and N more", names in summaries exist as cards, medicine counts agree) and `completeness.py` (a Completeness Map: every verified, relevant fact lands in the simple view or the details; a missing one is put back from the ledger and logged). `team.py` merges verified specialist findings; findings without a ledger id are dropped and logged. `report._verify_whole` runs ledger -> consistency -> completeness -> contradictions; an item that cannot pass is removed and logged for the admin while the rest still shows; a whole report that cannot pass keeps the calm "being prepared" screen.
- **Medicine knowledge** (`registry/medicines.yaml` `clinical` block for 107 medicines, `registry/interactions.yaml` 35 pairs, `registry/sources.yaml` 73 named sources, `casemodel/medcheck.py`): class, usual adult dose ranges (for checking only), how to take, side effects, cautions, duplicate-therapy groups, antibiotic course notes, brand-contains-more-than-one-medicine. Findings (duplicate therapy, a dose above the usual daily limit, interaction, pregnancy / child / elderly / kidney / liver caution, antibiotic for a viral illness) are raised only as questions for the doctor.
- **Specialist knowledge packs** (`registry/specialists/<specialty>/pack.yaml`, 51 + `interim_doctor`, 698 items): scope, checklist, common Indian conditions, warning signs, test knowledge linked to `lab_ranges`, pitfalls, a question bank; every item cites keys of `sources.yaml` (an item with no source, or an unknown source or lab key, is rejected by `casemodel/knowledge.py`). All are `draft` and reviewed in `/admin/clinical-review` ("Specialist packs"; migration `20261024000001_specialist_pack_reviews.sql`); `apply_reviews.py` writes approvals into the pack. The packs are passages of the evidence library (so they are embedded in pgvector, retrieved and cited, library version `...+packs`), and each specialist's prompt gets its own pack (about 490 tokens) with the five structured-reasoning steps; the Interim Doctor gets its pack plus a one-line summary of every specialist pack (about 2,000 tokens, once per case). A finding that relies on general knowledge must cite a pack item or retrieved reference id or the existing verification drops it.
- **Measured**: gold set 312 synthetic cases (unit traps, SI units, ranges in a table elsewhere, edge values, missing ranges, duplicates, kit controls, comments that look like tests, similar medicine names, frequency words, conflicting dates, two patients, a missing prescription page, specialty reports, MRI / USG / X-ray / cancer / ENT / eye / mental health, handwritten and blurred, multi-page, Hinglish). The gate now needs accuracy >= 98 % overall and >= 95 % per case type and per kind of test, completeness >= 95 % overall and per type, no hallucination, no contradiction, no failing regression. Specialist gold: 255 snippets (5 per specialty) scored for recall / precision of the activated specialist (`evals/specialists/cases.yaml`, `casemodel/specialist_gold.py`); a specialist below 95 % precision is flagged in `/admin/accuracy`.
- Regression cases ACC-003 (the re-analysed fever case) and ACC-004 (range table, durations, abbreviations, Hinglish); lessons L031-L038.
- **Not done / honest limits**: no live model run (no key in the sandbox). The gold set is synthetic and was written with the code, so ~100 % is a regression floor, not real-world accuracy. The specialist router (starter signal lexicons in `registry/signals.yaml`) scores about 65 % recall and 84 % precision on the specialist gold; 18 of 51 specialists are flagged below 95 % precision and need a clinician's review of the lexicons. No clinician has reviewed any pack, medicine fact or range. The Interim Doctor's first pass is told to cite pack ids but its output schema has no source field, so knowledge claims there are protected only by the ledger-id rule.

## Landing page redesign (scroll film)

- Only the public landing page changed (`frontend/src/app/(landing)/`, `components/landing/`); login, upload, review and report are untouched. The three videos in `design/` (renamed `hero-loop.mp4`, `review-loop.mp4`, `orb-loop.mp4`, plus `hero-reference.jpg`, `network.png`, `orb.png`, `review.png`) are turned into frames (`frontend/public/landing/<scene>/d-NN.webp` 64 frames at 1280 px, `m-NN.webp` 32 frames at 720 px for phones, `still.webp`) that play on scroll with a slow zoom, a soft blend between scenes, text that rises in and out with a slight parallax, a pill menu that turns frosted on scroll, a soft glow on the white "Start your review" button (also in the menu), Lenis smooth scrolling and GSAP ScrollTrigger. On phones: fewer frames, no blur, no parallax, no Lenis. With "reduced motion" the stills show and no script runs.
- Round 9 follow-ups found by the full backend run: the evidence library loads the specialist packs only when asked (`load_library(packs=True)`, used by the running service), prompts carry at most 6 pack items per specialist (about 290 tokens) and the Interim Doctor about 1,650 tokens; tokens per case went from 201,915 to 223,390 (+10.6 %), so the token gate is now 235,000 and the tiny-budget test 5,500 micro-USD.

## Round 10 - stuck reviews and speed (see docs/performance.md)

- **Root causes**: a prescription photo with an unread field crashed `document_text` (None into strict wire models; n8n still showed 200 "Success"), `report-versions` 500 for the same reason, a guard that held the whole report for a leftover key, and no overall bound on a run.
- **Fix**: `orchestration/runner.py` runs the stage graph inside the backend (default `ADVISORAI_ORCHESTRATOR=local`; n8n optional): hard deadline 270 s then `finalize` (report from verified facts), bounded retries, watchdog (120 s stall: resume once, then finalise, logged), automatic re-run of failed first reviews of the last 72 h, relevant specialists first, Interim A in parallel with the specialists, parallel document reading, 422/503 for failed stages, low reasoning effort for specialists / extraction / translation.
- Tests: `test_stuck_run_root_cause.py`, `test_runner_never_hangs.py` (13).
- **Not measured**: live accuracy at low effort and live total time (no API key here). No faster model exists in `models.yaml`.

## 2026-10-14 · Live fix: reviews cut short at the collect stage (SEVO-REG-STUCK-003)
- Live cases AC-JZS6 and AC-7TGG: the background retry of a relevant specialist ran past `specialist_collect`'s own 75 s timeout; the critical stage was written off and the run stopped before evidence verification, the Interim Doctor's step B, the 5 + 5 questions and the full report (only the deadline-built dashboard existed).
- Fix: the collect stage now bounds its grace wait and the background recovery by its own window (timeout minus a 10 s closing margin); anything still missing is recorded unavailable, never invented. Regression test `test_specialist_recovery_never_overruns_the_collect_stage` (fails before, passes after).
- Report tab: shows the dashboard report whenever it exists, even if the older written report is missing.
- Setting: `ADVISORAI_RUN_HARD_DEADLINE_SECONDS=600` on Render, so the whole pipeline (incl. step B and questions) fits; 270 s cut those steps on the free instance. Accuracy over the 5-minute target, as required.

## Round 11 - login, speed, questions, images (see docs/performance.md, docs/vision-audit.md)

- **Login never hangs**: one `/me` request at a time, 15 s per attempt, calm retries for up to about 90 s with "Starting Rohini AI… this can take up to a minute the first time." and then a "Try again" button; the backend is woken by a background `/health` call on the landing and login pages; CORS `Access-Control-Max-Age: 600`; clear sign-in errors ("Email or password is incorrect.", "Please confirm your email first (check your inbox)."). Tests: `load-me.test.ts`, `test_cors_preflight_cache.py`.
- **Speed**: hard deadline 300 s; specialists are cut off 100 s earlier (`ADVISORAI_RUN_PROTECTED_RESERVE_SECONDS`) so Interim step B, verification and the questions are never what gets dropped; specialist prompts put the shared case first and the specialist's own part last (prompt cache; `specialist_usage ... cached_in=` in the log); measured stage table in docs/performance.md.
- **5 + 5 questions**: sparse cases got 1-4 questions per doctor; document top-ups (naming the person's own document and its date) now fill each list to five (regression `test_five_plus_five.py`, all 20 cases).
- **Images**: a failed photo reading is retried once and never blamed on the photo; a truly dark/blurry photo gets a note that names the fix (migration `20261025000001_specific_photo_notes.sql`); shadows are evened out before reading. Gaps and the heavy-model list are in docs/vision-audit.md.
- **Not measured**: live times and live accuracy at low reasoning effort (no API key here). Gold set and all 11 regressions unchanged.

## Medical knowledge base removed

- `knowledge/medical` and everything wired to it (markdown_kb, kb_scopes, per-specialist KB retrieval, chat background passages, KB-only source keys, sync script, Dockerfile copy) were removed: it limited the project. Specialist knowledge packs (`registry/specialists`) are unchanged.

## 2026-12-12 · Live-model evaluation, doctor protocol, and the 8 fixes from the simulated doctor review
- `evals/live/live_eval.py`: synthetic cases through the production pipeline with the live model; first run in `evals/reports/live/` (stopped early when the OpenAI credits ran out).
- `company/doctor-validation/accuracy-study-protocol.md` (Stage B study for a publishable figure), live-model review packets, and a simulated (AI, not doctor) review.
- Report fixes in `backend/app/casemodel/`: pregnancy danger signs (`dangersigns.py`), main findings first (`mainfindings.py`), day count on old records, R01 for long-term diagnoses and onsets, other person's results, impossible values, glucose mmol/L plausibility, TB question, question wording. 9 new regression cases (21/21 pass), case-model eval passes, gold 100 %.
- **Not done:** live re-run (no credits), real doctor review. Pregnancy and TB rules are draft until a doctor approves.
