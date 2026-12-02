# Rohini AI 2.0 — Phase 0: Repository audit

Branch audited: `claude/determined-lovelace-hhi45s` (== `develop` @ `77be281`). Evidence is from reading the repo,
not from the brief. Nothing here was run against production, Supabase cloud, Render or any AI provider.

## 1. What exists

| Area | Finding |
|---|---|
| Web | Next.js 15.5 / React 19 / Tailwind 4 / zod / framer-motion / echarts. ~45 routes (`frontend/src/app`). Runs on **mock data by default**; `NEXT_PUBLIC_API_MODE=http` switches to the real backend. Non-production deploys are forced to mock (`lib/environment.ts`). |
| Backend | FastAPI (Py 3.12), `backend/app`: ai gateway, docintel, orchestration (15 stages), casemodel, chat (follow-up), credits (Razorpay + Google Play verification), audit, safety, storage, push, reminders, workflow engine. |
| Database | Supabase Postgres, **62 migrations**, RLS + owner columns + composite FKs, pgTAP tests. |
| AI | One gateway; provider `openai`, all roles set to `gpt-6-luna` in `render.yaml` via `LLM_MODEL_*`, Chat Completions path. Registry of **51 specialist definitions** (`registry/agents.yaml`, 1184 lines). Default plan runs *all enabled* specialists; `routed` plan exists behind an env switch. |
| Evals | `evals/` harness, 20 synthetic cases, gates; not in CI; no model calls. |
| Payments | Razorpay (web) and Google Play verification code exist. Packs live in the DB: Single ₹99 / Family ₹499 / Care ₹1,399; product ids `rohini_single/family/care` already match this brief. |
| Android | `mobile/`: **Capacitor 7** wrapper around a static export of the web app. No Kotlin/Compose. |
| Deploy | `render.yaml` (free plan, docker, autoDeploy off). Cloud DB changes only via a manual workflow. |
| Governance | `ADVISORAI_DATA_MODE=synthetic_only`, `OPENAI_SYNTHETIC_ONLY=true`. OpenAI is recorded as *not* zero-retention. Release gates under `company/launch/gates`. |

## 2. What already matches the 2.0 brief (retain)

* **Five profiles total**: `max_family_members=4` besides the owner (`core/config.py`). Needs verification that every case/document is bound to a profile server-side (`services/people.py`, ADR / `docs/family-and-chat.md`).
* **Follow-up allowance of 20 per case**: `chat_messages_per_case=20`, count appended under a per-case lock, server-side (`chat/service.py`). Matches Part 4.6; needs a check that a *re-analysis* gets a new allowance.
* **Google sign-in via Supabase Auth** is wired (ADR 0009).
* **Credit packs & Play product ids** match.
* Server-side ownership, RLS, audit log, rate limits, idempotency-style job queue, kill switches, data-rights (export/delete) migration.
* Chat-first case creation already exists in concept (`components/chat`, `cases/new`).

## 3. What conflicts with the 2.0 brief

| # | Conflict | Evidence | Proposed resolution |
|---|---|---|---|
| C1 | **Email/password auth still present** | routes `(public)/login`, `signup`, `reset-password`; `features/auth/credentials.ts` | Remove in production phase behind a flag; Google-only. |
| C2 | **Internal architecture is patient-visible** | routes `analysis/perspectives`, `analysis/differences`; components `perspective-card`, `disagreement-matrix`, `run-progress`, `trace-drawer`; strings mentioning specialists | Replace with outcome-only views; strip from API responses (contract change). **Largest production refactor.** |
| C3 | **Visual identity**: current "Quiet Clinic" is warm paper + ink-teal, "no gradients" | `docs/design-direction.md`, `globals.css` | New "Royal clinical technology" tokens (dark emerald/gold/teal). Existing semantic-colour rules (meaning never by colour alone; not red/green) are worth keeping. |
| C4 | **No PDF/file export** was a prior owner rule (PR #63; `report-web-only.test.ts`) | `PROGRESS.md` | 2.0 asks for PDF preview/sharing. **Decision needed.** Prototype shows a *preview only*. |
| C5 | **Per-case consent** | confirm in `cases/new` flow and `services/people.py` | One-time versioned consent at onboarding. Needs a consent-record table + version check. |
| C6 | **Interim reviewer not on a pass A / challenger / pass B structure** | `orchestration` 15 stages | Map to the 12-step hierarchy in Phase 1 plan; do not rewrite. |
| C7 | **Specialist plan**: default runs all enabled specialists on every case (owner's 2026-10-11 rule) vs 2.0 "adaptive, not all 51" | `PROGRESS.md` | Needs explicit owner decision; cost/latency impact. |
| C8 | **Model claim**: `gpt-6-luna` id was *supplied by owner, not verified from provider docs*; chat-completions path "verified for the project key" | `PROGRESS.md`, `render.yaml` | Verify against the provider before any "GPT-6 in production" claim. Not substituted. |
| C9 | **Native Android** | `mobile/` is Capacitor | Separate Kotlin/Compose app consuming the same `/api/v1`; Capacitor kept until parity. |
| C10 | **Repo name drift**: backend env prefix `ADVISORAI_*`, Render service `advisorai-backend` | `render.yaml` | Cosmetic; leave. |

## 4. Incomplete / unverified

* Evals not in CI; no clinician-reviewed holdout. **No accuracy claim is supportable** (matches Part 11).
* Real-patient processing blocked by the synthetic-only gates (legal/provider terms). Preserved.
* Payment `ADVISORAI_PAYMENTS_ENABLED=false`; Play Billing server validation code exists but is unproven live.
* Tests were not run in this audit (deps were installing); results to be recorded in the Phase 3 test report.

## 5. Retain / redesign / replace

* **Retain**: backend, DB schema + RLS, gateway, credits ledger, chat limit logic, data-rights, audit, CI guards.
* **Redesign**: all patient UI (tokens, navigation, report, processing, profile picker), tutorial, consent, settings.
* **Replace**: email/password auth routes; internal-workflow patient pages (C2); Capacitor shell (long term).
* **Add**: consent-record table, tutorial-completed flag, patient-safe progress event feed (stage names generic), profile↔case enforcement tests.

## 6. How the prototype is built (Phase 2 decision)

* **In the existing Next app** at `/design-preview` (isolated route group, its own CSS scope and tokens, no imports from the production app's providers, `noindex`). Reasoning: zero new tooling, same deploy, and design tokens/components can be promoted into production after approval. A separate app was rejected: it would duplicate build/CI.
* All data is local mock state in `localStorage` key `rohini-preview-v1`; **no network calls**, no Supabase, no AI, no payments.
* Every simulated behaviour is labelled in-UI ("Simulated").
* Multi-agent orchestration: the prototype is one tightly coupled state machine, so parallel agents would create merge conflicts for little gain; it is built by the Chief Orchestrator alone and independently reviewed. The agent hierarchy is applied from Phase 5 (see `01-production-plan.md`).
