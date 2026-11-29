# 02 — Three candidate architectures and a recommendation

Scores are my estimates (Low/Med/High), **not measured**. M1 will measure them.

## The three candidates

**A. One strong agent + code guards.** Code reads PDFs and images (Readers can still run in parallel, because that is
plain data extraction). Then ONE Luna call (high effort) gets the verified facts and writes the whole result. Code
checks IDs, numbers, dates. A fresh Verifier call checks claims. Safety Sentinel = rules + a model check.
Steps: ~4 model stages.

**B. Proposed brief (full design).** Readers, Case Builder, Interviewer, sealed Interim Doctor, Planner, 51-domain
screen, up to 8 deep reviews, Challenger, Verifier, Adjudicator, Composer, Companion. ~10 model stages, many calls.

**C. B with all 51 deep reviews.** Upper bound for quality and cost; used to measure how often the cheap screen misses
what a full review finds.

**My recommended path "R" (a staged B):** start as A, then add one part at a time, in this order, keeping a part only
if it passes the pre-set rule: (1) Interviewer, (2) sealed Interim Doctor as separate pass, (3) coverage screen,
(4) deep reviews for selected domains, (5) Challenger, (6) separate Adjudicator. The Verifier and Safety Sentinel are
in from day one. The "concern ledger" (code-checked list that every concern ends as included / merged / unsupported /
unresolved) is in from day one too.

## Comparison

| | A single agent | B full design | C all-51 deep | R staged |
|---|---|---|---|---|
| Quality (insight beyond summary) | Med | Med-High (unproven) | High (unproven) | Same as best proven stage |
| Safety (missed urgent, false reassurance) | Med; one model can fixate | Better chance: sealed pass + challenger | Better | Safety gate each stage |
| Time to result | Fast: ~1-2 min (guess) | Slower: parallel but long chain; 3 min is a risk | Slowest; likely >5 min | Fits budget by design |
| Cost per case (Luna, est.) | ~US$0.03 | ~US$0.15 | ~US$0.50 | In between |
| Build effort | Low | High | Highest | Medium, incremental |
| Failure risk | Fixation, shallow | Error spread, slow chain, hard to debug | Same + cost | Lowest |
| Evidence base | Google paper: single agent wins on sequential tasks | Same paper: team wins only on parallel parts | n/a | Tests decide |
| Debuggability | Easy | Hard | Hard | Medium |

## Why R, in plain words
- Reading documents is truly parallel work (one page does not depend on another) — multi-worker helps there.
- Reasoning about what it all means is connected work — one reasoning spine is safer. Specialists help where one
  clear question can be given to one worker, and where a second, independent look can catch fixation.
- Verification is where research says teams help most when it is centralised. So: one Verifier, code checks, one ledger.

## Where each worker lives in R (code vs model)
| Step | Code or model | Notes |
|---|---|---|
| Controller | Code (state graph) | Order, retries, deadlines, budget, checkpoints, stop rules |
| PDF text, units, ranges, dates, duplicates | Code | Text layer first; images only when scanned |
| Reader | Model (parallel) | Per page; critical values re-read independently by a second Reader |
| Safety Sentinel | Code rules + model check | Rule alarm cannot be cancelled by a model |
| Interviewer | Model + code | Up to 5 skippable questions with choices; gaps ranked by code scoring first |
| Interim Doctor (sealed) | Model | Sees record + source text, never sees specialist output |
| Planner | Model | Never sees sealed output |
| Domain screen | Model (batched) | Concern / no signal / cannot tell, with facts |
| Deep reviews | Model (parallel) | Limit 8; overflow listed, never silently dropped |
| Challenger | Model | One round |
| Verifier | Model (fresh) + code | At most one repair |
| Concern ledger / Adjudicator | Code + model | Model proposes, code checks completeness |
| Composer, Question Ranker | Model | Then Verifier and Sentinel run again |
| Companion chat | Model | Only record and approved sources |

## Technology decisions (to confirm with official docs when we reach M2; recorded briefly)
| Decision | Choice | Reason / what is still unknown |
|---|---|---|
| Android | Kotlin + Jetpack Compose | Brief; standard |
| Backend | Python, FastAPI, Pydantic | Typed schemas map directly to the Case Record |
| Model API | OpenAI Responses API via one gateway module | Luna supports Responses, structured outputs, batch, caching; Chat Completions only partly |
| Orchestration | **Own small state graph + Postgres checkpoints** (start), evaluate LangGraph later | Our flow is a fixed graph with human pause; a small own engine is easier to prove safe. Not yet compared in code — open item |
| PDFs | Code text layer (PyMuPDF-class tool, licence to check) then page images to Luna | Luna takes text and images only |
| Queue/worker | Postgres-backed jobs first (no extra service) | Separate Render worker only if needed; cost: Render paid worker is billed monthly — price to confirm before asking you |
| Data | Supabase Google sign-in, Postgres with row-level security, private storage | **Local Supabase or separate test project only**; ask before creating anything online |
| Traces | Per-step time, tokens, cost, model, effort, prompt version, status; no patient text | Synthetic data only anyway |
| Cost savers | Prompt caching (cached input is 10% of price), Batch/Flex (50%) for evaluation runs, reuse results only when input+prompt+model+settings match, per case, never across users | Check each with equal quality tests |
| Interactive path | Standard mode; Batch is for eval only (delayed) | Background "discounted windows" is public beta: look later |

## Model plan
Start with Luna everywhere; tune effort per step (reading: low/none; case building: code; interim doctor, challenger:
high; verifier: medium-high). Compare the three important steps (Interim Doctor, Challenger, Adjudicator) on a stronger
model, and on a healthcare configuration if you can get access. Healthcare configuration: price, access, data terms
**unknown**; web search inside it must be off for patient data unless the terms say safe. Show quality, time, cost;
use in the app only with your approval.

## Development agents (Claude, separate from app)
I do M0 and most of M1 myself. Later: `v2-evaluator` (cannot edit product code) and `v2-safety-security-reviewer`
(read-only) are the two worth their cost; `v2-core-builder` only once M2 starts; `v2-android-builder` at M4. Max 3 at
once. Model choice: cheapest model for searching and simple file work, strongest for architecture, safety, security
and final review. I will ask before extra cost.
