# Risk register and decisions needing your approval

## Decisions needed

| # | Decision | My recommendation | Why it matters |
|---|---|---|---|
| D1 | **Report PDF/link sharing.** An earlier owner rule removed report file export (`report-web-only.test.ts`). 2.0 lists PDF preview and sharing. | Keep export off until the privacy gates pass; ship the *doctor brief* as an in-app view and a short-lived revocable link first. | Files escape access control. |
| D2 | **Specialist plan.** Today every enabled specialist runs on every case (owner's 2026-10-11 rule); 2.0 asks for adaptive routing. | Adaptive routing with a hard cap, validated on the eval bench against the all-enabled baseline before switching. | Cost/latency, and a quality claim we can't yet measure. |
| D3 | **Remove email/password auth** (routes exist today). Existing password users? | Remove after confirming no real users depend on it (synthetic-only today). | Google-only is a stated requirement. |
| D4 | **Replace "Quiet Clinic" with "Royal clinical technology"** across web, including the landing page. Prototype keeps the old rule that clinical colours are never red/green and never carry meaning alone. | Approve the prototype palette; keep dark as default, light fully supported. | Visual identity change on every screen. |
| D5 | **Android**: new Compose app alongside Capacitor, sunset Capacitor at parity. | Yes. | Large piece of work; avoids a flag-day. |
| D6 | **Credits**: one credit per accepted analysis, returned if processing fails, retry after failure charges once. Free report is per account. Re-analysis (new records added) costs a new credit and gets a new 20 questions. | As stated. | Prototype implements exactly this. |
| D7 | **Model**: `gpt-6-luna` was supplied by the owner and is **unverified** against provider docs from this repo. | Verify id, modalities, structured output and data terms before any "GPT-6 in production" claim. Don't substitute. | Part 10.1. |
| D8 | Hindi and other languages: scope and clinical translation review. | Defer until English flow is approved. | Medical translation risk. |

## Assumptions I made (change any of them)

* Tutorial and consent are stored per account and survive sign-out/in.
* Profile switch is per session; the picker shows after every sign-in.
* A user can attach up to 10 files per case (prototype value).
* Question allowance is counted when the question is sent, even if the answer later fails to render; a failed answer should be re-issued without charging (to be handled server-side).

## Risk register

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| R1 | Internal architecture leaks via API/JSON/bundles/errors | High today (C2) | High | Contract tests + bundle/sourcemap grep in CI; remove endpoints; strip log fields | Security |
| R2 | Cross-profile or cross-account data exposure | Medium | Critical | NOT NULL profile FK, composite FKs, RLS, pgTAP tests, API ownership checks, E2E test | Backend |
| R3 | Unsafe medical output (overconfident, diagnosis-like, missed urgency) | Medium | Critical | Safety gate, urgent-care escalation, claim labelling, clinician review, eval bench | Clinical |
| R4 | Same-model "agents" share blind spots; agreement mistaken for correctness | High | High | Preserve disagreement; no voting; hidden holdout; clinician-reviewed set | Clinical AI |
| R5 | Claiming accuracy we cannot support | Medium | High | No percentage claims; report recall/precision/unsupported-claim rates with confidence intervals only | Eval |
| R6 | Provider terms/retention incompatible with real patient data | High | Critical | Keep synthetic-only until legal review | Compliance |
| R7 | Fake or stalled progress erodes trust | Medium | Medium | Progress only from persisted events; stall/resume states (prototyped) | Backend |
| R8 | Double-charging or lost credits (retries, webhooks, Play) | Medium | High | Idempotency keys, ledger uniqueness, server-side purchase verification, reconciliation job | Payments |
| R9 | Follow-up counter manipulated from the client | Low | Medium | Server increments in the same transaction; client display only | Backend |
| R10 | Prompt injection through uploaded documents | Medium | High | Treat document text as data, schema-constrained outputs, eval cases | Security |
| R11 | Accessibility regressions from motion-heavy design | Medium | Medium | Reduced-motion honoured; urgent warnings never animated away; audit before release | UI/UX |
| R12 | Capacitor→Compose migration drag | Medium | Medium | Parallel app, shared API contracts | Android |

## Verification status of this deliverable

* Prototype: TypeScript and ESLint clean; scripted browser journeys passed (see `02-prototype-guide.md`).
* Existing frontend suite: 127 files, 1215 tests passed (`npx vitest run`) with the prototype added.
* Not run: backend tests, pgTAP, any live service. No deploy, migration, secret change or provider call was made.
