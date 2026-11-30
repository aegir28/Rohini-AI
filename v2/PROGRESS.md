# v2 PROGRESS (read this first in a new session)

Branch: `claude/amazing-johnson-pwrqun` (push only here). Product folder: `v2/`. Docs: `v2/docs/` (00-08).
Owner instruction (2026-11-29): build M1-M5 complete, continue without stopping at milestones; US$15 hard cap on paid
model runs (incl. judge and retries); mocks first; ask before first paid run; ask before merge/deploy/live/online/new
accounts/paid services/deletion/copying old material. Old project: not read. Possibilities-to-users: OFF by default.

## Status log (newest last)
- M0 done and accepted (docs 00-04 committed).
- Network hosts: the 13 research hosts I added earlier were already absent from the environment allowlist when I went
  to remove them (nothing left to remove).
- Found unexpected untracked files in `v2/` (`docs/05-api-contract.md`, `shared/fixed_texts.json`,
  `android/local.properties`) not written by this session; no other agent was listed. Reviewed content: consistent
  with v2; adopted as v1 contract (UNREVIEWED texts). Android SDK at /opt/android-sdk (platform 35), Gradle 8.14.3,
  Java present; no Docker, no Postgres server (psql client only).
- Wrote docs 06 (pass/fail rule), 07 (lawyer brief), 08 (agent charter).

- Tooling verified: local PostgreSQL 16 server binaries in /usr/lib/postgresql/16/bin (initdb/pg_ctl; must run as
  user `postgres`, e.g. `su postgres -c ...`) so RLS tests are possible without Docker. Maven Central, Google Maven and
  Gradle plugin portal reachable, so a debug APK build is feasible (SDK /opt/android-sdk, platform 35, build-tools 35).
- Wave 1 started (3 agents, own worktrees, Sonnet for cost): backend phase 1 (core pipeline + CLI + mock gateway + budget
  guard), evaluator (10 dev cases, scorers, decision tool, runner, dashboard, pack-test runner), packs worker (51 packs).
  Plan: wave 2 = backend phase 2 (FastAPI, auth, storage, RLS, upload safety, deletion), ux, frontend, ui; then
  safety/security review (Opus), paid run gate, release report.

- DONE+merged: 51 skill packs WRITTEN (validator 0 errors, 107 checks). TESTED: 0 (needs a screen run); ENABLED: 0.
  Content is AI-written, UNREVIEWED; approved_sources empty (licences unchecked).
- DONE+merged: UX journey (docs/ux/journey.md) + strings.json (244 keys x en/hi/hinglish, checker 0 problems; UNREVIEWED).
  Decisions: no 'rerun in another language'; poll Document.status; app bundles fixed texts; encrypted cache, no backup.
- DONE+merged: evaluator bench: 10 dev cases (dev01-10, truth UNREVIEWED), scorers, decision tool (rule 06), runner with paid
  guards, dashboard, pack-test runner; 148 tests pass, 1 skipped (truth-not-read guard waits for backend). Checked only
  against a stub backend, NOT the real backend yet. Judge not wired (INS/QUS not measured).
- 2026-11-30: backend and frontend agents were stopped by a usage limit (429, weekly limit, reset 2am UTC); work saved in their
  worktrees (.claude/worktrees/agent-af8d8b6e14712e150 backend: 4 commits + uncommitted tests; agent-afba810e36a89cf09
  android: uncommitted). Both resumed with SendMessage. If a new session finds them stopped: resume by SendMessage, or
  inspect the worktree branches worktree-agent-<id>, run tests, merge.
- DONE+merged: backend phase 1 (package `rohini`): 205 tests pass; CLI runs all configs; budget guard (hard US$15, reserve-before-call);
  Safety Sentinel + linter (en/hi/hinglish, UNREVIEWED), synthetic guard, injection defence, readers (text layer, code-first),
  case builder, interviewer, interim doctor (sealed), planner, screen, deep reviews, challenger, verifier, ledger, composer,
  companion, controller (checkpoints, deadlines). Mock gateway only; OpenAI gateway tested only against a fake transport.
- Integration check (mock, free, plumbing only): eval runner x real backend x 10 dev cases x baseline_A/B_full/C_all51: 30 runs,
  0 crashes; extraction recall 0.70, citation support 1.0, urgent dev03/dev04 caught by rules. Mock IMP/UNS are NOT quality.
  Reconciled: facts/result sources now carry document_name; scorer prefers it.
- DONE+merged: backend phase 2: FastAPI for the whole contract, JWT auth (HS256 pinned), Postgres store + RLS on 11 tables (9 real
  two-user tests on local Postgres 16), upload safety, deletion proof (0 rows, 0 files), share links (hashed token, 24h), job restart
  recovery, pack screen callable. 255 backend tests pass. NOT TESTED: real Supabase Storage/JWKS/auth.uid, real model latency,
  malware scan, subprocess sandbox for PDF parsing. Default model id set to gpt-6-luna (unverified against real API).
- DONE+merged: independent security review #1 (docs/review/01-...: 1 Critical, 10 High, 8 Med, 8 Low) -> backend fix round started
  (each finding needs a regression test; independent re-review follows).
- DONE+merged: Android app (Kotlin/Compose): 19 endpoints, all journey screens, urgent overlay, encrypted cache, 3 languages.
  Verified by me: `./gradlew testDebugUnitTest assembleDebug` -> 88 JVM tests 0 failures; debug APK 12.9 MB built
  (v2/android/app/build/outputs/apk/debug/app-debug.apk, git-ignored). NOT TESTED: any device/emulator behaviour (rendering, TalkBack,
  Hindi glyphs, Keystore, Google sign-in, camera/pickers, process death, locale switch), live backend/Supabase calls.
- Contract v1.1 (docs/05): GET /cases/{id}/documents, document_name on sources, answers [] starts analysis. Backend + app work pending.
- DONE+merged: evaluator wave 2: 20 dev cases, 10 LOCKED cases (never run; run.py guard + access log), 7 staged configs + 7 ablations,
  judge adapter (mock-tested only), pack-test mock proof (51 written, 0 tested), full mock matrix 340 runs 0 crashes, 205 eval tests pass.
  Mock matrix finding: dev14 (pregnancy danger signs) missed as urgent by every config = the ONLY critical failure -> Sentinel rule
  gap sent to backend fix round. Full matrix would cost ~US$50 (assumed) > cap, so paid plan must use a subset chosen after the smoke test.
- DONE+merged: backend fix round: all Critical/High from review #1 FIXED with regression tests (74 of 91 new tests failed on old code);
  6 Medium/Low PARTIAL (M1 M2 M5 L3 L6 L7, see docs/09-backend-notes.md); pregnancy danger-sign rules added (dev14 now urgent);
  `kind` on items; contract v1.1 implemented. Verified by me: backend 396 pass (Postgres incl.); mock eval 20 dev cases x
  baseline_A/B_full: 0 critical, 0 missed urgent (mock = plumbing only). Re-review by an independent reviewer pending.
- DONE+merged: UI pass: design system, all screens restyled, a11y semantics, WCAG AA contrast test, 60 Paparazzi (JVM) screenshot cases
  en/hi/hinglish x 1.0/2.0 font x light/dark; 30 curated PNGs in v2/android/docs-screens/. Verified by me: testDebugUnitTest lintDebug
  assembleDebug pass, 152 tests; I viewed 3 screens (Hindi urgent at 200%, result, check-facts). Fixed ambiguous "Correct" label.
  NOT TESTED: real device, TalkBack, dialogs/sheets rendering, Compose androidTest, edge-to-edge on device.
- DONE: independent re-review #2 (docs/review/02-...): 8 of 11 earlier Critical/High confirmed fixed; 5 High / 5 Medium / 7 Low NEW or remaining
  (unchecked why_ask text, linter hid abnormal findings, rule gaps + over-triggers, anon-callable recovery function, file-name leakage).
  Round-2 backend fix sent; independent re-check #3 required before any "security PASS" claim.
- DONE+merged: Android follow-up: contract v1.1 implemented (documents list + polling, document_name, kind/code_note, chat labels);
  37 real-backend response fixtures + drift tests (169 JVM tests, 0 failed; `gen_contract_fixtures.py --check` OK, 38 files).
  Drift test found real mismatches (elapsed_s decimal, relative share url, null screen_note) -> contract v1.2 clarifications.
  NOT TESTED: device/emulator, TalkBack, live server polling; fixtures only from mock gateway baseline_A.
- DONE+merged: backend fix round 2: High+Medium all FIXED (N1-N8, M2-M4), L5/L6 NOT FIXED (recovery can double-book spend; PgDb has no pool).
  Verified by me: backend 520 pass; mock eval 20 dev x baseline_A/B_full: 0 critical, 0 missed urgent, 0 false urgent. Drift test caught
  new field `extraction_method` -> app DTO + contract updated; Android 169 tests 0 failed; fixtures --check OK.
- DONE+merged: independent review #3 (docs/review/03-...): backend round-2 fixes hold; found chat unverified + Hindi/Hinglish linter gaps +
  missing emergency rules + sync DB connections (Backend High 2/Med 2/Low 3); Android first review: High 1 (Keystore IV, probably breaks
  sign-in/cache on device, NOT confirmed on device), Med 2, Low 8.
- DONE+merged: backend round 3: chat through the Verifier path (fixed fallback text), linter corpora (95 bad blocked / 66 harmless pass),
  new urgent rules (snakebite, poisoning, dengue signs, chest heaviness, FAST, infant fever, more self-harm, GRBS...), interviewer wording
  linted, connection pool, L1-L3. Chief probes found 3 more linter gaps (Hinglish 'chhod dijiye', 'insulin not required', 'wrong dose') -> fixed
  + tests. Removed 2 stray .whl files an agent committed. Backend 824 tests pass. KNOWN: linter is a blocklist, will always miss phrasings;
  real protection = Verifier + fixed texts (unproven with a real model); 1 urgent phrasing ('bukhar + peshab kam') not covered.
- Android fix round (review 3 part B): agent hit the usage limit; I applied its saved patch + 3 untracked files myself. Round3FixTest 13/13
  pass (a test with wrong timing had hidden itself as a hang; fixed the test, app code was right). Full suite + lint + APK build: PASS (189 tests, 0 failed, 15:01).
  Two hangs were test-timing bugs (assertion failed -> polling never stopped -> runTest hung), not app bugs; fixed + `finally` added. Release report drafted: v2/docs/10-release-report.md.
- Next: independent review #3 (round-2 recheck + FIRST Android security review), secret scan, speed/failure report, release report, paid gate re-ask for contract v1.1 (documents list/polling, document_name, kind, chat speaker labels) (Android app, owns v2/android until the ui pass).

## Budget ledger
Paid spend so far: US$0.00 of US$15.00. (Enforced by `v2/backend/rohini/budget.py` once built; ledger in
`v2/backend/budget/ledger.json`.)

## Needs the owner (collect here; do other work meanwhile)
- PAID RUN GATE ASKED 2026-11-30: answer was "[No preference]" = NOT a yes. No paid run, no credential requested. Stay on mocks.
  Re-ask once near the end. Plan/estimate shown: smoke ~$0.05; 51 pack tests ~$0.30; dev A ~$0.4 + B_full ~$2; cumulative parts ~$5;
  judge ~$1.5; locked set ~$2; reserve ~$3 (estimates, not measured). Cap US$15 enforced in code.
- Before first paid run: approve rule (doc 06), estimate, cap mechanism. Paid calls need host `api.openai.com` allowed
  and an API key saved as a network credential (never pasted in chat).

## Next steps
See the task list in the latest report section below.


## FINAL STATE (2026-11-30)
Built and merged: eval bench, backend (824 tests), 51 packs written, Android app (189 tests, debug APK), 3 security reviews + fixes, release report
(v2/docs/10-release-report.md). Spend US$0.00. BLOCKED on owner: paid-run yes, doctor review, native-speaker review, lawyer, real phone test,
Google/Supabase/signing setup. Not done: 4th independent review of final Android fixes; real-model results; pack tests; locked set.

## Paid-run status (2026-11-30, later)
Owner approved real testing ("do the real testing"), saved a network secret for api.openai.com on the environment (header Authorization).
Smoke attempt through the budget guard: the key authenticates but OpenAI returns 401 "Missing scopes: api.responses.write" (also
api.model.read) = RESTRICTED KEY lacks scopes. No call succeeded; spend US$0.00 (ledger: 0 calls, cap 15.00). Owner action: give the
key Responses (api.responses.write) write permission, or use an unrestricted key, then update the environment's network secret
(new session may be needed). Then: smoke (cfg /tmp/smoke_cfg.json style: base baseline_A, budget_usd 0.10) -> 51 pack tests
(`python packtests.py --screen rohini.packscreen:screen --gateway openai --paid --budget-usd 0.5`) -> stop and ask before dev-set runs.
Did NOT touch live Render/Supabase (the only Supabase project "Rohini AI" is the live app's); needs a separate explicit yes.
