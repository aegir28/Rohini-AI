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
