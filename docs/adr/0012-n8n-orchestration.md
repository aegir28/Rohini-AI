# ADR 0012: n8n orchestrates the clinical pipeline; the backend and AI gateway do the work

Status: accepted (prototype, synthetic data only)

## Context
The native worker/engine (ADR 0008) sequences fixed nodes in Python. The product needs a dynamic set of
specialties, conditional branches, parallel fan-out/in and a visual, operable orchestrator. Boundary:
Frontend → FastAPI → n8n → (backend capability API) → AI Gateway → providers → Supabase.

## Decision
* **n8n sequences; the backend works.** n8n calls HMAC-signed endpoints under `/internal/orchestrator/v1`
  (begin, stage, plan, agent, finish, execution-fail). It receives only ids, statuses and counts. It holds no
  database login (the system path `app_system` stays in the backend, column-limited, active-run-only), no
  provider key and no case content. It cannot reach a provider: no provider node/URL exists in any workflow
  (guard + test). RLS is untouched: owners read their own `analysis_artifacts`; nothing is exposed to n8n.
* **Registry-driven.** Specialists/sub-specialists/capabilities are entries in `registry/agents.yaml` (v2) with
  triggers over deterministic case signals; no workflow or code names a specialty. The wire id is an open
  pattern, not a closed enum.
* **The stage graph is configuration** (`registry/workflows.yaml`, amended after review). A workflow is a list of
  stages: `kind` (single | fanout), `handler` (a backend capability), `critical`, optional `when` (a flag),
  declared `flags`, `depends_on`, and optional retry/timeout overrides. The backend creates a run's steps from
  the selected definition (`workflow_runs.definition`), `begin` returns stage descriptors, and the n8n master runs
  whatever it is given: `kind` picks the call pattern, `when` is evaluated against the flags seen so far (skip is
  preserved with the reason `condition_not_met`; the backend re-checks every skip and refuses a mismatch), and the
  stage's own retries/timeouts are applied. A fan-out stage has a generic protocol (plan items, run items), so a
  second fan-out stage is config. `case_analysis` has 14 stages today only because its config lists 14;
  `second_opinion` (a skeleton) has 6 on the same machinery. `run.v1` and the `workflow_steps` check were widened
  from "exactly 14" to "1..N, N <= 64" for this. Questions still precede the report in `case_analysis`.
* **Idempotency everywhere.** Run per (case, Idempotency-Key); stage and agent results are append-only
  artifacts per (run, kind, key); retries and resume return stored results (no recompute, no re-bill).
* **Honest failure.** A specialist that fails/times out/produces invalid or unsafe output is stored as
  `unavailable` and the run continues; a critical stage failure fails the run; nothing is fabricated.
* **Safety by construction.** Deterministic output lint, readability gate, evidence verification (removed
  claims never reach the report), cross-review that preserves disagreement (no voting), reviewer fallback.
* **The native engine stays** for non-clinical use; it is not extended for clinical orchestration.

* **Hardening and live validation (after the review).** Reviewer output is re-verified against what it cites; the
  patient report's reading level is a configured requirement (`needs_review` or fail, never a silent normal
  report); `data_mode=real_data` is structurally impossible unless a provider is *verified with evidence* and the
  whole configuration passes the privacy gate; the cumulative budget is reserved atomically in Postgres so it holds
  across backend processes. The workflows were then executed in a real n8n (docs/n8n.md, `backend/tests/smoke`).
  n8n remains the one orchestration platform; nothing here adds another.

## Accounting invariant (ledger integrity)
**A model call is a success only if its cost is durably recorded; otherwise its worst-case cost stays counted.**
* The usage sink FAILS CLOSED: a usage row that cannot be written raises `LedgerWriteError` (it used to be logged and
  swallowed, which let a paid call vanish from the cumulative budget). Transient database errors are retried
  (3 tries, short backoff); a permanent error or a call with no case context to record against is not retried.
* Writes are idempotent: each gateway candidate attempt has an `entry_key` (`<call id>:<candidate index>`, unique per
  call, stable across the sink's own retries) and the ledger has one row per key (`ON CONFLICT DO NOTHING`), so an
  UNCERTAIN write that is retried can never double-count.
* If a call that cost something (tokens spent, or a success) cannot be recorded, the gateway does NOT return its
  output: it raises `ledger_unavailable`, never tries another model for it (no second paid call), HOLDS the call's
  reservation (`ai_budget_hold`: it stops expiring and keeps counting, durably, until a person reconciles it) and
  refuses new reservations for a cooldown (30 s, per process). The reservation is the call's worst-case cost, so a
  hold can only over-count. A call that cost nothing (refused before the provider) keeps its original error.
* A reservation is released only after the usage row is durable (unchanged). If the process dies between the provider
  answer and the write, the reservation still counts until its ttl; that window (a crash at exactly that moment) is the
  one remaining way a paid call can age out of the budget view, and is bounded by the ttl (default 30 min).
* Retries above the gateway (n8n re-running a stage after `ledger_unavailable`) are new calls with new keys: the held
  cost of the first stays counted and the second is counted on its own, so the budget is never UNDER-counted; the
  provider may be paid twice, which is the price of not caching model output.
* Reconciling a hold (operator): find them with
  `select id, micro_usd, created_at from public.ai_budget_reservations where held;`, insert the missing
  `model_usage` row if the call's real cost is known (or accept the worst-case), then
  `select public.ai_budget_release('<id>');`.

## Phase 3A: the real-provider foundation (provider still NOT enabled)
Provider-independent hardening for the day a provider is verified; none of it enables one.
* **No relaxed privacy mode.** The `allow_unverified_synthetic` policy is gone. A provider other than the offline
  fake is usable only if the repository's `registry/models.yaml` holds its complete verification record
  (`privacy_status`, `retention_status`, `training_status`, `zdr_status`, `verification_source`, `verified_at`,
  `approval_reference`, `zero_retention: verified`). Startup refuses an unverified provider; the registry refuses to
  load an incomplete `verified`, an enabled model of an unverified provider, a priced model without source/date, a
  zero or non-USD price; the backend refuses a registry path redirected by environment; the gateway re-checks per call.
* **Ambiguous failures.** The adapter classifies failures as retryable (certainly unprocessed), ambiguous (may have
  been billed) or rejected. Ambiguous calls are never retried; their cost is recorded at the worst-case estimate.
  A reservation now covers every paid call of a candidate (schema re-asks included).
* **Adapter.** Usage only from the provider's own `usage` (absent = ambiguous, never fabricated), strict parsing,
  refusals are final, the key only over HTTPS (loopback for the local test server), fixed error codes only.
* **Verification without a provider.** A local wire-compatible server (`backend/tests/wire_provider.py`, scripted, no
  network, canary key) exercises the REAL adapter, gateway, ledger and budget over HTTP, including a live n8n run
  (`ADVISORAI_TEST_SMOKE_PROVIDER=wire`). It is labelled everywhere as NOT a real provider.

## Consequences / gaps
A genuinely new capability (a new kind of model step) still needs a handler in the backend; once it exists it is
usable in any workflow. n8n JSON is still not executed in this repo's CI (structure and contract tests only; `drive()` is a Python
reference of the master flow); it HAS been run live, locally, with the offline provider (`backend/tests/smoke`, opt-in). Second-opinion run lifecycle is designed (contracts, comparison builder,
prompt) but has no stage service/workflow yet. No OCR, no embeddings/RAG (stages say `skipped`). The person's
display name cannot be read on the system path, so known-identifier scrubbing is rule-based only.
