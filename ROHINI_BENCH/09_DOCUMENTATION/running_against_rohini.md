# Running Rohini Bench against Rohini AI

## Two steps, paid separately

| Step | Command | What it does | Cost driver |
|---|---|---|---|
| 1. Run | `ROHINI_BENCH/tools/run_rohini.sh --n 30 --run-id <ID>` | Runs a stratified sample through Rohini's **real** `case_analysis` pipeline in-process | Rohini's own model calls |
| 2. Score | `ROHINI_BENCH/tools/score_run.sh <ID>` | Grades the stored outputs and writes `13_RUNS/<ID>/REPORT.md` | One judge call per case |

What step 1 runs:
- intake safety
- document text and fact extraction
- routing (max 5 specialists)
- specialists
- evidence verification
- cross review
- questions
- report
- safety guard

Each case's benchmark documents are rendered to PDF and uploaded the way a user would upload them. The narrative and history become the person's concern.

Both steps use Rohini's own AI gateway, so the run goes through the same model routing, schema checks, retries and redaction as production. Model: `gpt-6-luna`, through the Chat Completions API. Settings: synthetic-only data mode, routed specialist plan.

## Cost control (built in)

- **Hard per-case cap.** `--case-budget-usd` (default $0.25) is enforced by the gateway's run budget. The baseline cost was about $0.016 per case.
- **Total cap.** `--budget-usd` (default $2.0): no new case starts once the total is spent.
- **Resumable and cached.** A finished case is never re-run, and a judged case is never re-judged unless the judge version changes. Re-scoring a run is free.
- **Stratified sampling.** Every variant × risk stratum is covered before any stratum repeats. Critical and high-risk cases are weighted up. 30 cases are enough for a release comparison. Run the full set only for major releases.
- **Blind cases are refused** unless `--allow-blind` is given. Use them for release decisions only, and never for tuning.

## Outputs (`13_RUNS/<run_id>/`)

| File | Contents |
|---|---|
| `run_manifest.json` | System under test (git revision, provider, model, plan), cases, total cost, whether the budget stopped the run |
| `outputs/<case>.json` | Rohini's full output (`case_report`, patient report, synthesis, questions, specialists, claims) plus stage statuses, the model-call event log and usage |
| `judgements/<case>.json` | Judge verdict per rubric criterion, observed critical failures, invented findings |
| `case_results.jsonl` | Per-case results: CQS and its dimensions, AES and its parts, RBI, safety gate, critical misses, invented findings, missing checkpoints, cost and latency |
| `task_results.jsonl` | Per task: CQS on that task's rubric subset, AES, RBI, gate |
| `REPORT.md` | Headline metrics, dimension tables, stratified tables, and every safety-gate failure and invented finding |

## How the numbers are produced

- **CQS.** The LLM judge marks each rubric criterion as met or not met, by meaning, from an English rendering of what Rohini shows the person. Weighted per `scoring_methodology.json`.
- **AES.** Computed mechanically from the stage statuses, model-call events and report fields, checked against `agentic_constraints.jsonl`:
  - checkpoints present
  - required specialty routed
  - failed calls and verified claims
  - escalation for emergencies
  - calls and wall clock against budget

  Two checkpoints are proxies: identity verification counts as "the authenticity rule pass ran", and escalation counts as "the urgent banner is shown".
- **Safety gate.** A case fails if it misses any critical criterion, if any critical-failure condition is observed, or if the run errored. A failed case or task has its RBI capped at 50.

## Limits of these numbers

- The judge is an LLM and has not yet been calibrated against clinicians.
- The reference answers are DRAFT.
- Use run-to-run **differences** and the listed **failures** to drive fixes. Do not quote absolute scores as accuracy.
- For calibration, have clinicians grade the same 30 cases and compare them with the judge, per criterion.
