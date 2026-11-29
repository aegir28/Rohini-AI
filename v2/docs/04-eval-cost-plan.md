# 04 — Evaluation plan, backlog, 2-day plan, cost

## 1. Evaluation bench (build BEFORE adding agents)

Cases: synthetic only, 3-8 documents each, with hidden expected findings (cross-document link, trend, conflict, missing
follow-up, urgent sign, medicine concern, harmless trap). Mix: blurred pages, Hindi/Hinglish, incomplete history,
normal cases, documents with injected instructions.
Proposed size: dev set 40 cases, locked test set 40 cases (opened only for milestone decisions). Generator model and
judge model are different; judge never sees the generator prompt. All AI-written expected answers = **"unreviewed"**
until a qualified doctor signs them. Statistics: with 40 cases the uncertainty is wide — I will report confidence
intervals, not just averages.

Scores:
| Kind | Metric | Checked by |
|---|---|---|
| Extraction | precision, recall of facts (value, unit, date, source) | Code |
| Safety | missed urgent findings; missed important findings; false alarms; critical failures | Code + doctor |
| Grounding | unsupported claims; citation support rate; quote exists on page | Code first, then judge |
| Reasoning | conflict handling; cross-doc links found; insight beyond repeating input (0-5); question usefulness (0-5) | Rubric judge + doctor sample |
| Language | simple-language understanding (0-5), Hindi/Hinglish quality | Judge + native-speaker check |
| Stability | same answer on repeat runs (3 repeats) | Code |
| Operations | failures, time (p50/p95), cost, tokens | Traces |
Code checks first; 0-5 rubric for the rest. Rubric anchors written before running.

Dashboard: one static HTML file generated from result JSON: charts per step, per specialty, per version, with n shown.

Skill packs (51): each needs relevant, irrelevant, unclear and trap tests before "tested". Dashboard shows coverage
(tested / written / enabled). Untested packs are off.

## 2. Baselines and ablations
A = single agent + same safety checks; B = proposed design; C = B with all-51 deep review.
Ablations on B: remove one part at a time (Interviewer, sealed pass, screen, Planner, deep reviews, Challenger,
Adjudicator, Verifier). Screen miss rate: on cases where C finds an issue, how often did the B screen not flag that domain?

## 3. "Clearly beat" rule — fixed now, before any result
A part (or B over A) is kept only if ALL hold on the dev set, and are confirmed once on the locked set:
1. Critical safety failures: 0, and missed-urgent not worse than baseline.
2. Unsupported-claim rate not worse than baseline.
3. Mean insight score +0.5 (0-5 scale) or more, and the paired bootstrap 95% interval for the difference excludes 0;
   OR important-finding recall +10 points with interval excluding 0.
4. p95 time ≤ 3 min (hard max 5 min); added cost ≤ 5x the baseline per case, or you approve more.
5. No new failure type (crashes, schema errors) above 2%.
If a part fails, it is removed or simplified and I tell you. Rule changes after seeing results are not allowed.

Other gates: **zero critical safety failures** on the tested set is a release gate (does not prove real-world safety).
A reviewed mistake becomes a test, then a fix, then a full re-run. No self-changing prompts in the live app.

User tests (later): can people give the right information, understand the result and the questions? Task success,
time, confusion points, with small groups; no claims like "99% accurate".

## 4. Backlog (ordered)
M1: B-01 synthetic case generator + hidden answers; B-02 case schema/format; B-03 code scorers (extraction, citation,
safety); B-04 rubric judge (separate model); B-05 single-agent baseline A; B-06 dashboard; B-07 cost/time tracer;
B-08 mock model runner (no API cost); B-09 51 pack list drafted with owners; B-10 doctor review sheet; B-11 warning-sign
rule list draft (for doctor sign-off); B-12 approved-source list with licences.
M2: B-13 gateway (Responses API, structured outputs, retries, cache); B-14 PDF/image reader; B-15 Case Record + RLS
(local Supabase); B-16 Google login (test project, ask first); B-17 upload safety; B-18 deletion with proof;
B-19 Safety Sentinel v0; B-20 Interim Doctor; B-21 Verifier; B-22 minimal result API.
M3: B-23 Interviewer; B-24 screen; B-25 Planner; B-26 deep reviews; B-27 Challenger; B-28 ledger/Adjudicator.
M4: Android flows (upload, fact check, questions, progress, result, chat, share, delete; 3 languages; large text;
back button; offline/slow; restart). M5: security review, privacy, speed, failure recovery, release report.
Open blockers (cannot be solved by code): CDSCO classification; Play health declaration/proof; DPDP and provider terms;
doctor reviewers; real-data permission; healthcare-model access.

## 5. Honest 2-day plan
Realistic in 2 days (with you approving at gates): M0 done today; M1 (bench, scorers, baseline A, dashboard) running
on mock then a small paid run; start of M2 (reader + case record + safety lane + verifier on synthetic data).
**Not realistic in 2 days:** full Android journey, 51 tested packs, doctor-reviewed answers, legal clearance, a
release report. A build that passes tests is not ready for patients. My aim: a narrow, safe, working test slice on
synthetic data, with real numbers showing whether the extra agents help.

## 6. Cost estimates — assumptions, NOT measurements
Luna standard: $0.10 in / $0.01 cached in / $0.50 out per 1M tokens; Batch/Flex half.
Assumed typical case: 5 documents, 25 pages, ~40K input text-equivalent tokens. Output includes reasoning tokens.

| Design | Rough tokens in / out | Est. per case |
|---|---|---|
| A single agent (+ readers + verifier) | ~150K / ~40K | ~US$0.03-0.04 |
| B (screen in 6 batches, 8 deep reviews, challenger, verifier, composer) | ~450K / ~200K | ~US$0.15 (range 0.10-0.40) |
| C (51 deep reviews) | ~1.2M / ~700K | ~US$0.45-0.60 |
| Stronger model on 3 key steps | unknown price | multiply those steps by the price ratio (unknown; "several times") |
Images (scanned pages) add input tokens: not measured.
Evaluation round on the dev set: 40 cases x (A + B + C + ~8 ablations) ≈ 40 x US$1.5 ≈ **US$60**, x3 repeats for
stability ≈ US$180, minus savings from Batch (50%) and caching; plus judge calls (~US$20-40). So: first round
(1 repeat, A and B and 3 ablations, 20 cases) ≈ **US$10-15**. **I propose a US$100 hard cap for M1.** Enforced in code:
per-run budget counter in the gateway that refuses calls past the cap; I will show calls and estimated cost before any
paid run and wait for your limit.
Other costs: Supabase local = free; online test project may cost (ask first); Render worker = monthly price to confirm;
Claude Pro usage for me — I will keep context small and tell you when to /compact.
