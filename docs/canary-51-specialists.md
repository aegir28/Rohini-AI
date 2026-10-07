# Canary configuration for the 51-specialist architecture

Every case is reviewed by all 51 specialist perspectives (`registry/orchestration.yaml`, `specialists.plan: all_enabled`).
This page records the explicit canary settings, the arithmetic behind them, and what is **not verified**.

## External limits: not verified

| Item | Status |
|---|---|
| Gemini `gemini-3.1-flash-lite` free tier: 15 RPM, 500 RPD | **External limit not verified.** Reported by the owner from AI Studio on 2026-10-07; nothing in this repository can confirm it. |
| Gemini tokens-per-minute limit | **External limit not verified.** Check it in AI Studio before the canary. |
| n8n Cloud plan's execution-time limit | **Not verified.** The workflows set `executionTimeout: 3600`; the plan may allow less. |
| Render's proxy limit for one HTTP request | **Not verified.** n8n item calls are 300 s; stage calls up to 420 s. |

Nothing above is a constant in code. Each limit is a setting you can change.

## Canary settings (all explicit; none relies on an in-code default)

| Setting | Where | Canary value | Why |
|---|---|---|---|
| `ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE` | `render.yaml` | 12 | A conservative share of the reported 15 RPM. Every provider attempt, retries included, takes a slot. 51 specialists need about 4.3 minutes of slots. |
| `ADVISORAI_AI_MAX_CONCURRENT_REQUESTS` | `render.yaml` | 2 | Requests in flight. |
| `limits.max_parallel_agents` | `registry/orchestration.yaml` | 2 | n8n runs two specialist items at once (all 51 still run, in more waves). Raise it with the rate on a paid tier. |
| `ADVISORAI_AI_REQUEST_TIMEOUT_SECONDS` | `render.yaml` | 45 | One provider attempt. |
| `ADVISORAI_AI_RUN_BUDGET_USD` | `render.yaml` | 1.00 | See the cost table. |
| `ADVISORAI_AI_DAILY_BUDGET_INR` | `render.yaml` | 500 | A per-UTC-day ceiling on top of the cumulative `ADVISORAI_AI_TOTAL_BUDGET_INR`. |

For a paid tier, raise `..._REQUESTS_PER_MINUTE`, `..._MAX_CONCURRENT_REQUESTS` and `max_parallel_agents` together. The
limiter is per backend process: with more than one instance, give each its share.

## Time

* **One specialist item.** n8n waits `specialists.item_timeout_seconds` = 300 s. The backend stops itself
  `item_deadline_margin_seconds` = 20 s earlier (280 s), so it always answers first. Inside that time a transient provider
  failure (429, unavailable, timeout) is retried for the same specialist after 15 s and 30 s (at most 2 more rounds), only
  while a whole 45 s attempt still fits. The failure is stored only when the retries are used up.
* **Worst case of one gateway call**, from the settings: 2 schema asks x (3 attempts x 45 s + 2 x 30 s of `retry-after`
  backoff) = 390 s, and a validation re-ask doubles that. That is longer than an item, which is why the hard 280 s
  deadline exists: the call is cut off at the item's deadline instead of outliving n8n.
* **The collect stage** waits up to `collect_grace_seconds` = 60 s for items still running in the process. Only after
  that is a missing specialist recorded `not_run`, and the roster is then closed: a result that arrives later is
  discarded visibly (logged), never silently overwritten and never in conflict with the stored report.
* **The fan-out as a whole** has a 1200 s budget (`stage_time_budget_seconds`). Items that would start later are recorded
  `stage_time_budget_exceeded` without a model call. At 12 requests/minute the 51 requests need about 4.3 minutes.
* **Stage timeouts** (`registry/workflows.yaml`): `interim_review` 420 s (review budget 360 s) and `final_report` 420 s
  (rewrite budget 240 s). The model-heavy stages add up to at most 2880 s of ceilings, leaving at least 600 s of n8n's
  3600 s for the rest. n8n's `executionTimeout` stays the outer safety boundary.

## Cost (paid-price accounting, $0.25 in / $1.50 out per 1M tokens)

Estimates from a model of the prompt: about 1.9k + 0.17k x F input tokens per specialist call (F = facts in the case; the
scripted runs measured 2.1-2.3k for 2 facts) and about 450 output tokens. They are estimates, not measurements.

| Scenario | Estimated cost per case |
|---|---|
| Normal (F=20) | about $0.12 |
| Large (F=60) | about $0.22 |
| Every specialist re-asked once (F=60) | about $0.41 |
| Transient retries re-billing 20% of specialists (F=60) | about $0.26 |
| Stress: every call twice and long answers (F=60) | about $0.48 |

The absolute worst case (every specialist call re-asked on schema AND validation, so 4x) can reach about $0.9-1.25 on a large case: that is what the hard stop is for.

`ADVISORAI_AI_RUN_BUDGET_USD` = 1.00 covers every row above, and is 4.5x a large case, so a runaway loop stops quickly. It is
enforced by the gateway before every call. When it is used up: no new call is launched (specialists, review batches or
rewrites), nothing is retried to get around it, finished specialists keep their results, the rest are recorded
`budget_exceeded`, and a valid partial report is produced. The per-run counter is in process memory (a restart resets
it); the cumulative and daily caps are read from the usage ledger.

## Interim review

The reviewer is asked in bounded batches: at most 30 claims each (an answer of `max_output_tokens=3000` holds roughly
20-30 items), perspectives kept together and in registry order, at most 12 batches and 360 seconds. A batch the reviewer
cannot answer, a claim beyond the cap and any batch after the time budget are carried by the deterministic fallback, so no
perspective is dropped and every item keeps its claim ids (which carry the specialist id).

## What to check before the canary

1. Gemini's real RPM, RPD and tokens-per-minute limits, and set the two `render.yaml` values accordingly.
2. n8n Cloud's execution limit for your plan, and Render's request limit.
3. Run one synthetic case end to end and read the `specialist transient failure`, `interim review` and
   `report simplification` log lines.
