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
- Rollback: Render redeploy previous image; Netlify publish previous deploy; migrations are forward-only
  (the new document-state migration needs a compensating migration to revert).
- n8n smoke tests (`tests/smoke`) need a live n8n instance and safe credentials; none available here → NOT RUN.
