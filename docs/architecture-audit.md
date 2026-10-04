# Architecture audit (Stage 1) and what changed

Audited the whole repository before changing it. Findings → decision.

1. **Workflow orchestration**: native Python engine, fixed linear nodes, none clinical. → n8n orchestrates (ADR 0012); engine kept.
2. **Agent model**: 5 specialists hard-coded in a closed `Literal` on both wire sides, `REQUIRED_SPECIALTIES`, placeholder prompts. → registry v2, open id pattern, shared prompt + focus, hierarchy, triggers.
3. **Routing**: rule/LLM strategy interfaces only. → `RegistryRuleStrategy` over `signals.yaml`, content-free trace.
4. **AI gateway**: solid (de-id, residual-PII block, retries, schema validation, usage ledger) but single route and per-run budget only. → task→chain fallback, privacy gate, cumulative INR budget guard.
5. **Cost control**: per-run USD cap. → ledger-backed reservation, alerts, unpriced models refused.
6. **Privacy/retention**: undocumented. → provider states, `docs/provider-research.md`; no provider verified.
7. **DB boundary**: RLS, `app_backend`/`app_system` split, append-only audit: **kept unchanged**; added column-limited active-run reads and append-only `analysis_artifacts`.
8. **Document intelligence**: text extraction + provenance check existed, unwired. → wired into stages 2–4; OCR still absent.
9. **Evidence**: contracts + keyword retriever, no verification. → deterministic claim verification, removal of unsupported claims.
10. **Cross-review/synthesis**: schemas only. → deterministic cross-review (no vote), reviewer with preservation + fallback.
11. **Medication safety**: absent. → `medication_review.v1` + validator, never an instruction.
12. **Output safety**: none. → lint (stop/start/dose/"doctor is wrong"/certainty/invented citations), readability gate, report lint.
13. **Report/questions/comparison**: wire contracts, no producer. → producers + floor questions; comparison builder (no winner).
14. **Reliability**: idempotent runs/stages/agents, retries, timeouts, cancel, resume, crash recovery. 
15. **Observability**: usage rows carry run/case/node/purpose/cost; prompt ids are hashes; no raw prompts stored.
16. **Security**: HMAC both ways with skew window; no keys in n8n; guards for n8n files.
17. **Frontend**: mock↔HTTP; not yet wired to artifacts/report read API (gap).
18. **CI**: backend path trigger for `n8n/`; repo guard for n8n.
19. **Already correct and preserved**: naming, RLS, signed URLs, synthetic-only controls, audit log, strict wire models.

## Follow-up after the architecture review (PR #15)
The review found three medium gaps against "configuration-driven and extensible", now fixed:
1. **The 14 stages were fixed in Python** (`stages.py`, a handler table, step rows). → `registry/workflows.yaml`
   defines workflows as stage graphs (kind, handler, critical, `when`, flags, dependencies, retry/timeout, params);
   the backend creates steps from the selected definition; `run.v1` and the DB check accept 1..N (N <= 64).
2. **The n8n master special-cased the fan-out stage by name.** → the master reads `kind` from the descriptors the
   backend returns; the fan-out protocol is generic (plan items / run item). A test forbids any stage, specialty,
   flag or handler name in the n8n JSON.
3. **n8n did not branch on conditions.** → stages declare flags, later stages say `when`; n8n evaluates and skips
   (reason preserved), the backend re-checks every skip. Real uses: `vision_ocr` when `needs_ocr`,
   `cross_review` when `enough_specialists`. A second workflow (`second_opinion`, skeleton) runs on the same
   machinery and the same n8n master.

Still hard-coded, deliberately: the *handlers* (capabilities) are Python; the patient-facing progress grouping in the
frontend maps step numbers 1..14 to five groups (steps of other workflows outside 1..14 are not grouped; groups
with no steps are hidden); the native engine (ADR 0008) still has its own 14-step rule.

## Hardening after PR #15, and the first LIVE n8n run
The four remaining quality gaps from the review are closed, then the workflows were run in a real n8n:
4. **Reviewer text was only checked for valid citations.** → every reviewer item is re-verified against what it
   cites (`review.verify_items`, same deterministic floor as evidence verification): a number the cited record
   does not contain, text that shares too little with the cited claims/facts/cross-review rows, or an affirmative
   record turned negative is removed (counted by reason, never repaired). Tests: `test_reviewer_reverification.py`.
5. **Reading level was reported, not enforced.** → `registry/orchestration.yaml: reading` (overall and per-section
   Flesch-Kincaid limits, `when_unmet`). After one simplification pass (a rewrite is kept per item only if it adds
   no number and no negation) a report still above the limit is marked `review_status: needs_review` with reasons
   and a plain note, the stage is `unavailable` and the run `partial`; with `when_unmet: fail` the stage fails safely
   and only a `report_draft` artifact (never served as the report) is kept. Content is never changed to win a
   score. Tests: `test_reading_level_enforcement.py`. Bare terms (a medicine name) are not scored as sentences.
6. **The privacy policy was a setting, not a structure.** → `data_mode=real_data` exists only as a fail-closed value
   (`app/ai/privacy_gate.py`): it needs `require_verified`, a provider whose retention status is strictly `verified`
   in `registry/models.yaml` (which now requires a source, a check date and an `approval_reference`, or the registry
   will not load), enabled and priced models for every task with only verified providers in every chain, the budget
   guard and its ledger. The offline fake is never a real-data provider. It is enforced in `Settings`, in
   `build_gateway` and per call in the gateway; the database lock (ADR 0004) is unchanged. No provider is verified.
   Tests: `test_privacy_gate.py` (each unsafe combination closes the gate).
7. **Budget reservations were per process.** → `public.ai_budget_reserve/release` (migration `20261009000001`):
   one advisory-locked, atomic check-and-insert across every backend process, with a ttl so a dead worker cannot lock
   the budget; the system role can only EXECUTE them. The gateway releases a reservation after the usage row is
   written. Unpriced models are still refused; 50/80/95 % alerts unchanged. Tests: `test_budget_reservation.py`
   (integration, 4 separate pools, exactly the budget's worth granted), pgTAP `07`.

**Live n8n smoke test** (`backend/tests/smoke/`, `docs/n8n.md`): the five workflows were imported, published and run
in n8n 2.35.7 against the real backend, PostgreSQL (real roles, RLS), AI Gateway and ledger with the offline fake
provider. It found one real defect that no offline test could: specialist model calls were **not recorded in the
usage ledger** (`node` was `agent:<id>`, which the `model_usage_node_check` pattern rejects; the sink logs and
continues, so the budget silently under-counted). Fixed (`agent.<id>`), with a test that checks every ledger
node/purpose against the migration's own patterns. Everything else behaved as designed; see `docs/n8n.md`.

**Ledger integrity (follow-up).** A ledger write failure is no longer logged-and-swallowed: the call fails closed
(`ledger_unavailable`), its reservation is held durably and new reservations pause (ADR 0012, "Accounting
invariant"; migration `20261010000001`; `test_ledger_fail_closed.py`, integration and live tests).

**Phase 3A foundation (provider still NOT enabled).** Removed the relaxed `allow_unverified_synthetic` privacy mode;
complete verification and pricing records are required before a provider can load; ambiguous provider failures are
never retried and are paid for at the worst-case estimate; reservations cover schema re-asks; the OpenAI adapter was
hardened and exercised against a local wire-compatible server (ADR 0012, docs/provider-research.md).

Remaining gaps: a process that dies between a provider answer and its ledger write is covered only by the
reservation ttl; the smoke test covers n8n 2.35.7 with the fake provider only
(no real provider call has ever been made, zero retention is unverified for every provider); no OCR, embeddings/RAG;
the second-opinion comparison is not built; the frontend is not wired to the report endpoints (it does show a
`needs_review` banner when given one); clinical prompts are unreviewed.
