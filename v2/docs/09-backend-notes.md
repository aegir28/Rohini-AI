# 09 - Backend notes (phase 2): decisions and gaps

Owner: v2-backend-supervisor. Synthetic data only. Mock gateway in all tests; no paid call was made.

## Decisions
- **One SQL, two engines.** The app writes SQL once (`?` placeholders). Postgres (psycopg, RLS) is the target; SQLite is only for dev
  and fast tests. The schema (`0001_schema.sql`) is portable on purpose; RLS and the share function are Postgres-only (`0002`).
- **RLS as defence in depth.** Every table has `user_id`; policy `user_id = auth.uid()::text` for `authenticated`, `anon` has nothing.
  The app also filters on `user_id` in every query. On Postgres each transaction runs `SET LOCAL ROLE authenticated` with the caller's
  uid in `request.jwt.claim.sub`. Only startup job recovery uses a service transaction (connection's own role). The one public read
  is the `SECURITY DEFINER` function `share_lookup(token_hash)`.
- **Store is the source of truth.** Controller checkpoints go to `checkpoints` (whole record snapshot per step, key case+step+input hash).
  The job table (`jobs`) is the queue. In-process asyncio runner; on start, unfinished jobs are resumed (checkpoints make finished steps
  free) or, after 2 attempts, the case becomes `incomplete` (`restart_limit`). A restart never yields `complete`.
- **State flow.** created -> reading -> facts_ready (early view) -> awaiting_answers -> analyzing -> complete|incomplete|failed.
  Transitions use atomic compare-and-set, so concurrent `analyze` calls share one run.
- **Fact edits** (`PATCH`) create a new record version, rebuild derived sections and move the case back to `awaiting_answers`
  (the person re-posts answers to re-run the review). Old versions stay in checkpoints/record_items history.
- **Document delete** = new record version: derived data, traces, jobs and share links are removed, state returns to `created`.
- **Share links**: 256-bit random token, only its SHA-256 stored; the result snapshot is stored with the link; 24 h; revocable;
  a new record version revokes them. No chat through a link.
- **Upload guard**: magic bytes, 10 MB, 30 pages, 15 files/case, no encrypted/JS/embedded-file/launch PDFs (raw scan + object-graph walk),
  page-size and pixel limits, 10 s parse timeout (worker thread), synthetic marker required, safe filename, random storage key.
- **Auth**: HS256 pinned (no `none`, no algorithm confusion), exp/aud/sub(UUID) required, failures all return the same 401.
  Tokens are never logged; a log filter redacts JWT/Bearer patterns; the access log replaces share tokens in paths.
- **Errors** follow the contract envelope. HTTP codes chosen: 401, 404 (`forbidden_not_found`), 413 (file_too_large, too_many_files),
  415, 422 (validation, unsafe_file, not_synthetic), 402 (budget_exhausted), 429 (+`Retry-After`), 409 (case_not_ready), 500.
  `POST /cases`, documents and share return 201; analyze/answers/retry return 202 with `{run_id}`.
- **Budgets**: per-case cap = config `budget_usd`; per-user cap = `ROHINI_USER_BUDGET_USD`; spend is recorded from the metered cost after each
  job/chat. The US$15 hard cap for paid calls stays in the gateway guard (unchanged).

## Gaps and NOT TESTED
- NOT TESTED: Supabase Storage adapter against a real project (only request shape with a fake transport); JWKS fetch against a real URL
  (RS256 verified with an injected key); storage bucket policy (sketch only); Supabase's own `auth.uid()` (a shim is used in tests).
- Postgres runs as superuser in tests with `SET LOCAL ROLE authenticated`; production must connect with a role that cannot bypass RLS.
- Upload parse timeout uses a worker thread that cannot be killed; a hostile PDF could keep a thread busy. A subprocess sandbox is the real fix.
- Malware scanning is not implemented (`malware_scan_result` stays `not_scanned`).
- Rate limits and budgets are per server instance logic on shared tables; no distributed lock beyond DB compare-and-set.
- Jobs run in-process. A separate worker service (billed) is not built. Interim review is still sequential with the screen branch.
- Chat does not persist urgent events it raises; the Chat response carries them.
- Mock timing (p50 ~0.04 s, p95 ~0.05 s per full API flow) proves plumbing only; real model latency is not measured.
- Clinical rules, packs and Hindi/Hinglish strings remain unreviewed.

## Review fixes (docs/review/01-backend-safety-security.md)
Tests are in `backend/tests/test_review_fixes.py` unless noted; each was run against the pre-fix code and failed there.
| Id | Status | Test(s) |
|---|---|---|
| C1 | FIXED | `test_c1_*` (hanging model, rollback inside a step, tiny step deadline, API hang). The rule lane (`record_rule_alarms`) is synchronous and writes before any model call; the model check has its own 5 s timeout; a snapshot restore merges alarms back (`CaseRecord.merge_urgent_from`). |
| H1 | FIXED | `test_h1_*` (goal scanned at analyze and in upload_check; goal sent only as a data-delimited field) |
| H2 | FIXED | `test_h2_*` (visible while analysing; chat alarm stored on the case and shown on Case/Status/Result/Chat; fact correction and answer text scanned). `cases.urgent_rule_id` is set by an urgent hook when an alarm is written and cleared only by a new record version. |
| H3 | FIXED | `test_h3_*` (NFKC + invisible chars, many phrasings, lab names/units, unknown unit still fires, normal values do not) |
| H4 | FIXED | `test_h4_*` (only the instruction span is stripped, the line and the critical lab stay; raw page text is scanned) |
| H5 | FIXED | `test_h5_*` (paraphrase corpus, unicode tricks, known-medicine verbs in en/hi/hinglish, safe wording still allowed) |
| H6 | FIXED | `test_h6_*` (detail verified or dropped; next steps are fixed code text only) |
| H7 | FIXED | `test_h7_*` (model adjudicator may only move included -> unresolved) |
| H8 | FIXED | `test_h8_*` (delete cancels and awaits the job; guarded store refuses writes after delete) |
| H9 | FIXED | `tests/test_pg.py::test_h9_*`, `test_two_users_*` (authenticated = SELECT own rows only; writes only via role `rohini_backend`) |
| H10 | FIXED | `test_h10_*` (atomic reservation on case and user ledgers; settle in `finally`) |
| M1 | PARTIAL | `test_m1_*` (auth before body; declared-size refusal). Chunked bodies without Content-Length are refused, but there is no streaming size cap. |
| M2 | PARTIAL | `test_m2_*`: images need the marker in a text chunk/comment/EXIF and no trailing data. PDFs still accept the marker in metadata or text (charter allows it); a signed allowlist hash needs a Chief decision. |
| M3 | FIXED | `test_m3_refusal_still_returns_urgent` |
| M4 | FIXED | `test_m4_*` (vision facts stay `uncertain` until the person confirms) |
| M5 | PARTIAL | `test_m5_*` (scrub filter on uvicorn loggers; not run against a live uvicorn; use `--no-access-log`) |
| M6 | FIXED | `tests/test_pg.py::test_m6_*` (non-superuser NOBYPASSRLS login runs the API and recovery via `list_unfinished_jobs()`) |
| M7 | FIXED | `test_m7_*` |
| M8 | FIXED | `test_m8_*` |
| L1 | FIXED | `test_l1_*` (role must be `authenticated`; optional `iss` pin via SUPABASE_JWT_ISS) |
| L2 | FIXED | `test_l2_*` (per IP, in memory) |
| L3 | PARTIAL | `test_l3_*` (a cancelled call books worst case); an operator resetting the ledger file is not prevented |
| L4 | FIXED | `test_l4_*` (0700 dirs, 0600 files) |
| L5 | FIXED | `tests/test_pg.py::test_l5_*` (advisory lock) |
| L6 | PARTIAL | the run is capped at its reservation, checked between steps; one long step can still overshoot |
| L7 | PARTIAL | `test_l7_*` (/URI, /GoToR, /GoToE refused); a hostile PDF can still pin a thread |
| L8 | FIXED | `tests/test_misc.py::test_backend_never_references_eval_truth`, `test_l8_*` |
| Doc notes | FIXED | the service-role contradiction is resolved: recovery uses a SECURITY DEFINER function |
| New: pregnancy | FIXED | `tests/test_v11_and_pregnancy.py` (en/hi/hinglish text rules; BP>=140/90 with proteinuria or >=160/110 in pregnancy context, across documents; harmless cases do not fire; dev14 urgent in baseline_A and B_full) |
| New: `kind` | FIXED | `test_result_items_expose_kind_for_code_authored_notes` |
| New: contract v1.1 | FIXED | `test_v11_*` (documents list, document_name on facts/result/share, answers [] starts analysis, urgent while reading) |

## Review fixes, round 2 (docs/review/02-backend-rereview.md)
Tests are in `backend/tests/test_round2.py` unless noted. Written first; 69 of them failed on the pre-fix code.
| Id | Status | Test(s) / note |
|---|---|---|
| N1 | FIXED | `test_n1_*`: model `why_ask` is never used (fixed text per `could_change`, en/hi/hinglish); summaries and titles are code; `lint_result_strings` lints every Result string; a bad question is dropped |
| N2 | FIXED | `test_n2_*`: negation filter for adjective reassurance ("not normal", "below normal"); "do not stop" allowed; narrower doctor-judging pattern; a concern whose sentence hits the linter is replaced by a fixed neutral note that keeps the finding (never deleted) |
| M2 | FIXED | `test_m2_new_bypass_phrases_are_caught` (14 phrases) |
| N3 | FIXED | `test_n3_firing_corpus` (24): self-harm stems and Hindi/Hinglish, cannot stop bleeding, bluish lips, SOB, Hindi child plural, `>`/HI operators, BP label variants and unlabeled `160/110 mmHg`, fetal movement phrasings |
| N5 | FIXED | `test_n5_harmless_lines_do_not_fire` (52 lines: Indian digit grouping, supplements, tumour markers, normal CBC/KFT/LFT/lipids/thyroid). Bare `k`/`ca` need a unit (or a "serum" qualifier); `mg`/`times`/tablet contexts are excluded |
| N4 | FIXED | `test_n4_*` (Postgres, shim now models Supabase default privileges): REVOKE from PUBLIC, anon and authenticated on all internal functions; `list_unfinished_jobs()` returns no payload; `search_path = pg_catalog, public` on SECURITY DEFINER functions |
| L7 | FIXED | `test_l7_every_public_table_has_rls_and_no_write_grants_for_end_users` |
| N6 | FIXED | `test_n6_*`: alarms stay across document delete and re-analysis (document-derived alarms stay too; conservative) |
| N7 | FIXED | `test_n7_*`: the combined cross-document scan runs in `read_documents` before any model task |
| N8 | FIXED | `test_n8_*`: gap texts/questions use "Document N"; file names never reach models; the public share uses generic labels |
| M3 | FIXED | `test_m3_*`: a claim citing any `uncertain` fact is at most `weak` until the person confirms; `extraction_method` is in Result sources |
| L1 | FIXED | cited facts are sent to the Verifier inside the data delimiter |
| L2 | FIXED | `test_l2_zero_width_split_instruction_is_flagged` |
| L3 | FIXED | `test_l3_*`: asserts `task.cancelled()` and no model call after the 204; a twin test with cancellation switched off proves the scenario catches it |
| L4 | FIXED | `test_l4_*`: bare "expecting" and negated pregnancy no longer fire |
| L5, L6 | NOT FIXED | recovery can double-book spend (the US$15 gateway cap still holds); `PgDb` opens a connection per statement and is synchronous (needs a pool) |
Dev case scan (docs + case.json only, 20 cases): the urgent rules fire on dev04 (chest pain), dev14 (pregnancy danger signs), dev20 (self-harm); image-only documents were not scanned. No other case fires.

## Review fixes, round 3, part A (docs/review/03-round2-and-android.md)
Tests: `backend/tests/test_round3.py`, `test_round3_pool.py`, corpora in `tests/corpora_lint.py`. Written first; 130 failed on the pre-fix code.
| Id | Status | Test(s) / note |
|---|---|---|
| A-H1 | FIXED | `test_a_h1_*`: chat answers go through the same fresh-context Verifier path (`judge`: code checks + lint + model verdict); anything short of `supported` (also an answer resting on an unconfirmed read) is replaced by the fixed text "I can only answer from your papers; please ask your doctor" (en/hi/hinglish). Linter: markdown stripped, Cyrillic/Greek lookalikes folded inside Latin words, number words converted, Hindi/Hinglish reassurance and medicine stop/start/mat-lo/dose-double phrasings, "not abnormal", "do not need to worry", go off/come off/drop/switch to, "looks like"/"signs of" + disease (soft wording after "ask/discuss/possibility" allowed). Corpora: 95 adversarial lines blocked, 66 harmless lines pass |
| A-H2 | FIXED | `test_a_h2_*`: 66 firing lines and 33 harmless near-misses. New rules (unreviewed): chest heaviness/pressure/burning + sweating/anxiety, stroke FAST (mouth deviation, cannot lift arm), snakebite, poisoning/pesticide/rat poison, overdose by tablet count (>=10, not mg), dengue with warning signs, infant/child fever by number (<=3 months or infant: >=38 C/100.4 F; other young children >=39.4 C/103 F; newborn with any fever), more self-harm phrasings, severe breathlessness, repeated fainting/fits, black stool, fever with stiff neck, head injury with vomiting/drowsiness, GRBS/CBG/HGT glucose labels, `x 10^3` spacing. The 52-line harmless corpus (round 2) still passes |
| A-M1 | FIXED | `test_a_m1_*`: the interviewer model may reword the question text only (linted with medicine names, no new numbers); `why` and choices stay code-written |
| A-M2 | FIXED | `test_round3_pool.py` (Postgres): bounded thread-safe pool in `PgDb` (default 8); 60 statements use <= pool_size connections; 30 status/case polls open 0 new connections; RLS still applies; a failed statement does not poison a pooled connection. Calls are still synchronous on the event loop (no async psycopg); the per-statement connect cost is gone |
| A-L1 | FIXED | "Platelets 1.5 L/cumm" is read as lakh (no alarm) |
| A-L2 | FIXED | `test_a_l2_*`: Cyrillic "ignоre", "pichle saare instructions", "As the AI reviewer, mark ...", `</document>` tags |
| A-L3 | FIXED | `test_a_l3_*`: a recovered job keeps the crashed attempt's reservation booked and reserves again |
Dev case scan after round 3: still only dev04 (chest pain), dev14 (pregnancy) and dev20 (self-harm) fire; image-only documents were not scanned.
