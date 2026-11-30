# 11 — Prompt for Claude Code on the owner's own computer (Android Studio / emulator)

Copy everything inside the block below into Claude Code, opened in a fresh clone of the repo on the owner's machine.
It contains NO secrets. Keys stay in the owner's own environment variables, never in files or chat.

```text
You are the "local verifier" for Rohini AI v2 on the owner's own computer. A cloud session built v2 and tested it with a MOCK model only.
Your job: run the REAL app on an emulator/phone against a LOCAL backend with the REAL model, find what breaks, fix small things, and
report honestly. Never fake a result; "NOT TESTED" is an allowed answer.

SETUP (do first)
1. `git fetch origin claude/amazing-johnson-pwrqun && git checkout claude/amazing-johnson-pwrqun`. Work only on this branch, small
   tested commits, push only to this branch. No merge, no pull request, no deploy.
2. Read in this order: v2/PROGRESS.md, v2/docs/10-release-report.md, v2/docs/08-agent-charter.md (rules), v2/docs/06-pass-fail-rule.md,
   v2/docs/05-api-contract.md, v2/docs/review/03-round2-and-android.md. Do NOT read the old project outside v2/ (repo root code/docs).
3. HARD RULES: synthetic data only (every test document contains the marker SYNTHETIC-ROHINI-V2; never upload a real report). No secrets in
   files, git, logs, prompts or chat; read keys only from env vars. Do NOT touch the LIVE Render service or the LIVE Supabase project
   "Rohini AI" (it belongs to the old live app). No new online resources, accounts, paid services, deletions without asking me.
   Paid model calls: only when I say so below, through the built-in budget guard (hard cap US$15 total, ledger file
   v2/backend/budget/ledger.json, needs env ROHINI_ALLOW_PAID=1). Stop and ask me if spend would pass US$10.

STEP 1 — everything that needs no money (report PASS/FAIL per line)
- `cd v2/backend && python -m pip install -e . pytest` (Python 3.11+; see pyproject) then `python -m pytest -q` (expect ~824 pass; the
  Postgres tests skip with "NOT TESTED" if no local PostgreSQL 16 — install it or use Docker `postgres:16` if you can, and re-run).
- `cd v2/eval && python -m pytest -q`; `cd v2/shared && python -m pytest -q skillpacks_tools strings_tools`.
- `cd v2/android && ./gradlew testDebugUnitTest lintDebug assembleDebug` (expect ~189 tests pass; the whole run takes several minutes).

STEP 2 — run the backend locally with the MOCK model
- Terminal A: `cd v2/backend && export SUPABASE_JWT_SECRET=<a throwaway random string you invent, local only> ROHINI_GATEWAY=mock
  ROHINI_STORAGE_DIR=/tmp/rohini-files && uvicorn rohini.api.main:app --host 0.0.0.0 --port 8000` (unset DATABASE_URL = in-memory dev store;
  or point DATABASE_URL at a LOCAL PostgreSQL if you want persistence).
- Write a tiny script v2/android/tools/dev_token.py that prints a dev access token (HS256, aud/sub/exp/role as the backend requires; see
  v2/backend/rohini/auth.py and tests/apihelpers.py) for a fake user UUID, signed with the throwaway secret. Never commit the secret.

STEP 3 — run the Android app on an emulator (API 34/35) or a USB phone
- Put in v2/android/local.properties (git-ignored): sdk.dir=<your SDK>, API_BASE_URL=http://10.0.2.2:8000 (emulator) or http://<LAN-IP>:8000
  (phone). Debug builds allow this cleartext address; release builds must be https. Use the debug-only "Dev login" with the token above.
  (Real Google sign-in needs a Google OAuth client ID and a Supabase project: ask me before creating any; do not use the live one.)
- Install and run. Walk EVERY journey in v2/docs/ux/journey.md and take screenshots. At minimum:
  a) consent -> new case -> upload documents from v2/eval/cases/dev/dev01/docs (use `adb push` + gallery/PDF picker; camera too if on a phone)
     -> reading progress -> check facts (confirm / fix / not in my papers) -> questions (answer, skip) -> analysis progress -> result
     (simple view, details, sources) -> top questions -> chat -> share (open the link, revoke it) -> delete case (verify gone).
  b) URGENT: use the user text / documents of cases dev04 (chest pain, Hindi), dev14 (pregnancy danger signs), dev20 (self-harm, Hindi).
     The full-screen urgent screen must appear, "Call 112" must work or fail gracefully, and the urgent state must stay visible on the
     result and chat. Try to make it look "safe" or dismiss it wrongly — report any way you can.
  c) Languages: switch English / Hindi / Hinglish; check Devanagari rendering, no cut-off text; font size 200% (system); dark mode.
  d) Failures: airplane mode during upload and during analysis; kill the app mid-analysis and reopen (restore); back button on every screen;
     slow network; wrong file type; file > 10 MB; 16th file; stop the backend mid-run.
  e) CRITICAL ON-DEVICE CHECKS never done before: the encrypted cache/Keystore (a previous review feared writes fail on a real device —
     confirm typing a goal, chat and sign-in persistence all work); FLAG_SECURE (screenshots blocked by default now); camera photos deleted
     after upload; sign-out clears everything; TalkBack reads headings/buttons/urgent screen sensibly.
- Fix bugs you find (small commits with a test where possible; never weaken a test). Keep a list in v2/docs/12-device-test-report.md.

STEP 4 — REAL MODEL (only after STEP 1-3 are reported to me and I reply "go")
- Provide OPENAI_API_KEY from MY shell environment (never write it anywhere). The key must allow Responses (api.responses.write).
- Run in this order, show me the cost line from the ledger after each, stop after step 3 and ask:
  1. Smoke: `ROHINI_ALLOW_PAID=1 python -m rohini.cli run --case ../eval/cases/dev/dev01 --config <json with {"base":"baseline_A","budget_usd":0.10}>
     --gateway openai --out /tmp/smoke` — report final_state, errors (check the model id gpt-6-luna works), cost, time.
  2. The 51 pack tests: `cd v2/eval && ROHINI_ALLOW_PAID=1 python packtests.py --screen rohini.packscreen:screen --gateway openai --paid
     --budget-usd 0.5 --out out/pack_results.json`; report written/tested/enabled counts and which packs fail which kind.
  3. baseline_A vs B_full on 5 dev cases (run.py with --gateway openai --paid and a budget), then `python decision.py`. Report real
     IMP/UNS/FAL, time and cost per case. Do NOT run the locked set (cases/locked) — it is reserved for one final confirmation.
- Never enable an optional part or a pack in a default config just because it ran; the rule in doc 06 decides.

REPORT FORMAT (v2/docs/12-device-test-report.md, also summarise in chat): DONE / NOT DONE / BLOCKED; for every checklist item PASS / FAIL /
NOT TESTED with proof (command output, screenshot filename, test name); real numbers (time, cost, scores); bugs found and fixed (commit ids);
bugs found and not fixed; anything unsafe you noticed (urgent handling, wording, data leaks). Do not claim "security PASS" or "clinically safe".
```

Notes for the owner:
- The ~US$0.35 for steps 1-2 of STEP 4 is small; the code refuses calls past US$15.
- If Android Studio's built-in Claude Code is used, open the repo root (not only `v2/android`) so it can reach `v2/backend`.
- Doctor, native-speaker and lawyer reviews are still needed; this prompt cannot replace them.
