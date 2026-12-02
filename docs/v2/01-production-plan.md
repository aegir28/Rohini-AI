# Rohini AI 2.0 — Phase 1: product & architecture plan (proposal, not started)

Nothing here is implemented. It is the plan I will follow **after** you approve the prototype.

## 1. Architecture assessment

Keep: Next.js web, FastAPI, Supabase (RLS), Render, the single AI gateway, credit ledger, chat-limit logic, data-rights, audit, CI guards.
No second backend or auth system. The new UI is a re-skin plus a handful of additive contracts.

## 2. Data model changes (all additive, forward-only migrations, each with a rollback script and pgTAP tests)

| Change | Why |
|---|---|
| `consent_records(account_id, version, policy_version, scope, accepted_at)` | One-time versioned consent (4.4). App compares latest version; re-prompts only on a material bump. |
| `accounts.tutorial_completed_at` | Tutorial shown once, replayable (4.3). |
| Verify/enforce `cases.profile_id NOT NULL` + composite FK to the profile's owner; same on documents, reports, conversations | Profile isolation is server-enforced (4.2). Test: account A cannot read account B's or a sibling profile's rows. |
| Count of profiles ≤ 5 enforced by trigger (currently config `max_family_members=4` + owner) | Cap must not rely on one code path. |
| `analysis_events(job_id, seq, stage_code, at)` with **generic** stage codes (`received`…`ready`) | Patient-safe progress feed (Part 7). Internal stage names stay in a separate internal table. |
| Follow-up counter row per analysis, incremented in the same transaction as the question; new analysis ⇒ new row | 20-per-analysis (4.6). Existing per-case lock logic is reused. |
| `report_versions` snapshot table | Versioned, immutable report snapshots. |

## 3. API changes

* `GET /api/v1/analysis/{id}/progress` (poll, optionally SSE): returns `{stage_code, percent_from_events, state}` only.
* Remove or gate (flag) patient-facing endpoints/fields exposing perspectives, differences, specialist names/counts, run stages (conflict C2). Add contract tests asserting the response schema contains none of those keys and a bundle/sourcemap grep in CI.
* `POST /cases` takes `profile_id` and an `Idempotency-Key`; it atomically checks uploads, credit, creates the case and enqueues the job.
* `POST /consent`, `POST /onboarding/tutorial-complete`.
* Google-only: disable email/password sign-up in Supabase Auth config; remove `login`/`signup`/`reset-password` routes behind a flag, with a migration note for existing password users.

## 4. Workstreams and dependency graph

```
A Audit fixes & verification (model id, provider terms, auth config)
 └─► B Data model + RLS + tests ─► C API contracts ─┬─► E Web UI (promote prototype tokens/components)
                                                    ├─► F Progress feed + job resume ─► E
                                                    ├─► G Follow-up engine (retrieval, 20-q) ─► E
                                                    └─► H Credits/Play Billing reconciliation
D Design system (tokens from prototype) ─► E ─► I Native Compose app (consumes C)
J Evaluation bench (gates every AI change) ─► release
K Security/privacy review + pentest ─► release   L Clinical safety review ─► release
```

## 5. Agent hierarchy for production work

Claude Code supports sub-agents here. I will use: Chief Orchestrator (me) → domain leads (product, UI/UX, clinical AI, backend/Supabase, Android, security, eval, release) → implementation agents, each with a stated file-ownership list so two agents never edit the same file; independent reviewers (architecture, security, clinical safety, UI consistency, code quality, regression) run on separate worktrees. Agents may not deploy, touch secrets, apply cloud migrations or run destructive SQL; those stay with you.

## 6. Android

New Kotlin + Jetpack Compose app (Material 3 base, Rohini tokens), Navigation, ViewModel/StateFlow, repository layer, WorkManager for resumable job polling, `ActivityResultContracts` file picker + CameraX, haptics, Play Billing with server-side token verification (existing `credits/google_play.py`). Keep the Capacitor app until the Compose app reaches parity. No second backend.

## 7. AI pipeline

Do not start until the owner confirms: (1) the real model identifier and modality support, checked against the provider's current documentation and a live call; (2) provider data terms. The existing gateway, structured output + retry, and synthetic-only gates stay. Adaptive routing and the pass-A / challenger / pass-B review map onto the existing 15 orchestration stages; no majority voting; disagreements are preserved. Token/cost/latency/concurrency/timeouts stay bounded in the gateway.

## 8. Sequence after approval

1. Auth/consent/tutorial/profile enforcement (B, C) — smallest, highest-risk-reduction.
2. Design tokens + shell + onboarding + profile picker (E).
3. Chat-first case creation + progress feed + job resume (C, F, E).
4. Report redesign, with leak removal (C2).
5. Follow-up engine upgrade + eval conversations (G, J).
6. Credits/Play (H); Compose app (I) in parallel from step 3.
7. QA, security, clinical review, release docs. Deploy only on your say-so.
