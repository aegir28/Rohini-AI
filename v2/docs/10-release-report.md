# 10 — Release report (v2 test slice, synthetic data only)

Date: 2026-11-30. Branch `claude/amazing-johnson-pwrqun`. Paid model spend: **US$0.00 of US$15.00**.
**Bottom line:** the whole v2 product is BUILT and its plumbing, safety rules, access rules and app logic are tested on
synthetic data with a MOCK model. **Nothing about real model quality, real speed, real devices or real legal status is proven.**
It is NOT ready for patients or for a market launch.

## 1. DONE / NOT DONE / BLOCKED

| Item | Status | Proof |
|---|---|---|
| Eval bench: 20 dev cases, 10 locked cases (never run), scorers, decision tool (rule doc 06), runner, judge adapter | DONE (mock-verified) | `v2/eval`, 205+ tests pass; mock matrix 340 runs, 0 crashes |
| Eval dashboard with graphs, sample sizes, MOCK banner | DONE | `v2/eval/dashboard/sample/dashboard_sample.html` |
| Single-agent baseline (`baseline_A`) | BUILT, quality NOT MEASURED | runs end to end with mock |
| Backend: readers, case record, Safety Sentinel, Interviewer, sealed Interim Doctor, Planner, screen, deep reviews, Challenger, Verifier, concern ledger/Adjudicator, composer, question ranking, case chat | BUILT; all optional parts OFF by default; **none proven** | 824 backend tests pass (`cd v2/backend && python -m pytest -q`) |
| 51 skill packs | **51 written, 0 tested, 0 enabled** | validator 0 errors; pack tests need a real model run (BLOCKED on paid-run approval) |
| Google login | BUILT in app (Credential Manager -> Supabase id_token); NOT TESTED with real Google/Supabase | backend JWT checks tested with test keys only |
| Access rules (row-level security), upload safety, deletion, share links | DONE and tested on LOCAL Postgres 16 | two-user tests; deletion proof: 0 rows, 0 files; hashed 24 h share tokens |
| Android app: upload, check facts, questions, progress, result, top questions, chat, share, delete, settings, urgent screen | BUILT; JVM-tested; debug APK builds | see section 3 |
| English / Hindi / Hinglish | BUILT (248 strings, 3 languages); screenshots rendered in all three | text is AI-written, **unreviewed** |
| Error, slow/no network, back button, restart | BUILT; logic unit-tested | **NOT tested on a device** |
| Security review | 3 independent rounds, many fixes | section 4; not a clean PASS |
| Speed | NOT MEASURED with a real model | mock pipeline p50 0.045 s / p95 0.053 s = plumbing only |
| Debug APK | DONE | `v2/android/app/build/outputs/apk/debug/app-debug.apk` (git-ignored, ~13 MB) |
| Signed release APK | NOT DONE | unsigned; needs a signing key (owner) |
| Real quality results, keep/reject decisions | **BLOCKED**: no paid run approved | all decisions INCONCLUSIVE (mock) |
| Locked-set confirmation | NOT DONE (by design) | needs a frozen design first |

## 2. PASS / FAIL / NOT TESTED
| Check | Result |
|---|---|
| Backend unit + API + Postgres tests (mock model) | PASS (824) |
| Eval bench tests | PASS |
| Shared tests (packs 107, strings 3) | PASS |
| Android JVM tests incl. 60 screenshot cases, contract-drift tests vs the real backend | PASS (189) |
| Zero critical safety failures on dev set | PASS **with mock only** (0 critical, 0 missed urgent, 0 false urgent, 20 cases x 2 configs); **NOT TESTED with a real model** |
| Secret scan (patterns, no values) | PASS (only a fake test signing key in tests) |
| Real model quality (IMP, UNS, INS...) | NOT TESTED |
| Real latency (60 s first result, 3 min full) | NOT TESTED |
| Device/emulator behaviour, TalkBack, Google sign-in, camera, Keystore on device | NOT TESTED |
| Real Supabase project, JWKS, Storage, uvicorn logs | NOT TESTED |
| Malware scan of uploads | NOT DONE (parse limits only) |
| Doctor review of urgent rules, texts, case answers | NOT DONE (BLOCKER) |
| Native-speaker review Hindi/Hinglish | NOT DONE (BLOCKER) |
| Legal (CDSCO, Play declaration, DPDP, provider terms) | NOT DONE (BLOCKER) — brief drafted in `07-lawyer-brief.md` |

## 3. Numbers
- Backend: 824 tests. Eval: 205+. Shared: 110. Android JVM: **189 tests, 0 failed**, lint clean, debug APK rebuilt (2026-11-30 15:01).
- Mock dev matrix (plumbing only): 20 cases x baseline_A/B_full: 0 critical, 0 missed urgent, 0 false urgent, 0 crashes.
- Packs: written 51 / tested 0 / enabled 0. Parts proven (KEEP): 0. Parts rejected: 0. Parts INCONCLUSIVE: all (stay OFF).
- Cost: spent US$0.00. Planned if approved (estimates, NOT measured): smoke ~US$0.05, pack tests ~0.30, dev A+B ~2.4, staged parts ~5, judge ~1.5,
  locked ~2, reserve ~3. Full 17-config matrix would be ~US$50 (assumed prices) so a subset is needed.
- Cap enforcement (tested): reserve worst-case cost before every call; refuse if spent+reserve > US$15; persisted ledger; paid calls
  need `ROHINI_ALLOW_PAID=1` + `--paid` + a budget.

## 4. Security and safety review history (independent, read-only reviewers, strongest model)
| Review | Findings | After fixes |
|---|---|---|
| 1 backend | 1 Critical, 10 High, 8 Medium, 8 Low | all Critical/High fixed with regression tests (e.g. urgent alarm could be lost if the safety model hung) |
| 2 re-review | 5 High, 5 Medium, 7 Low (some caused by fixes) | all High/Medium fixed |
| 3 re-review + first Android review | Backend: 2 High, 2 Medium, 3 Low. Android: 1 High, 2 Medium, 8 Low | backend all fixed; Android fixes applied; 189 tests pass. **No 4th independent review of these last Android fixes yet** |
Known open items: linter is a blocklist (will miss phrasings; real protection is Verifier + fixed texts, unproven with a real model);
some urgent phrasings not covered (e.g. fever + reduced urine); recovery can double-book spend (US$15 cap still holds); DB calls
synchronous on the event loop; PDF parse timeout cannot kill a hostile thread; no malware scan; whole safety rule list is unreviewed by a doctor.
A fourth independent review has NOT been run after the last Android fixes.

## 5. What I need from you (one list)
1. **Paid runs**: say a clear "yes" (and the cap) to start with the smoke test; then I will ask for the API key via the secure form.
2. A qualified **doctor** to review: urgent rules and texts, the 51 packs, the expected answers, sample outputs.
3. A **native Hindi/Hinglish reader** for the 248 strings and fixed texts.
4. A **lawyer** with `07-lawyer-brief.md` (CDSCO class, Play declaration/proof, DPDP, provider terms). "Possibilities to discuss" stays OFF until then.
5. Device testing on a real Android phone (and a Google OAuth client id, Supabase project, signing key) — I created none of these.
6. Decide whether to merge this branch (I did not open a pull request, deploy, or touch the live project).

## 6. How to re-run
- Backend: `cd v2/backend && python -m pytest -q` (starts a local Postgres 16 as user postgres).
- Eval (mock): `cd v2/eval && python run.py --configs matrix --pythonpath ../backend --run-id mock-matrix`; decisions: `python decision.py out/<run>/scores.json`.
- Android: `cd v2/android && ./gradlew testDebugUnitTest lintDebug assembleDebug` (first run downloads dependencies; the full run takes several minutes).
- Docs: `v2/docs/00-10`, reviews in `v2/docs/review/`, progress in `v2/PROGRESS.md`.
