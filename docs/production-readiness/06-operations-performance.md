# 6. Operations, performance, incidents

## Timing instrumentation (new)
`OrchestrationService.run_stage` logs one line per executed stage:
`stage_timing run=<run id> stage=<id> status=<ok|…> code=<fixed code|-> cached=<bool> duration_ms=<n> queued_ms=<n>`
and keeps the last 2000 in memory. Only ids, fixed codes and numbers. Gateway usage rows already carry latency,
attempts and outcome per model call. Test: `tests/unit/test_stage_timing.py`.

## Mock benchmark (`backend/scripts/bench_stages.py`, no provider called)
One synthetic case, all 51 specialists: **60 model calls** in total (51 specialist items; fact extraction 2,
interim assessment 1, interim review 4, interim comparison 1, personalized questions 1). Orchestration code time is a
few hundred ms in total (final_report ≈ 230 ms; everything else < 50 ms), so the code itself is not the bottleneck.
Projection with an *assumed* 30 s per call (arithmetic, not a measurement): 51 specialist calls ≈ 25.5 min at
concurrency 1, 13.0 min at 2, 6.5 min at 4.

**The reported ~35-minute run was not reproduced and its cause is not confirmed.** The arithmetic above shows
low concurrency × slow calls × rate-limit waits and retries can plausibly reach that, which is a hypothesis. To confirm:
run one approved synthetic case on staging and read the `stage_timing` lines and gateway usage rows. No
before/after improvement is claimed; the move from concurrency 2 to 4 is unmeasured and depends on the unverified
account limit.

## Incident, backup, rollback (documented intent; none rehearsed)
- Incorrect-report / clinical-safety incident: stop the affected feature flag path, preserve run ids, notify clinical
  lead, review, correct, record. Data exposure: revoke keys, preserve logs, counsel decides on notification.
- Backups: provider-managed; restore drill NOT done; RPO/RTO not set by the owner.
- Rollback: Render redeploy previous image; ship the previous app build (Play Console rollback); migrations are forward-only
  (the new document-state migration needs a compensating migration to revert).
- n8n smoke tests (`tests/smoke`) need a live n8n instance and safe credentials; none available here → NOT RUN.

## Measured fan-out scaling (`backend/scripts/bench_fanout.py`, simulated 0.05 s per call, 2026-10-10)
Real orchestration code, real gateway concurrency limiter, n8n-style waves; the provider is replaced by a sleep.
| Concurrency | Fan-out wall | In call-latencies | Speed-up vs 1 |
|---|---|---|---|
| 1 | 3.00 s | 60.0 | 1.00 |
| 2 | 1.79 s | 35.8 | 1.68 |
| 4 | 1.04 s | 20.8 | 2.89 |
| 8 | 0.74 s | 14.9 | 4.03 |
Reading: scaling is sub-linear (per-item bookkeeping and wave tails), and one specialist item can make more than one
model call (60 call-latencies for 51 items). This supports concurrency 4 over 2 *in principle*; real gains depend on
provider latency and the unverified rate/concurrency limits. It does not reproduce the reported ~35-minute run and
measures no real provider, queue delay, retry or rate-limit wait. Live stage timing needs the `stage_timing` log lines
from an approved synthetic run.

A second run at 0.02 s per call gave 1.49 s / 0.97 s / 0.61 s / 0.53 s for concurrency 1 / 2 / 4 / 8 (speed-up 1.0 / 1.5 / 2.5 / 2.8): with short calls the fixed per-item bookkeeping (about 10 ms per item) dominates, so the speed-up depends on how long a real call takes. Treat the speed-ups as indicative, single-run, one machine.

## Measured extraction timing (`backend/scripts/bench_extraction.py`, this machine, synthetic files, 2026-10-10)
PDF text layer: 1 page 1.9 ms, 10 pages 16.6 ms, 50 pages 47.0 ms (median of 5). Tesseract OCR, one rendered synthetic image
page: 402 ms (median of 3). So extraction is not the bottleneck for text PDFs; a 20-page scanned PDF would take on the order of
8 s of OCR on a comparable machine (extrapolation, not measured), and a Render free instance will be slower. Still unmeasured:
real provider latency, queue delay, retries, rate-limit waits, the ~35-minute run.
