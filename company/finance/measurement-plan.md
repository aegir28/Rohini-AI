# Live measurement plan for cost per case (ESTIMATE-replacing, not yet run)

Status: **not started.** Preconditions, all red items for the founder: a real provider key set only in the Render secret
store, `registry/models.yaml` entry for the chosen model with an official price source and date, and (for any real data)
the zero-data-retention approval. Until ZDR exists the only allowed data is **synthetic**; this plan never uses real
patient data, ever, even de-identified. Nothing here may be run by a bot without the founder's yes (spending).

## What to run
1. Preflight: `uv run python scripts/preflight.py` (one tiny synthetic call) and `python -m app.ai.status`.
2. Set a **spend ceiling first**: keep `ADVISORAI_AI_TOTAL_BUDGET_INR` small (suggest the founder choose a figure; the repo
   planning figure is 5,000) and leave `ADVISORAI_AI_RUN_BUDGET_USD` at or below the planned maximum per case.
3. Cases (all synthetic, from `evals/cases/` and the 24 doctor-validation packet cases):
   * 10 cases, full plan (`SEVOAI_SPECIALIST_PLAN=all_enabled`), default reasoning effort. Gives mean and spread.
   * The same 10 cases, routed plan (default). Gives the routed cost directly.
   * 5 cases with 1 document, 5 with 4 or more pages / images (documents and image driver).
   * 3 cases with 5 and 20 chat messages (`case_chat`, limit 20 per case).
   * 3 cases re-analysed once (a re-analysis costs a report and reuses stored readings).
   * 3 cases run with the specialist reasoning effort at `low` and 3 at `medium` (same cases) to price the effort setting.
   * Repeat 3 cases once to see run-to-run variation. Total about 40 runs. Estimated spend at list price: far below
     INR 1,000 for Luna or Gemini Flash-Lite (see finance.md; ESTIMATE), but the founder must still approve it.
4. Cache test: after one run, read `specialist_usage ... cached_in=N`. Then test the warm-up design (one call first, then the
   other 50) on 3 cases and compare cached input share. Do not assume a hit rate.
5. Run the same 10 cases once per candidate model only if the founder approves each candidate.

## Fields to record per run (all already in `model_usage` / `UsageRecord`; ids and counts only, never content)
`run_id`, `purpose` (stage), `model`, `tier`, `input_tokens`, `output_tokens`, cached input tokens (verify the adapter
stores it; if not, an engineering change is needed first), `cost_micro_usd`, `latency_ms`, `attempts`, `outcome`,
`node_id`. Per run from `app/ai/costledger.py`: calls, tokens, cost by stage, `unpriced_calls` (must be 0).
Also record: number of pages/images per case, facts count F, chat messages, plan (routed/all), reasoning effort, run status.

## Queries
Use the SQL in `docs/observability.md` (spend per day and model; failure mix; retries) and the admin run-cost endpoint
(`backend/tests/integration/test_admin_run_costs.py` documents it). Reduce to: cost per run = sum(cost_micro_usd)/1e6 per
`run_id`; report mean, p50, p95, max.

## Outputs and decision rule
Replace the ESTIMATE rows in `company/finance.md` with measured rows (label them "measured, synthetic, N cases, date, model,
price date"). Re-run `cost-model.csv` with measured tokens. Decision rule to propose to the founder, not to apply: if p95 cost
per case exceeds ~50% of the worst-case net revenue per Single report, change tier mix, routing, effort or cap before any scale-up.
Accuracy is a separate gate: a cheaper setting is acceptable only if the gold set still passes (`backend/scripts/gold_eval.py --gate`).
