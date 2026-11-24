# Launch-readiness QA audit (2026-11-24)

Branch `claude/relaxed-gauss-mb0xu4`. Static review of code and docs plus the local checks listed in section 1. No live system, phone,
Play Console or network service was touched. Everything marked "cannot verify" in section 5 is genuinely unproven, not assumed fine.

Priority rule used (matches `company/launch/launch-readiness.md`): **P0** blocks any release to people outside the team (closed test
included); **P1** fix before the closed test ends / before any real data; **P2** after launch, with an owner. Effort: S under 1 day,
M 1 to 3 days, L over 3 days or needs an outside party.

## 1. What was run

| Check | Result |
| --- | --- |
| `python scripts/repo_guards.py` | ok (naming, secrets, ai-boundary, cloud-deploy, db-backup, n8n) |
| Frontend `tsc --noEmit`, `eslint .` | clean |
| Frontend `vitest run` | 118 files, 1153 tests, all pass |
| Backend `ruff check` | clean |
| Backend `mypy app` (local Python 3.13; CI uses 3.12) | 31 errors, all `var-annotated` in 9 files (`metrics/admin.py` 18). Probably environment drift, not verified against the locked CI env (P2-1) |
| Backend unit subset (24 files: auth, errors, rate limits, credits, Google Play, account deletion, share, privacy gate/bypass, release gate, safety, logging, CORS, validate, push, config) | 437 passed |
| `tests/contract`, `tests/unit/casemodel` | pass |
| `test_evaluation_gates_and_new_metrics.py::test_the_current_pipeline_passes_its_own_gates` | **FAILS**: `routing_precision: 0.956 is below the floor 0.97`. Already documented in `company/engineering-notes.md` section 2 as pre-existing under the `policy` plan; it is a red test in the suite (P2-2) |
| Full backend unit suite (187 files) | NOT completed: about 14 percent in 15 minutes, aborted. Treat the rest as unrun |
| Integration tests, pgTAP, Android build, `npm run check` in `mobile/` | not run (no database, no Android SDK, `mobile/node_modules` absent) |

Good news worth keeping: logging discipline is real (`core/logging.py` `exception_summary`, 422 drops `input`, `core/errors.py:98-108`), JWT
verification is strict (asymmetric only, aud/iss/exp required, `auth/verifier.py:16-73`), server-side upload validation uses magic bytes and a
pixel cap (`docintel/validate.py`), the Hindi catalogue is test-enforced for key parity and placeholders, contrast on the design tokens passes
WCAG AA (light muted text 5.4:1 on canvas, dark 6.9:1 on card; computed from `globals.css:121-200`), and the CSP and no-cleartext settings are in place.

## 2. Defect list

### P0: blocks launch (6)

**P0-1. Nothing in the production app tells people to use fictional records only, and nothing stops real ones.**
Evidence: `registry/release_gates.yaml` (every gate not `PASS_WITH_EVIDENCE`, `owner_approval.approved: false`); `render.yaml` comment "OpenAI is NOT
zero-retention for this account". The only "fictional / should never receive real medical information" text is prototype-only
(`frontend/src/components/chat/case-conversation.tsx:306`, `frontend/src/app/(app)/cases/[caseId]/upload/page.tsx:110`) and is not shown in HTTP mode.
The consent text (`frontend/src/i18n/profile-text.ts:27`) says nothing about sample data. `docs/security.md` claims "the UI says Demo / Prototype - do not
upload real medical information": that is false for the shipped app. `ADVISORAI_DATA_MODE=synthetic_only` is a config flag; the `is_synthetic` DB
constraint (`supabase/migrations/20261003000003_cases_documents.sql:20-25`) only checks a column that defaults to true. Nothing inspects content. The Play
listing opens with a "test version" notice, but that is a store text, not a control. Any tester can upload a real report and it goes to a non-ZDR provider.
Fix: a mandatory first-run screen and a persistent banner on upload/new case (EN and HI) saying fictional records only; add the same sentence to the consent
text; restrict the closed test to an invited tester list (backend allowlist or Supabase signup restriction) until the gates close; add a server switch that
refuses new cases when off (also the kill switch the launch plan item 6 asks for). Effort: M.

**P0-2. No public privacy policy URL or account-deletion URL, and the in-app legal pages are placeholders.**
Evidence: `docs/production-readiness/08-environment-and-version-audit.md` says the website host is gone; `docs/launch/play-store-listing.md` still has
`[OWNER: privacy policy URL]` and `[OWNER: support email]`; `frontend/src/content/public-pages.ts` privacy page "is not yet a final legal privacy notice"
(line 112), "Terms of use (draft) ... will be replaced before any public launch" (line 137), `Data fiduciary name and grievance officer: Not yet provided`
(line 127), `Support email: Not yet provided` (line 190). The privacy text points to "the Privacy Policy" which does not exist anywhere readable. `docs/legal/*.md` carry 18
unresolved `[TO CONFIRM]`/`[LAWYER REVIEW]` marks. There is no public deletion page in the frontend (`find app -name page.tsx`: none; `docs/legal/account-deletion.md` is markdown only).
Play rejects an app without a reachable privacy policy and a web deletion link; DPDP needs a named fiduciary and grievance contact.
Fix: counsel-approved text, hosted on any static host; put the two URLs and a real support email in the listing, the app's About page and `public-pages.ts`. Effort: L (counsel), S for hosting.

**P0-3. Play Data safety / content rating / security docs contradict the shipped manifest.**
Evidence: `mobile/android/app/src/main/AndroidManifest.xml:56-61` declares `BILLING`, `POST_NOTIFICATIONS`, `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`; Firebase Messaging is
a dependency (`build.gradle`). But `docs/launch/play-data-safety.md:10,46-47` says INTERNET only, "No location", Financial info none, Device IDs not collected;
`docs/launch/play-content-rating.md:16-17` says no location sharing and no purchases; `docs/security-app.md` permissions table lists INTERNET only; `docs/app-test-checklist.md` section 7
tells the tester to expect INTERNET only. The location feature is real (`frontend/src/components/nearby/nearby-care.tsx:173-180`, sent to `GET /partners/nearby`). A form that
disagrees with the binary is a policy violation and an account-level risk.
Fix: decide per feature (location, push, billing). Either remove the permission from the closed-test build or declare it (Location approximate/precise, Device IDs for FCM, Purchase history). Update the four docs and the checklist. Effort: S.

**P0-4. Account deletion is unproven end to end.**
Evidence: `docs/account-deletion-plan.md` "Not proven ... not run against a database"; `docs/app-release-checklist.md` A2 and `docs/app-test-checklist.md` section 6 still open. Play makes in-app deletion plus a web path mandatory.
The client also leaves data behind: see P1-7. Fix: apply `20261102000001_account_deletion.sql` on a throwaway project, run the dry-run SQL, delete a test account with files, confirm the `data.deletion` audit row and that nothing orphaned (clinic sends, partner leads, share links, push tokens, reminders are not named in the plan). Effort: M.

**P0-5. No real-phone run of the release build, sign-in, billing or push has ever happened.**
Evidence: `docs/app-test-checklist.md` ("Nothing below was run on a phone by me"), `docs/launch/google-play-billing.md` ("The Android code was not compiled or run"), `docs/app-release-checklist.md` section D.
`launch-readiness.md` L1 gate requires "Google sign-in and Play billing proven on a real phone". R8-shrunk release builds fail in ways debug builds do not. Fix: run section 1 to 7 of the checklist on at least one low-end Android (2 GB RAM, Android 9/10) and one current phone. Effort: M.

**P0-6. Release metadata is stale and inconsistent, so the next upload will be wrong.**
Evidence: `mobile/android/variables.gradle` is versionCode 15 / 1.0.8; `docs/launch/play-console-checklist.md:17` says versionCode 3 / 1.0.2; the listing "What's new for 1.0.2" promises "Save as PDF now opens inside the app" (`play-store-listing.md:40`) while the 1.0.6 notes (`mobile/RELEASE.md`) say PDF/Download was removed, yet `app/(app)/cases/[caseId]/print/page.tsx` and `MainActivity.java:43` still implement print; `docs/app-release-checklist.md` says "Play Billing: not implemented" and "Financial features: none" while `PlayBilling.java` and the BILLING permission ship; `README.md:13-17` says "There is no AI, OCR, model call". The listing must describe the binary that is uploaded.
Fix: one source of truth for the release (version, what is on or off, what's new). Decide whether PDF save exists and align code, listing and notes. Effort: S.

### P1: fix before the closed test ends / before real data (13)

**P1-1. Rate limits are keyed on the whole `Authorization` header and on a spoofable `X-Forwarded-For`.**
`backend/app/core/ratelimit.py:100-103`: caller = SHA-256 of the bearer string, else the first `X-Forwarded-For` entry (client-controlled; Render appends the real address at the end).
Every sign-in or refresh mints a new token and therefore a fresh bucket, so the per-minute and the daily caps (40 analyses, 300 uploads, 400 chats per day, lines 53-57) reset on each sign-in. Unauthenticated limits (auth failures, share links, feedback) are bypassed by rotating the header. State is in memory, per instance, lost on restart.
Fix: key on the verified `sub` (decode after the auth dependency or in the middleware using the verifier), use the right-most untrusted XFF hop or uvicorn's `scope["client"]` (already rewritten by `--proxy-headers`), keep a DB-backed daily counter for analyses. Effort: M.

**P1-2. Free-report farming is open.**
(a) Delete account then sign up again with the same email gets a new free report: grant is a trigger per new profile (`supabase/migrations/20261030000001_credits.sql:183-196`), and deletion removes the ledger.
(b) Partner codes have no redemption cap or expiry, 4 to 24 characters, up to 20 credits per account (`20261117000001_partner_codes.sql:14-23,60-82`); one leaked code funds unlimited throwaway accounts. Per-account "once" is the only control.
(c) Nothing but email confirmation limits sign-ups, and the daily AI budget (`render.yaml` `ADVISORAI_AI_DAILY_BUDGET_INR=500`) is shared, so a farmer who burns it blocks paying users (what the user sees when `budget_exceeded` fires is not defined; the credit is refunded but the message is the generic failure).
Fix: keep a salted hash of deleted-account emails/Google subs and withhold the signup grant for 90 days; add `max_redemptions` and `expires_at` to `partners`; per-user daily analysis cap in the DB; show a clear "busy, try tomorrow" state and alert when 80 percent of the daily budget is spent. Effort: M.

**P1-3. We would not know when it breaks.**
`docs/observability.md` "Deferred": no error tracker, no alerting, no uptime monitoring. The only push alert is `run_failed`/sweep/reminder failures through an optional `ADVISORAI_ALERT_WEBHOOK_URL` (`main.py:94,329-409`; `render.yaml` leaves it `sync: false`). OpenTelemetry exports nothing. No crash reporting in the app (`play-data-safety.md:9`), so the only signal is Play Console vitals after the fact. Render's health check is liveness only (`api/health.py`, `render.yaml` `/api/v1/health`). Nothing watches payments (a paid order without a ledger row), 5xx rate, provider outage, budget exhaustion, DB pause.
Fix: an external uptime probe on `/api/v1/health/ready`; set the alert webhook and add alerts for 5xx rate, `credit_orders` paid without ledger, budget at 80 percent; a scrubbed error tracker (the doc already says it must scrub bodies); schedule the `admin_run_health` query. Effort: M.

**P1-4. Backups are manual only and restore has never been rehearsed on production.**
`.github/workflows/supabase-db-backup.yml:21` is `workflow_dispatch` only; `docs/backup-and-restore.md:4` "The Free plan has no scheduled project backups"; gates `incident_backup_rollback_rehearsed` and `retention_deletion_backup` are NOT_TESTED/EXTERNAL_REVIEW. The weekly drill only restores into a scratch database from a dump. A lost project means lost accounts, ledger and paid orders.
Fix: schedule the backup (daily) and store off-GitHub, or move to a paid Supabase plan with PITR; write down and rehearse one restore. Effort: M.

**P1-5. Infrastructure is the free tier, and the analysis finishes at the edge of its own deadline.**
`render.yaml:11` `plan: free` (0.1 CPU, 512 MB, sleeps after 15 min, 30-60 s cold start, `docs/performance.md:173`); Supabase Free pauses after a week idle (`docs/deployment.md:148`) and Render (Singapore) to Supabase (Tokyo) costs about 0.7 s per round trip, about 55 s of one run (`performance.md` finding 3). The latest measured run took 299 s against a 300 s deadline and ended `partial` (`performance.md:255-262`). The first report a new user pays attention to will often be "partial" after 5 minutes. `performance.md` itself recommends Starter or Standard.
Fix: Render Starter or better, Supabase Pro in the same region as the backend, then re-measure on a cold and a warm instance. Effort: S (cost) plus a measurement run.

**P1-6. Server error text reaches Hindi users in English, and some of it is technical.**
Raw `ApiError.message` is rendered without `tr()` or a code-to-text map at: `components/chat/chat-home.tsx:124`, `components/chat/case-conversation.tsx:172,207-208`, `app/(app)/cases/new/page.tsx:57,84`, `app/(app)/cases/[caseId]/upload/page.tsx:56,76`, `app/(app)/cases/[caseId]/second-opinion/page.tsx:39`, `components/report/reanalyse.tsx:20`. Backend strings include "We have not received this file yet. Please upload it again.", "Too many requests. Please wait a moment and try again." (`ratelimit.py`), "The request did not match the expected format." (`errors.py:106`, the exact message PROGRESS says was reported as a bug), "You are out of reports. Your case is saved.".
Fix: map `error.code` to catalogue keys in one helper (`apimsg.*` already exists) and use it everywhere; add a test that every backend `ErrorCode` has a key in en and hi. Effort: S/M.

**P1-7. Sign-out and account deletion leave health text on the device.**
`lib/use-draft.ts:15-31` stores chat drafts under `sevoai.draft.*` in `localStorage`; `features/auth/auth-context.tsx:205-209` (`signOut`) and `app/(app)/profile/delete-account/page.tsx:30-35` never clear them (nor `sevoai.lastPerson`, `sevoai.seenCases`). On a shared or resold phone the next person can read what the previous user typed about their health, after the app promised everything was removed.
Fix: on sign-out/deletion remove all `sevoai.*` keys and invalidate query caches; also clear on `SIGNED_OUT`. Effort: S.

**P1-8. Consent can fail silently and the server does not require it.**
`features/auth/auth-context.tsx:199-203` `acceptConsent` is `void postConsent(...).then(...)` with no catch; `components/profile/onboarding.tsx:42` wraps it in try/catch that can never fire, and `app/welcome/page.tsx:49-52` calls `router.push("/home")` immediately. A cold or failing backend leaves consent unrecorded and no error shown; the person is looped back to onboarding or proceeds with no record. Server side, `consent` is handled only in `/me`, people and clinic schemas (grep of `backend/app`); case creation, upload and analysis do not check `consented_at`, so a client that skips the screen is processed.
Fix: make `acceptConsent` return a promise, show the retry message on failure, and refuse case/document/analysis endpoints with 403 until consent exists. Effort: S/M.

**P1-9. Public claims do not match what runs.**
`frontend/src/i18n/en.ts:920` (`land.51`): "51 AI specialist perspectives read your records." Production runs `routed` (default `config.py:158`, `render.yaml` sets nothing), i.e. 3 to 5 specialists (`performance.md:262-266`; PROGRESS.md still says all 51 is the default). `company/legal/claims-audit-status.md` leaves "keep the number 51" with counsel and marks the guard test (process item 2, blocking "doctors review", "Interim Doctor", "accurate", "safe") as not done. Also the app's English-only internal "N of 51 specialist reviews finished" wording needs a live check (section 5).
Fix: say "up to 51" or the true number, or set `SEVOAI_SPECIALIST_PLAN=all_enabled` (cost and time impact, see engineering-notes); add the banned-phrase test over `en.ts`, `hi.ts`, `public-pages.ts` and the listing. Effort: S.

**P1-10. Google Play refund path depends on a cron job that is not defined anywhere in the repo.**
`docs/launch/google-play-billing.md` tells the owner to create a Render cron hitting `/payments/google-play/voided-check` hourly; `render.yaml` has only the web service. If nobody creates it, refunded purchases keep their reports. Also never exercised against the real API ("mocked HTTP server only"). Billing is off by default (`config.py:255`), so this blocks only the paid launch; it must be proven in L1.
Fix: add the cron to `render.yaml` (token as `sync: false`), add an alert when the last voided-check run is older than 3 hours. Effort: S.

**P1-11. Low-end Android: no guard for old or crashed WebViews.**
`minSdkVersion = 24` (`variables.gradle`), Tailwind 4 (`frontend/package.json`) needs Chrome 111+ (cascade layers, `color-mix`), the HTTP client uses `AbortSignal.any` (`lib/api/http/client.ts`, Chrome 116+). A phone whose System WebView is not updated renders unstyled or throws. There is no minimum-WebView check or message (`MainActivity.java`), no `onRenderProcessGone` handling (`grep` found none), 20 MB photos are processed in the page, plus ECharts and Framer Motion on a 2 GB device. A renderer kill takes the app down.
Fix: read `WebView.getCurrentWebViewPackage()` at start and show a plain "update Android System WebView" screen below a minimum; handle `onRenderProcessGone` by reloading; downscale photos on the device before upload; test on a 2 GB device. Effort: M.

**P1-12. Hindi/Hinglish medical wording is unreviewed.**
PROGRESS.md Phase 5-7 and Round 2: rule text written by engineers, translated questions come from the model and are checked only for numbers and the lint, chart titles and usual-practice text are English only. A wrong Hindi sentence in a medical report is a safety issue, not a polish item.
Fix: native-speaker clinician review of the rule packs, the red-flag text and a sample of 20 model translations before real data; label Hindi report parts that are English. Effort: M/L.

**P1-13. First-run and unhappy-path screens that fail silently.**
(a) `components/nearby/nearby-care.tsx:181-232`: no `error` branch, a failed or rate-limited request renders a blank screen; when location is denied the app silently sends Bengaluru coordinates (`FALLBACK` line 18) and lists those clinics.
(b) Six `useQuery` consumers have no error state (grep: `doctor-link-panel.tsx`, `nearby-care.tsx`, `admin/accuracy`, `admin/errors`, `admin/clinical-review`, `clinic/[partnerId]/[linkId]/page.tsx`).
(c) There is no `global-error.tsx`, so an error in the root layout shows the framework default.
Fix: add `ErrorState` with retry to these, label fallback location clearly and do not record "viewed" leads for it (`nearby-care.tsx:166`), add `global-error.tsx`. Effort: S.

### P2: after launch (10)

- **P2-1.** mypy 31 `var-annotated` errors locally (`metrics/admin.py`, `credits/ledger.py`, `ai/usage.py`, ...); confirm against the locked CI env (`uv sync --locked`, Python 3.12) before trusting. S.
- **P2-2.** Red test `test_the_current_pipeline_passes_its_own_gates` (`routing_precision` 0.956 < 0.97 under the `policy` plan; `engineering-notes.md` section 2). Fix or mark with a reason; a known red test hides the next one. S.
- **P2-3.** Pinch zoom disabled in the app: `app/layout.tsx:33` `maximumScale: 1, userScalable: false` fails WCAG 1.4.4 for low-vision users. Remove it; the page already follows phone font size. S.
- **P2-4.** Google Play purchase token goes unescaped into a Google API path: `credits/google_play.py:135,158,194,220`; the schema allows `.` and `/` (`schemas/credits.py:88-90`), so a crafted token can address other androidpublisher paths with the service account. Result is not credited, but quote the token (`urllib.parse.quote(token, safe="")`). `package_name` in `PlayPurchase` is filled from config, not from Google, so the "wrong app" check (`credits/service.py:183`) is vacuous. S.
- **P2-5.** `/shared/{token}` pages are `index: true` (root `layout.tsx:26`) and `robots.ts` does not disallow `/shared`, `/send`, `/appointment*`, `/clinic`. Share links are hidden in the app while no public web origin exists, so it bites only when the website returns; add `noindex` and the disallows first. S.
- **P2-6.** 20 MB uploads are read fully into memory (`services/documents.py:131` `read_object(max_bytes=MAX_BYTES)`) on a 512 MB instance, 30 per minute allowed (`ratelimit.py:35`). Stream to a hash and read pages lazily or lower the concurrency. M.
- **P2-7.** `render.yaml` sets `ADVISORAI_N8N_ENABLED=true` while `ORCHESTRATOR=local`; startup refuses without the webhook URL and HMAC secret (`config.py:456-459`), so a deploy fails on a dependency the docs call unnecessary. Set false. S.
- **P2-8.** Mobile has no CI: `workflows/` has none that runs `mobile` `npm run check` or builds the bundle; the keystore and release flow are manual and only documented. Add a check job at least. S/M.
- **P2-9.** 8 high npm advisories accepted (`docs/security-scans.md`), no container scan, history scan limited to `detect-secrets`; repo `gitleaks` runs in CI only. Revisit at the next Next.js upgrade; add trivy. S.
- **P2-10.** Android release blocks screenshots (`FLAG_SECURE`) yet offers print/save; Play screenshots must come from a debug build (documented). Decide the stance and write it in the listing/notes. Doc drift: `docs/launch/disclaimer-check.md` asks to align "local emergency number" (listing) with "112/108" (app consent text). S.

Counts: **P0 6, P1 13, P2 10, total 29.**

## 3. Top 10 (what to do first)

1. P0-1 in-app fictional-only gate, tester allowlist and kill switch.
2. P0-2 real privacy policy, deletion URL, support email, grievance contact.
3. P0-3 make Data safety, content rating and manifest agree (location, push, billing).
4. P0-4 prove account deletion on a throwaway account.
5. P0-5 run the phone checklist on a low-end and a current Android.
6. P1-1 rate limiter keyed on verified user and a trustworthy client address.
7. P1-2 free-report farming (re-signup, partner codes, budget exhaustion).
8. P1-3 uptime probe, alert webhook and an error tracker.
9. P1-4 scheduled backup plus one rehearsed restore.
10. P1-5 paid hosting tier and a fresh cold/warm timing run (also P0-6 and P1-6 are cheap and should ride along).

## 4. Checked and found acceptable (so nobody re-audits it)

- Secrets: guard passes; no key in the tree; mobile `check-config.mjs` refuses http, hard-coded URLs and secret-like literals. The anon key check rejects service-role keys (`mobile/scripts/build-web.mjs:25-34`).
- Logging: no request bodies/queries, message text or filenames in `logger` calls (grep of `backend/app`); exceptions logged by type and frames only.
- Upload: client list matches server list (`upload-rules.ts` vs `schemas/case_api.py:27`); server verifies magic bytes, 20 MB, 300 pages, 20 000 px, 60 MP; duplicates detected by hash; failed objects discarded.
- Share links: 256-bit token, same 404 for expired/revoked/unknown, no-store, no sign-in surface beyond two routes, per-address limit (see P1-1 for its weakness).
- Play billing server checks: package, product map, state, quantity 1, obfuscated account id bound to the user (constant-time compare), idempotent per order and token hash, consume after credit. Webhook and cron token use `hmac.compare_digest`.
- Dead links: every in-app `href`/`router` target matches an existing route (`/limitations`, `/privacy`, `/terms`, `/login`, `/signup`, `/reset-password`, `/profile/delete-account`, `/nearby`, `/clinic/apply`, ...). The missing pieces are the public URLs in P0-2, not the in-app ones.
- Accessibility static pass: skip link, labelled inputs (admin console excepted), focus-visible rings, dialog close buttons, reduced-motion, `lang` updates with the language (`features/family/language.ts:18`). 360 px: only one fixed width above 200 px (`health-book/spark.tsx:21`, 220 px). Not rendered, see section 5.
- Hindi catalogue: `en.ts`/`hi.ts` parity and placeholder tests pass; the 12 side catalogues have a Hindi entry for every English one (script over `src/i18n/*-text.ts`: 0 missing, 0 non-Devanagari except brand words).
- Flags default safe: `payments_enabled`, `google_billing_enabled`, `clinic_billing_enabled`, `push_enabled`, `worker_enabled`, `reminder_channel_enabled` all default false; docs endpoint off in production; `data_mode=synthetic_only`; mobile build defaults billing off unless `ROHINI_GOOGLE_BILLING=1`. (Caveat in P0-3: BILLING permission ships regardless.)

## 5. Cannot verify from here

Needs a real phone:
- Release (R8) build start, sign-in (email code and Google browser hand-off with `ai.rohini.app://auth/callback`), session survival, Back button, keyboard, FLAG_SECURE, camera/file picker, 1.5x and largest font, 360 px layouts, TalkBack, notification permission flow, location prompt and nearby, print/save.
- Performance and memory on a 2 GB Android 9/10 device; WebView version coverage (P1-11); whether a renderer kill crashes the app.
- Google Play Billing: buy, pending, cancel, refund, restore after force-stop; compile of `PlayBilling.java` against Billing 8.0.0.
- FCM push (no `google-services.json` in the tree, `app/google-services.json` absent).

Needs the live backend / dashboards:
- Whether migrations through the latest (account deletion `20261102000001`, Play billing `20261106000001`, partner codes, report downloads, `eval_runs`) are applied; RLS under real tokens; Supabase JWT signing is asymmetric (the verifier rejects HS256).
- `ADVISORAI_CORS_ORIGINS` includes `https://localhost`; which env vars are really set on Render (`ALERT_WEBHOOK_URL`, `GOOGLE_*`, `OPENAI_API_KEY`); whether the hourly voided-check cron exists; the real daily AI budget behaviour and what the user sees when it is hit.
- Supabase Auth: SMTP sender, rate limits, email confirmation on, redirect URLs, token lifetime; whether the free signup grant fires once per account in practice.
- Live-model output quality, real cost per report, whether the deployed "N of 51 finished" message appears on routed runs, time-to-report on a cold instance.
- Account deletion across all tables and storage on the real project (P0-4).

Needs Play Console / outside parties:
- Data safety, content rating, Health apps and financial-features declarations as submitted; target-API and closed-test (12 testers, 14 days) rules as Google applies them today; App access test account; store-listing character limits and policy review.
- Counsel: privacy policy, terms, DPDP consent, retention, medical-device status, listing wording.
- OpenAI zero-retention evidence and endpoint eligibility; hosting sub-processor terms; independent security test; clinical validation (all gates in `registry/release_gates.yaml`).
- Backup restoration of a real dump; Render/Supabase plan limits as billed.
