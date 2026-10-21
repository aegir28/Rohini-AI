# Phase report 1: cost and quality hardening

Branch `feat/hardening-phase-1` (off `develop`). Seven commits-worth of work, one theme each. No PR opened.

## What changed

| # | Change | Where | Default |
|---|---|---|---|
| 1 | Routed specialist plan: relevant specialists (max 4) + Medication Safety, hard cap 5, nobody padded in | `orchestration/service.py` `_plan_lean`; `SEVOAI_SPECIALIST_PLAN` | **routed** (was all enabled) |
| 2 | A specialist the case's signals do not point to is skipped *before* its model call; status `skipped`, reason `no_relevant_signal`, shown as "not run", never as a failure | `_specialist_item`; `SPECIALIST_SKIP_NO_SIGNAL` | on |
| 3 | Prompt cache: shared case prefix first, specialist part last, one per-run `prompt_cache_key`; extraction cached by SHA-256 of prompt+schema+document text (an unchanged file makes no extraction call; ids and quote checks still run on every use) | `ai/gateway.py`, `providers/openai.py`, `extraction_cache.py` | on |
| 4 | Cost ledger per run and stage; `GET /admin/costs/runs`, `GET /admin/runs/{id}/cost` (admin only, numbers only, migration `20261101000001`); regression test fails if a reference run costs >15% more than `tests/fixtures/cost_baseline.json` | `ai/costledger.py` | n/a |
| 5 | Challenger stage: an independent second reader on its own model (`LLM_MODEL_CHALLENGER`); findings kept only with a real evidence id (and a real claim id for `unsupported_claim`) and passing the output lint; dropped ones are counted | `orchestration/challenger.py`, prompt `challenger_v1` | **off** (`CHALLENGER_ENABLED`) |
| 6 | Independent final claim check: re-grounds citations and numbers, honours Challenger objections; removals counted by reason; same verdict feeds the report and the Evidence page | `orchestration/claimcheck.py` | on |
| 7 | `backend/scripts/ablation.py`: all-51 vs routed-5, each with/without Challenger | | n/a |

Challenger independence is enforced twice: config refuses `LLM_MODEL_CHALLENGER == LLM_MODEL_SPECIALIST`, and at run time the stage is skipped (`challenger_same_model`, `challenger_model_not_configured`) rather than ever reusing the specialist model.

## Measured (ablation, golden fracture case, scripted provider)

| config | specialist calls | claims kept | planted recall | calls | cost (USD) |
|---|---|---|---|---|---|
| all-51 | 51 | 3 | 0.67 | 58 | 0.304 |
| all-51 + challenger | 51 | 3 | 0.67 | 59 | 0.309 |
| routed-5 | 4 | 2 | **0.33** | 11 | 0.036 |
| routed-5 + challenger | 4 | 2 | 0.33 | 12 | 0.041 |

Routed costs about **12%** of all-51; the Challenger adds roughly 1-2 points of cost on the full plan and about 12% on the routed one (it is a fixed extra call).

**Caveats, stated plainly**
- The provider is scripted and offline: this shows the *shape* of cost and coverage, not real-model quality. A real-model ablation needs a configured provider and key; none was available.
- Routed lost recall on this case: radiology and anesthesiology findings were planted but not routed (routed ran diabetology, endocrinology, general medicine, orthopedics). The cost saving is real; the recall drop is a routing-signal gap to look at before relying on routed in production. Not fixed here.
- The per-run cost cap already existed (`ADVISORAI_AI_RUN_BUDGET_USD`, gateway-enforced); I added none. The new 15% guard is a regression test on the reference run, not a runtime limit.
- Prompt-cache savings are not measurable offline (the fake provider reports none); the test proves the prefix and key are shared, not the discount.

## Verification

Backend ruff, format and mypy clean (`mypy .`, tests included). Frontend `tsc`, `eslint` and `vitest` (659) pass. `scripts/repo_guards.py` ok. Full backend suite was not run here (left to CI); the files touched were tested individually. A claim-check false positive (digits inside names like `Marker10a`) was found by `test_live_blockers` and fixed.

## Needs a decision

1. Routed recall gap (above): improve routing signals, or keep `all_enabled` for cases with imaging.
2. Pick a Challenger model different from the specialist model before enabling it.
3. Apply migration `20261101000001_admin_run_costs.sql` where the admin cost view is wanted (rollback file included).
