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

1. **Specialists run in two waves, not nine.** `limits.max_parallel_agents` 6 to 26 (n8n reads it from the plan, so the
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
