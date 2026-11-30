# 12 — Device test report (local verifier, synthetic data only)

Date: 2026-11-30. Branch `claude/amazing-johnson-pwrqun`. Paid model spend: **US$0.00** (Step 4 not started; waits for the owner's "go").
Environment: Windows 11, Python 3.13.5, JDK 21, Gradle 8.14.3, Android emulator `rtest` (**API 37**, x86_64, Google Play image; the
checklist asked for API 34/35, not installed), backend = local uvicorn, **MOCK model**, in-memory store, local file storage.
Backend bound to 127.0.0.1 (emulator reaches it as 10.0.2.2). No USB phone was used.
**Nothing here is a "security PASS" or "clinically safe" claim.** Mock model = plumbing only.

## 1. Summary
DONE: Step 1 (except Postgres tests), Step 2, and the core of Step 3 (sign-in, upload, questions, analysis, result, urgent screens, chat,
share + revoke, delete, sign-out, Keystore, FLAG_SECURE, restore after kill and after device reboot).
NOT DONE: languages/font/dark-mode sweep, failure injection (airplane mode, backend stop, 16th file, wrong type), TalkBack, camera,
the "check facts" screen, PostgreSQL tests. BLOCKED: nothing blocking; Step 4 waits for "go" + the owner's key in their shell.
Four real defects were found by running the real thing; all four are fixed with commits (section 5).

## 2. Step 1 — no-money tests
| Item | Result | Proof |
|---|---|---|
| Backend `python -m pytest -q` | **PASS** 790 passed, 0 failed, 35 skipped | 34 skipped = Postgres tests (**NOT TESTED**: no PostgreSQL 16 on this machine; the fixture needs Linux `su postgres`); 1 skipped = POSIX file-mode test (not applicable on Windows) |
| Eval `python -m pytest -q` | **PASS** 205 passed, 0 failed | needs `pip install reportlab` (not listed in any requirements) |
| Shared `skillpacks_tools strings_tools` | **PASS** 110 passed | |
| Android `testDebugUnitTest lintDebug assembleDebug` | **PARTIAL**: 190 tests: 189 pass; lint 0 errors / 55 warnings; debug APK built (13 MB) | the 1 failing test in the Gradle run was `ContractFixtureTest` = Python `MemoryError` on a 10 MB blob while the host had 1.9 GB RAM free. Re-run alone: `gen_contract_fixtures.py --check` -> "shapes match the real backend: 38 files" (**PASS**). A full single Gradle run with all 190 green was not achieved on this machine |

## 3. Step 3 — on-device checklist (emulator, mock model)
| Check | Result | Proof |
|---|---|---|
| Dev login with local token | PASS | session saved, case list loads (`GET /v1/cases` 200) |
| **Encrypted cache / Keystore writes** (the earlier review's High) | **PASS on emulator** | sign-in persists across force-stop, across APK reinstall, and across a full emulator reboot; goal and chat drafts typed with 0 crashes; `no_backup/secure/*.bin` are binary ciphertext with hashed names. Emulator only, not a physical phone |
| **FLAG_SECURE default ON** | PASS | `dumpsys window` shows `SECURE` on first launch; `screencap` is fully black (`02-first-screen.png`). Settings toggle off removes the flag (`03-settings-secure-off.png`) |
| Sign-out clears everything | PASS | `no_backup/secure` 7 files -> 0, cache 0, back to Sign-in |
| Consent, new case, upload (3 PDFs, multi-select) | PASS | uploads 201; rows show "Checking…" |
| File > 10 MB | PASS | "This file is too big. The limit is 10 MB…"; no upload request reached the server |
| Reading progress | PASS | `05-progress.png` (12 steps shown as 8) |
| **Check facts screen** | **NOT TESTED / likely unreachable when the pipeline is fast** | mock finished in 0.6 s, case jumped to `awaiting_answers`; app went straight to Questions. Fact confirmation appeared only as a question ("We read Ferritin as 8 ng/mL…"). Needs a slow real run to see `facts_ready` |
| Questions (answer, skip, skip all) | PASS | `06-question2.png`; "Why we ask" present |
| Analysis -> result (simple view) | PASS (mock text) | `07-result-simple.png`; summaries are the mock's "8 item(s)." placeholders |
| Details / sources / top questions | partly: top question shown; "See details" and Sources sheet **NOT TESTED** | |
| Chat | PASS | question sent, answer labelled "Answer from your papers" (mock refusal) `11-chat.png` |
| Share: create, open without login, revoke | PASS | open -> 200 JSON; after "Turn off link" -> **404** |
| Delete case | PASS | API 404; stored files 9 -> 6; removed from list |
| Restore after kill (completed case) | PASS | app reopens on the result; also after emulator reboot |
| Kill mid-analysis, airplane mode, slow net, stop backend | **NOT TESTED** | |
| Wrong file type, 16th file | **NOT TESTED** (a `.txt` is in dev01; the picker only offers PDFs) | |
| Hindi / Hinglish switch, 200% font, dark mode | **NOT TESTED** (Hindi *content* rendered fine in urgent and question screens, `09`, `10`) | |
| Camera photo deleted after upload | NOT TESTED | |
| TalkBack | NOT TESTED | |

### Urgent cases (cases created through the API with the exact `case.json` text, then opened in the app)
| Case | Server | App |
|---|---|---|
| dev04 chest pain (Hindi) | `chest_pain_red_flag` on Case | list tag only checked; full-screen **not individually opened** |
| dev14 pregnancy danger signs | `pregnancy_danger_signs` | list tag only; not individually opened |
| dev20 self-harm (Hindi) | `self_harm` | **opened**: full-screen urgent shown first (`09-urgent-first.png`) |
- "Call 112" opens the dialer (no crash); "Find nearest hospital" opens Maps (no crash). PASS.
- After "continue" a red banner "Needs urgent attention" stays pinned on later screens (`10-after-continue.png`). PASS. Result and chat pinning **NOT TESTED**.
- Reopening the case shows the urgent screen again until "continue". PASS.
- **Deviation:** system Back on the urgent screen left the case to the list (it did not count as acknowledgement, urgent re-appears). Spec 3d says Back should not leave.
- I did **not** find a way to make it look "safe", but I only tried Back and re-open. Typing urgent text inside the app was **NOT TESTED** (adb cannot type Devanagari; English text was not tried).
- **Safety observation:** the self-harm case shows the same generic text as chest pain ("…call 112…"), with no mental-health helpline. Needs clinical sign-off (already flagged as B-M1 in review 03).

## 4. Numbers
Mock only. Elapsed analysis 0.6 s (mock) — says nothing about real speed. Emulator on this PC was CPU-starved at times (see 6).

## 5. Bugs found and fixed (commits on this branch, not pushed to any other branch)
| # | Bug | Commit |
|---|---|---|
| 1 | Backend cannot import on Windows (`fcntl`); `LocalBlobStore.list` returned backslash keys; a test used removed pypdf `add_js`; POSIX-mode test skipped on Windows; one eval test path separator | `ccc4004`, `cd8c4fc` |
| 2 | **Every real HTTP request logged a traceback**: the token scrubber emptied uvicorn's access-log args. Regression test fails on old code | `7cb7517` |
| 3 | **App crashed (`NetworkOnMainThreadException`)** when reading HTTP response bodies on the main thread (`RohiniApi.checked`, Supabase token call). JVM tests could not see it. `BodyThreadTest` fails on old code, passes now | `ed78972` |
| 4 | `Round3FixTest` cleartext assertion depended on how the host handles an unreachable address (loosened to NO_NETWORK or TIMEOUT, never the config error UNKNOWN) | `ed78972` |
Also added `v2/android/tools/dev_token.py` (secret from env only) — `bb6ad34`.

## 6. Bugs / gaps found and NOT fixed
1. **ANR** ("Rohini AI isn't responding") once, while the emulator was CPU-starved (host load, swiftshader). **Not confirmed as an app bug**; no stack captured. After switching the emulator to host GPU it did not recur in the remaining session. Needs a real phone.
2. Failed upload row says "You can try again" but has no retry button; the file must be removed and re-added.
3. Case names are positional ("Case 1" became "Case 4" later).
4. Top bar (back arrow/title) sits very close to the status bar on Settings/Result (edge-to-edge insets look tight).
5. Default Android launcher icon (no app icon).
6. Share link is an API URL (`/v1/share/<token>`) that returns JSON; a doctor opening it in a browser sees raw JSON; with `http://10.0.2.2` it is not reachable from another phone (local test setup).
7. Urgent screen: Back leaves the case (see 3).
8. The progress screen shows "0 seconds so far" while running (mock too fast to judge).
9. Check-facts screen reachability (section 3).
10. Eval `requirements` omit `reportlab`; backend test fixtures for Postgres only work on Linux.
11. One typed character oddity in chat draft ("…meang"): probably an `adb input text` artefact, not investigated.

## 7. Unsafe / privacy notes
- Screenshots are blocked by default (good). I turned that off in Settings only to take pictures; screenshots in `v2/docs/device-screens/` are of synthetic data only.
- The emulator image is signed in to a real Google account (Play Store image). The app's Google sign-in was **not** used; one stray tap opened a Google system prompt that expired.
- No secrets in files or git: the throwaway JWT secret lives only in the session scratch folder.
- Self-harm wording gap (section 3). Pregnancy/chest-pain full-screen behaviour not individually verified in the app.

## 8. Not touched
Live Render service, live Supabase "Rohini AI", any paid model call, the locked eval set, the old project outside `v2/`.
