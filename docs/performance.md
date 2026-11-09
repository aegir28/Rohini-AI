# Analysis speed: what the live logs showed, and what changed

Source: Render `stage_timing` and `specialist_timing` log lines of the live run `7dcf3737` (12 Oct 2026, all 51
specialists, `LLM_MODEL_*` = `gpt-6-luna`). Fixed codes and numbers only; no patient content is in these lines.

## Before: every stage of that run

| Stage | Seconds | Note |
| --- | ---: | --- |
| intake_safety | 21.7 | **no model call**: database round-trips only |
| document_text | 115.1 | images and documents read once each (vision + OCR) |
| fact_extraction | 118.1 | model |
| case_structuring | 30.6 | |
| evidence_retrieval | 43.6 | |
| interim_assessment | 81.7 | Interim Doctor A (high reasoning) |
| routing | 22.4 | **no model call** |
| specialist_fanout | 22.2 | **no model call**: it only plans the 51 items |
| specialist_collect | 109.1 | the items themselves ran for about 415 s (12:14:07 to 12:21:02) |
| evidence_verification | 25.1 | |
| cross_review | 24.5 | |
| interim_review | 75.4 | |
| interim_comparison | 136.9 | Interim Doctor B (high reasoning) |
| personalized_questions | 32.7 | |
| final_report | 138.8 | |
| case_report | 29.0 | code plus the translation call |
| **Stage total** | **1027 (17.1 min)** | first stage start to last stage end: **23.1 min** |

The three stages that call no model (intake_safety, routing, specialist_fanout) still cost 21 to 22 s each. That is the
database: every store call opened its own session and re-checked the login role, and `_flags` read one artifact per
workflow stage, one query at a time, on every stage.

## Before: the specialists

The 51 items finished one after another, from 26 s to 283 s, about one every 5 s. A single specialist takes 25 to 30 s
(`clinical_psychology` 25.6 s, `neurosurgery` 26.6 s, `cardiothoracic_surgery` 27.8 s); the rest of the time was
**waiting for a free slot**: the gateway allowed 6 requests in flight and n8n ran batches of 6, so 51 items were nine
waves of about 30 s.

| Slowest items (queue wait included) | Seconds |
| --- | ---: |
| hematopathology (`item_deadline_exceeded`) | 282.9 |
| family_medicine (`item_deadline_exceeded`) | 282.8 |
| radiation_oncology | 280.3 |
| obstetrics | 274.8 |
| palliative_care | 273.3 |
| immunology | 270.8 |
| urology | 261.1 |
| psychiatry | 257.6 |
| interventional_radiology | 253.3 |
| nephrology | 251.8 |

The two items past the 300 s item deadline were the only specialist failures of the run; they are what the background
recovery from the last round retries.

## What changed

1. **Specialists run in ONE wave (51 at once; it was two waves of 26 and 25, before that nine).** `limits.max_parallel_agents` 6 to 26 (n8n reads it from the plan, so the
   workflow is unchanged) and `ADVISORAI_AI_MAX_CONCURRENT_REQUESTS` 6 to 26, `..._REQUESTS_PER_MINUTE` 60 to 300.
   51 items become batches of 26 and 25. Expected: about 2 x 30 s instead of about 270 s.
2. **Rate-limit handling.** When the provider answers 429, the gateway now pauses every new request for the provider's
   own wait (`retry-after`, else the backoff) instead of letting each caller retry into the same limit. Items are still
   retried, never dropped; the recovery rounds from the last release still apply.
3. **Database overhead.** `_flags` reads all stage results in one query (was one per stage); the system-session role
   check runs once per process (was every session); the 51 specialists read the case context, routing plan and
   reference evidence once per run from memory instead of each loading and validating them again.
4. **Documents and images are read once.** Every document and image is read in `document_text` and stored as an
   artifact; every later stage and every specialist reads that artifact. A resumed run reuses it. Nothing re-reads a file.
5. **Compact input.** Specialists already get the structured case (facts, timeline, allowed ids), never raw text, and
   a specialist's own section list scopes the derived material. The prompt text is deliberately unchanged: the
   evaluation harness depends on it, and "same accuracy" is only claimable for a prompt that has been evaluated.
6. **Reasoning effort.** New, off by default: `ADVISORAI_AI_REASONING_EFFORT_SPECIALIST` and
   `ADVISORAI_AI_REASONING_EFFORT_TRANSLATE` (`low|medium|high`, default `medium` = today). Only those two call groups can
   go below medium. The Interim Doctor (`review.interim_assessment`, `review.interim_comparison`) stays `high`, and a
   test pins that.
7. **Translation in parallel.** The case-model report needs only the case, so it is built right after case
   structuring, in the background; its translation runs alongside the specialists and every later stage. The
   `case_report` stage only collects the result (it was a serial 29 s at the end).
8. **Progressive dashboard.** The checked report built from the case alone is stored as a preview as soon as it exists.
   `GET /analysis/{run}/case-report` returns the final report, or the preview while the run is still going. The analysis
   page and the case thread show the dashboard under the review animation, card by card, and the final report replaces it.
   A report the safety check blocked is never shown early.

## Model per role

`LLM_MODEL_SPECIALIST` already selects the specialists' model and `LLM_MODEL_FINAL` the Interim Doctor, reviewer and
report; both must name an enabled model in `registry/models.yaml`. The only OpenAI model registered is `gpt-6-luna`,
and this repository cannot read OpenAI's price list, so no faster model is registered here. To use one: add its entry
(id, verified prices, `max_output_tokens`) to `registry/models.yaml`, then set `LLM_MODEL_SPECIALIST` to its id on Render.
`LLM_MODEL_FINAL` stays `gpt-6-luna`.

## After

Not measured live: this build environment has no model key. What can be said from the logs above is the part each change
removes. Expected for the same case: specialists 415 s to about 120 s (two waves plus recovery), the three no-model stages
and every other stage lose database time, `case_report` 29 s to about 0 s. Together roughly 23 min to roughly 14 to 16 min
with the models unchanged; lowering the specialist effort and using a smaller specialist model reduce it further. Run
SEVO-SYN-ACC-001 once after deploying and compare `stage_timing` with the table above.

---

# Round 10: stuck reviews and the 5-minute target

## Why reports never appeared (root causes, found in the Render logs and reproduced in tests)

1. **Prescription photos crashed the stage.** `image_evidence._prescription` passed `None` for unread optional fields
   (strength, frequency, days, patient name, date) to strict wire models, which reject explicit nulls. The
   `ValidationError` failed `document_text` after 100+ s of work. n8n still showed green because the backend answered
   200 with `status=failed`. Fixed (`_present()` helper) and contained: one unreadable image can no longer fail the stage
   (`image_reading_invalid`, logged for the admin). Tests: `test_stuck_run_root_cause.py`.
2. **`report-versions` returned 500** for the same reason (`None` `created_at` / `note`). Fixed.
3. **A held report was never released.** The safety guard blocked the entire report for a leftover export key, and
   `finish` returned `failed` if any critical stage failed even when a report existed. Now the key is removed and logged,
   and a run with a report is `partial`, never `failed`.
4. **Nothing bounded the run.** Background retries, waits and stage timeouts were each bounded but their sum was not;
   a run could sit at one stage for ever.

## What now makes hanging impossible (`orchestration/runner.py`)

- The orchestration runs **inside the backend** (`ADVISORAI_ORCHESTRATOR=local`, default). A run has a **hard deadline of
  270 s** (`ADVISORAI_RUN_HARD_DEADLINE_SECONDS`); at that point `finalize` builds the case report from the verified
  facts (30 s cap) and finishes. Every retry loop is bounded by count and by the time left. A checker that fails removes
  the item (logged), it does not hold the report.
- **Watchdog**: a run with no progress for 120 s (`ADVISORAI_WATCHDOG_STALL_SECONDS`) is resumed once, then finalised;
  logged as `watchdog_resumed` / `watchdog_finalised` in the admin quality log. Failed first reviews of the last 72 h
  with no newer run are re-run once automatically after the deploy (this covers case AC-XRGU and the others).
- The internal stage API answers **422/503** when a stage fails (visible in n8n if `ORCHESTRATOR=n8n` is used).
- Tests: `test_runner_never_hangs.py` (normal run, a hanging stage, all 51 specialists failing, budget exhausted, checker
  failing, watchdog, failed stage not 200, all features still present).

## Budgets (defaults, all env vars)

| Step | Budget | Setting |
| --- | ---: | --- |
| each specialist | 60 s | `ADVISORAI_SPECIALIST_ITEM_TIMEOUT_SECONDS` (registry `item_timeout`) |
| 51 specialists, all at once (26 at a time) | 90 s; only clearly unrelated ones can be skipped, relevant ones are started first | `..._SPECIALIST_STAGE_BUDGET_SECONDS` |
| Interim Doctor A | parallel with the specialists (no longer waits) | workflow graph |
| Interim Doctor B | 40-60 s | `..._INTERIM_REVIEW_BUDGET_SECONDS` |
| report build, checks, translation | 25-30 s | `..._REPORT_SIMPLIFY_BUDGET_SECONDS` |
| whole run | 270 s | `ADVISORAI_RUN_HARD_DEADLINE_SECONDS` |

## Speed changes

- No n8n hop and no per-stage database floor: stages run in one process, the 22 s code-only stages are gone, stages run
  as a dependency graph (Interim A, evidence and the 51 specialists run together).
- Documents: non-image files are read in parallel (4 at a time), images 8 at a time.
- Reasoning effort: `low` for specialists, extraction and translation (`ADVISORAI_AI_REASONING_EFFORT_SPECIALIST/_TRANSLATE/_EXTRACT`),
  `high` for Interim Doctor B only; Interim A is `medium`.
- Re-analysis reuses the stored document readings and facts (quick re-analysis), so it does not read the files again.
- Progressive results: the case report (symptoms, prescription, tests, possible conditions, questions) is built from the
  case itself right after the interim assessment and is served by `GET /analysis/{run}/case-report` while the
  specialists are still running.

## Honest accuracy statement

- Offline (scripted model): gold set, regressions and case-model checks are unchanged (see PROGRESS.md for the figures).
- **Live accuracy for `low` effort has not been measured**: there is no API key in the build environment. Run the gold set
  with the live model once (`backend/scripts/gold_eval.py --gate` with a key), and if any score drops set
  `ADVISORAI_AI_REASONING_EFFORT_SPECIALIST=medium`. Nothing was lowered silently.
- Models: `registry/models.yaml` has only `gpt-6-luna`. No faster model is registered, so `LLM_MODEL_EXTRACT` and
  `LLM_MODEL_SPECIALIST` stay `gpt-6-luna`. Options to add if you want a faster tier: a smaller "mini" model of the same
  OpenAI family, or a fast Gemini Flash-class model; add it to `models.yaml` with the prices from the provider's own
  price page (none are invented here), point the two env vars at it, and run the gold set before keeping it.

## Timed scripted end-to-end run

Scripted model, all 51 specialists + Interim Doctor + case report, `LocalRunner` end to end on the test rig case: **3.8 s,
status `complete`**. (The rig uses one fixed synthetic case, not SEVO-SYN-ACC-001 or the fever case separately; the report
builder for those two is covered by the case-model tests.) Scripted models answer instantly, so this is platform overhead
only; the live total depends on the model and needs a key to measure.

## Infrastructure answers

- **Render**: the free instance (0.1 CPU share, 512 MB, sleeps after 15 min, 30-60 s cold start) cannot reliably hold 26
  parallel calls plus the case-building code and a watchdog; a cold start alone eats a fifth of the budget. For the
  5-minute target use at least **Starter** (always on, 0.5 CPU, 512 MB); **Standard** (1 CPU, 2 GB) is the comfortable
  choice. The work is waiting on the provider, so CPU matters mostly for case building and PDF.
- **n8n cloud trial**: when the trial ends the account is downgraded/locked and workflow executions stop, so with n8n in
  the loop **no review would start**. That is why the backend now runs the orchestration itself: **recommended: leave
  `ADVISORAI_ORCHESTRATOR=local`; n8n is not needed**. `ORCHESTRATOR=n8n` stays available (paid n8n or self-hosted on
  Render) but is not required and adds the per-stage hop delay.
- **OpenAI 429s**: the Render logs of the last runs contain no 429 / rate-limit lines; the account limits were not what
  slowed the runs. The gateway still pauses on 429 using the provider's Retry-After. With 26 parallel calls a low usage
  tier may start to throttle; check the OpenAI usage tier if `rate_limited` ever appears in the admin log.

---

# Round 11: measured run, protected stages, prompt cache

## The last full live run (Render logs, 14 Oct, run `eae8ab86`, n8n-style hops, free instance)
| Stage | Seconds | Note |
| --- | ---: | --- |
| intake_safety | 6.2 | no model call: database round trips (about 6 s floor per stage) |
| document_text | 90.7 | read budget; some documents unreadable (see Round 11 image notes) |
| vision_ocr | 5.8 | |
| fact_extraction | 19.9 | model |
| case_structuring | 8.1 | |
| routing | 6.7 | no model call (DB floor) |
| evidence_retrieval | 10.4 | |
| specialist_fanout | 6.6 | no model call (plans the 51) |
| interim_assessment (A) | 35.2 | parallel with the specialists |
| specialist_collect | 72.2 | the 51 specialists finish inside this window |
| evidence_verification | 8.6 | |
| cross_review | 8.2 | |
| interim_review | 23.9 | |
| interim_comparison (B) | 31.3 | |
| personalized_questions | 13.4 | |
| final_report | 19.4 | |
| case_report | 9.1 | |
| **Total** | **about 6 min 5 s** (09:39:22 to 09:45:30) | |

Findings: about 6 s of every stage is database latency, not work (7 stages x about 6 s = 40 s); document reading is the
biggest block (91 s); the specialists run in about 72 s once started; steps B, questions and the report are about 90 s in
a row. No 429 / rate-limit lines were found in the logs of that run. Earlier runs on 14 Oct failed in `document_text`
(`stage_internal_error`, fixed in Round 10).

## What changed in Round 11
1. **Protected stages.** `ADVISORAI_RUN_HARD_DEADLINE_SECONDS` is now 300 s (default). The specialists are cut off
   `ADVISORAI_RUN_PROTECTED_RESERVE_SECONDS` (100 s) earlier (slow and unrelated ones first, relevant ones started first,
   logged only). Evidence verification, Interim Doctor step B, the questions and the report only ever use that reserve, so
   they are never what gets dropped. (Set the Render variable to 300; the earlier 600 is not needed.)
2. **Prompt cache.** Each specialist request now starts with text that is identical for all 51 specialists (shared rules and
   lessons in the system message, then the case, its profile, the evidence and the retrieved references) and ends with the
   part that belongs to that specialist (its perspective, guidance, limits, knowledge pack, allowed ids). The provider can
   read the long shared prefix from its cache. The log line `specialist_usage ... cached_in=N` shows the cached tokens per
   call; check it after the next live run (nothing was invented about the hit rate).
3. Login and sleeping-backend fixes are in `PROGRESS.md` (Round 11).

## Not measured / not changed (honest)
- Live times after these changes need one real run. The database floor of about 6 s per stage on the free instance and the
  95 s of document reading are the remaining large blocks; the expected path to 3 minutes is a paid always-on Render
  instance in the same region as Supabase plus the local runner (no n8n hops).
- Per-specialist output caps were not lowered: the live accuracy effect is unmeasured and a cut answer would be invalid.

## Round 3 (2026-11-03): where a 4 min 59 s run went, and what changed

Source: the last live run (`workflow_runs` / `workflow_steps` / `model_usage` of run `274edabf`, plus the Render
`stage_timing` lines of 15:29-15:34 UTC). Timings only; no case content was read.

| Stage (live run) | Work inside the stage | Time the stage took in the log | Extra spent outside the work |
|---|---|---|---|
| intake_safety | 1.7 s | 5.9 s | 4.2 s |
| document_text | 4.7 s | 9.1 s | 4.4 s |
| fact_extraction | 21.9 s | 26.1 s | 4.2 s |
| case_structuring | 4.7 s | 8.9 s | 4.2 s |
| evidence_retrieval | 26.0 s | 30.3 s | 4.3 s |
| interim_assessment (own view, parallel) | 33.3 s | 37.5 s | 4.2 s |
| routing | 2.4 s | 6.6 s | 4.2 s |
| specialist_fanout + the 5 specialists | model calls 20-37 s | fan-out 6.6 s, collect 8.0 s, about 66 s from dispatch to collect | |
| evidence_verification | 6.3 s | 10.5 s | 4.2 s |
| challenger (skipped, disabled) | 0 s | 6.1 s | 6.1 s |
| cross_review (parallel with interim_review) | 4.0 s | 8.3 s | 4.3 s |
| interim_review | 34.0 s | 38.3 s | 4.3 s |
| interim_comparison | 44.9 s | 49.1 s | 4.2 s |
| personalized_questions | 9.9 s | 14.2 s | 4.3 s |
| final_report | 21.0 s | 25.3 s | 4.3 s |
| case_report | 4.9 s | 9.1 s | 4.2 s |

Findings

1. The whole run took 299 s and finished its last stage at 296 s: it ended 4 s before the 300 s hard deadline
   (`ADVISORAI_RUN_HARD_DEADLINE_SECONDS`), it did not hit it. The run is `partial` because the final report missed the
   reading-level check once (`quality_check_not_met`); nothing was cut by a deadline.
2. The slowest stage is `interim_comparison` (45 s, two sequential model calls, one of 38 s), then `interim_review`
   (34 s), `interim_assessment` (33 s) and `final_report` (21 s). These are model time (medium reasoning, the final model).
3. Every stage spends about 4.2 s OUTSIDE its own work. That is the database: each trip from the backend (Render,
   Singapore) to the database (Supabase "Rohini AI", Tokyo) costs about 0.7 s, and a stage made 5 to 8 of them in a row
   (read the run, read the stage result, read the steps, read the flags, mark running, mark done, store the result).
   Across the 13 stages on the longest path this is about 55 s of a 299 s run.
4. Only 5 specialists ran (3 routed + Medication Safety, plus a second Medication Safety call), all `ok`: the deployed
   plan is `SEVOAI_SPECIALIST_PLAN=routed` (the default in `backend/app/core/config.py`), not all 51. The two waves of 26
   therefore never applied to this run. The specialists took about 66 s from dispatch to collect: the slowest model call
   was 37 s and Medication Safety made two calls one after the other.

What changed (no step, check, model, reasoning effort or specialist was removed)

* `OrchestrationService._run_stage`: the four independent reads at the start of a stage (the run, its stored result, the
  step list, the stage results used for the flags) now run at the same time, and the two writes at the end (mark the step
  done, store the stage result) run at the same time; a skipped stage does the same. That is 3 fewer sequential database
  trips for a normal stage and 3 fewer for a skipped one (about 2 to 3 s each time, about 25 to 35 s per run).
* `registry/orchestration.yaml` `max_parallel_agents` 26 to 51 and `render.yaml` `ADVISORAI_AI_MAX_CONCURRENT_REQUESTS`
  26 to 51: if the plan is ever `all_enabled`, all 51 specialists go in ONE batch. Retry with backoff is unchanged. The
  OpenAI account's real rate limits are not verified from this repository; if a 429 appears, lower both together.
  Note: with 51 at once the database pool (`pool_size` 5 + `max_overflow` 5 in `app/db/database.py`) also becomes a
  bottleneck, so raise it first if the plan is switched to all 51.

Expected after the change (estimate from the live timings, NOT yet measured on a live run): about 299 s to about 245 s.
The model chain that remains is `evidence_retrieval` -> specialists -> verification -> interim review (34 s) ->
interim comparison (45 s) -> questions (10 s) -> final report (21 s) -> case report, about 150 s of model time that
depends on the previous step's answer, plus fact extraction, structuring and intake (about 35 s) before it. 1.5 to
2.5 minutes cannot be reached without removing a step, using a faster model or less reasoning, which were ruled out. The
limit is the sequential model chain: review, then comparison (it reads the review), then the questions (they read the
comparison), then the report (it reads the questions).

## Round 4: why a database call costs ~0.5 s, and what was changed (no change to what the model sees)

Measured on the live run `274edabf` (3 Nov): a stage spent about 4.2 s outside its own work while it made 8 database calls
one after the other, so one call costs about 0.5 s. The backend (Render, Singapore) and the database (Supabase, Tokyo,
`ap-northeast-1`) are about 90 ms apart, and each call needed about 5 round trips: check the pooled connection
(`pool_pre_ping`), BEGIN, prepare, execute, COMMIT (the pooler is in transaction mode, so prepared statements are
off). A call with two statements needed about 7.

| Call (per use) | Round trips before | After | What changed |
|---|---|---|---|
| read a run / the steps / a stored result / the list of results (one statement) | 5 | 3 | `Database.system_statement`: autocommit, no BEGIN/COMMIT |
| mark a step (`set_step`, two statements) | 7 | 3 | one statement (data-modifying WITH) + autocommit; the progress number is the same (checked on the live database inside a transaction that was rolled back) |
| the "running" mark of a stage | on the stage's path | off the path | written while the stage works; always finished before the step's end is written |
| store a stage result (`put_artifact`, two statements) | 7 | 7 | unchanged: the new SQL could not be checked against the live database from here |

Pool: `pool_size`/`max_overflow` 5 + 5 to 10 + 10, because a stage reads with four calls at once and stages run side by side.

What was NOT changed, and why
* The model steps (interim assessment 33 s, interim review 34 s, interim comparison 45 s, final report 21 s). The accuracy gate,
  the gold set and the regression library need the real model and its key, which must not be copied to a laptop, so a
  shorter prompt, a lower reasoning effort or fewer output tokens could not be proved safe here. They stay as they are.
* The chain review -> comparison -> questions -> report cannot run at the same time: the questions and the report read the
  comparison (`_journey` loads `interim_comparison`), the comparison reads the review. Running them together would change
  what they are given.
* The wait screen shows the calm star animation driven by the run's `progress` (pinned by `review-wait.test.tsx`: no
  step names, no percentages). Showing the running step would reverse that decision, so it is left to the owner.

The structural fix is the database region. The 90 ms is the Singapore to Tokyo distance. A Supabase project in Singapore
(`ap-southeast-1`) would cut every round trip to about 2 ms: the whole database share of a run (about 55 s before Round 3)
would become a few seconds. That is a new project and a data move, so it is an owner decision.

---

# Round 12: three safe speed-ups (no prompt, model, check or reasoning change)

| Change | Where | Why it is safe |
| --- | --- | --- |
| Evidence retrieval runs its (up to 24) searches together, 8 at a time (`RETRIEVAL_PARALLEL`) | `OrchestrationService._evidence_retrieval` | They were awaited one by one. The answers are merged in the original query order, so the chosen passages (ties included) are identical. |
| The Interim review asks its batches of claims together, inside the same stage budget | `OrchestrationService._interim_review` | Each batch holds different claims, so they never depended on each other. Same prompts, same validation, merged in batch order. A batch that fails is still carried by the fallback synthesis. The gateway's limiter still caps how many run at once. |
| Retry waits get random spread (`GatewayConfig.backoff_jitter`, 0.25 in the real app, 0 by default) | `AIGateway._delay`, `app/ai/factory.py` | It only ADDS time, so the provider's own "retry after" is never shortened and the 30 s cap still holds. Calls that failed together no longer retry together into the same rate limit. |

Not done on purpose: **hedged (duplicate) requests.** A hedge pays for two calls and conflicts with the gateway's rule that a request
whose outcome is unknown is never repeated (`provider_ambiguous`); it needs its own budget and ledger design first.

Not measured live (no API key in the build environment). After deploying, run one case and compare the `stage_timing`
lines of `evidence_retrieval` and `interim_review` with the table at the top of this file.
