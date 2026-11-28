# Go-live runbook: from synthetic-only to real data (CEO/CTO, 2026-11-28)

Real data is held back by SIX independent locks. They are meant to be opened one by one with evidence. Opening a lock without its evidence is not a shortcut we take: each lock protects real patients' records.

## The locks (what the code checks)
| # | Lock | Where | What opens it |
| --- | --- | --- | --- |
| 1 | Release gate | `registry/release_gates.yaml`, `backend/app/core/release_gate.py` | All 20 gates `PASS_WITH_EVIDENCE` with a non-empty evidence reference, and `owner_approval.approved: true` with a named approver and a date. Changed only in a reviewed change. |
| 2 | Provider privacy gate | `registry/models.yaml`, `backend/app/ai/privacy_gate.py` | The active provider is strictly verified: `privacy_status: verified`, `retention_status: zero_retention_verified`, `training_status: no_training_verified`, `zdr_status: approved`, an official https `verification_source`, `verified_at`, `approval_reference`; every task's candidate model verified, enabled and priced (official `pricing_source`, `pricing.verified_at`, price > 0); AI total budget > 0 (`ADVISORAI_AI_TOTAL_BUDGET_INR`); `ADVISORAI_SYSTEM_DATABASE_URL` set. |
| 3 | Server data mode | `ADVISORAI_DATA_MODE` (render.yaml: `synthetic_only`) | Set to `real_data`. The app REFUSES TO START unless locks 1 and 2 are open. Also remove the synthetic opt-ins (`ADVISORAI_OPENAI_SYNTHETIC_ONLY`, `ADVISORAI_GEMINI_SYNTHETIC_ONLY`). |
| 4 | Database | `patients_synthetic_only_until_unlocked` and `cases_synthetic_only_until_unlocked` (`CHECK (is_synthetic)`) | A deliberate migration plus an ADR (ADR 0004 decision 6), and code that writes `is_synthetic=false` in real mode. A flag cannot do it. |
| 5 | Photos | `backend/app/ai/gateway.py` (`images_need_synthetic_data`) | In real mode photos are refused. They need a scrubbing path first (on-device redaction v1 or a server step) and the `modality_validation` gate. |
| 6 | The app | test-version notice, "fictional records only" wording, draft legal text | A new build with the production consent and notice, counsel-approved legal pages, and the Play listing and Data safety answers matching. |

## Step by step

### A. Close the evidence (outside the code; this is the long part)
1. Engage counsel; counsel reviews the brief and the pack in `company/launch/gates/` (gates: legal_regulatory_review, consent_and_notice, retention_deletion_backup, hosting_subprocessor_terms).
2. Get the AI provider's written zero-data-retention approval and the official endpoint-eligibility and limits records (gates: openai_zdr_approved, provider_endpoints_eligible, provider_limits_verified). Use `company/launch/gates/zdr-request-pack.md`. File the replies OUTSIDE git.
3. Appoint a registered doctor as clinical lead; recruit 3+ reviewing doctors; run the validation protocol (gates: clinical_validation, registered_clinician_oversight, modality_validation).
4. Security: reviewer signs the scan report; container scan; external pentest (gates: dependency_secret_scans, independent_security_test).
5. Operations: paid Supabase and Render, backups on, rehearsal done on a non-production setup, log review done (gates: incident_backup_rollback_rehearsed, sensitive_log_review_hosting, retention_deletion_backup).
6. Data rights flows tested on a real phone (gate: data_rights_workflows). Photo scrubbing built or photos stay off (modality).

### B. Build a SEPARATE production environment (do NOT flip the current one)
7. The current Supabase project and Render service hold synthetic test data and `is_synthetic=true` rows. Keep them as STAGING (this also closes `preview_backend_isolation`). Create NEW production resources: a paid Supabase project (region decided with counsel), a paid Render service, new secrets, new Google OAuth redirect entries, a separate Firebase/FCM config if used.
8. Apply ALL migrations to production in order (backup first), including the unlock migration from step 10. Set `app_backend` and `app_system` passwords by hand as documented in `docs/deployment.md`.

### C. Code and registry changes (bots prepare, you review; nothing merges to develop until evidence exists)
9. Registry `registry/models.yaml`: fill the verification record for the provider from the evidence (steps A2), only with real values.
10. Unlock change: new ADR (0016: lifting the synthetic-only constraint), a migration that drops the two `CHECK (is_synthetic)` constraints (rollback tested), code that sets `is_synthetic=false` when `data_mode=real_data`, tests proving synthetic mode still refuses real flags.
11. App change: production consent and privacy notice (counsel-approved text, `company/launch/gates/consent-and-notice-draft.md`), remove the "test version / fictional records only" notice and banner for production builds via one switch, final legal pages with real address, support email and grievance officer, Play listing and Data safety matching.
12. `registry/release_gates.yaml`: edit each gate to `PASS_WITH_EVIDENCE` with the evidence reference and set `owner_approval` (approver name, date) in ONE reviewed pull request. Bots do not do this without evidence.

### D. Turn it on in production, safely
13. Production env vars: `ADVISORAI_ENVIRONMENT=production`, `ADVISORAI_DATA_MODE=real_data`, provider and models, budget caps (`ADVISORAI_AI_TOTAL_BUDGET_INR`, per-user share), `ADVISORAI_INVITE_ONLY=true` with your invite list, `ADVISORAI_NEW_CASES_ENABLED=true`, alert webhook, error tracker if approved. Deploy. If locks 1 or 2 are not open, the app will not start: that is the safety working.
14. Smoke test with your own test accounts and one consented test patient: sign-in, upload typed text and a PDF, report, urgent-help, data export, delete, kill switch pause and resume, backup restore on a copy.
15. Closed rollout: invite-only to clinic partners and their patients; photos OFF unless step A6 photo scrubbing is done. Watch errors, AI spend, safety reports daily for 2 weeks.
16. Play: build the production app (version bump, no test notice), upload to production as a STAGED rollout (5%, India), widen only after 48 clean hours.
17. Only then announce publicly.

### E. If something goes wrong
- Pause new cases: `ADVISORAI_NEW_CASES_ENABLED=false` (users keep read access). Halt the Play rollout. Do NOT set the data mode back to synthetic while real rows exist. Follow the incident runbook (`company/launch/gates/incident-backup-rollback-runbook.md`) and counsel's breach decision tree.

## What I can prepare now (inert until evidence exists)
The unlock ADR, migration and code (step 10), the one-switch production build of the app (step 11), and the registry-change pull request template (step 12). None of these opens a lock by itself.
