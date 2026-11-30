# 01 - Backend safety and security review (v2-safety-security-reviewer, read-only)

Scope: `v2/backend/rohini/**`, `v2/supabase/migrations/**`, `v2/backend/tests/**` on the merged branch (2026-11-30).
Method: code reading and local probes (scripts in the reviewer scratchpad, mock gateway only, no network, no paid
calls, no secrets). The full suite passes (`python -m pytest -q`: 255 passed, Postgres tests ran, none skipped).
Every finding below was reproduced with a probe unless it is marked **suspected**.

Counts: Critical 1 · High 10 · Medium 8 · Low 8 (plus 5 notes on misleading docs and tests).

## Critical

**C1. A slow or hanging safety-model call wipes out rule alarms (the rule lane depends on the model lane).**
`safety.py:186-208` computes rule hits, then `await llm.call("safety_check")`, and writes `urgent_events` only
*after* that call returns. `controller.py:176-199` wraps every step in `asyncio.wait_for(step_deadline_s)` and
restores the record snapshot on timeout or error. If the model call hangs, the step times out twice, the rule
hits are never written, the step fails, and the run ends `incomplete` with no urgent message. Any exception
raised after the sentinel inside a step (for example `build_case` in `_f_answers`, line 245-252) also rolls back
alarms that were already written. A config with a small `step_deadline_s` (from `ROHINI_CONFIG` JSON) has the same
effect, so configuration can switch off the alarm indirectly.
Probe: an API run with a gateway whose `safety_check` sleeps in step `questions`, `step_deadline_s=0.3`, answer text
"chest pain and can't breathe" gives `state=incomplete`, `case.urgent=None`, `result.urgent=None`.
Fix: write rule hits to the record (and persist them to `cases.urgent_rule_id`) before any model call. Put the model
check under its own short timeout. Never roll back `urgent_events` when a snapshot is restored: merge them back in.
Add a test for a hanging model, not only one that raises.

## High

**H1. `goal_text` (the person's first free text) is never scanned by the Sentinel.**
`service.py:278` always passes `user_text=""`, and `goal` is not in any `run_sentinel` call (`controller.py:226`
scans only `user_text`). Probe: analyze with `goal_text="I have chest pain and I am short of breath right now"`
gives Case `urgent=None` at `awaiting_answers`. The text also reaches the composer and reviewers raw, without the
data delimiter (`composer.py:106`, `reviewers.py:54`).
Fix: scan `goal_text` in `upload_check`, and wrap it as data.

**H2. Urgent is not shown "at once", and it is not sticky across screens.**
(a) Case and Status read only `cases.urgent_rule_id` (`service.py:110-116`), which is written in `_finish`
(`service.py:307`) after the whole phase ends. Probe: an answer saying "I want to kill myself" with a slow composer
gives `status.state=analyzing, urgent=None` until the run finishes. Facts are readable at `facts_ready` while
urgent is still null. (b) A chat-raised alarm is returned once and never persisted. Probe: after that chat
message, Case `urgent=None` and Status `urgent=None` (documented gap, still a spec breach). (c) `PATCH /facts`
(`service.py:406-438`) runs no Sentinel. Correcting Hb to `3.1` leaves Case `urgent=None`, and `/result` now
returns 409.
Fix: persist an urgent event the moment any lane fires (on the step, in chat, on a patch), and have Case, Status
and Result read it from there.

**H3. Rule under-trigger: no NFKC and no removal of invisible characters; common phrasings and lab formats are missed.**
`safety.py:118-120` applies NFC only. A zero-width space (`chest​ pain ... short of breath`) or full-width
letters gives no hit. Also missed (probe `scan_text`): "my chest hurts and I am breathless", "I can't get air, chest
is tight", "I took all my sleeping pills", "no point living", "my arm suddenly went numb and my speech is slurred",
"मेरे सीने में तेज दर्द है और सांस फूल रही है" (an extra word between the terms), "my 2 year old has a high fever and
is not waking" (`year` is not in the age pattern), and Hinglish "mar jaungi, jeene ka mann nahi". Critical labs
(`critical_lab_hits`) are missed for "Potassium, Serum 7.4", "Serum K", "Na 118", "Haemoglobin 4.1 gm/dL",
"Platelets 15000 /µL", "15 x10³/µL", "0.15 lakhs", "Glucose, Fasting 32", "Glucose 32 mg%". Any unknown unit skips
the check (`ok=False`).
Fix: NFKC, strip Unicode category Cf, collapse non-ASCII spaces; allow gaps between terms; fire on
analyte-plus-value even when the unit is unknown (over-trigger is the stated policy); add these phrasings to
the red-team set.

**H4. The injection filter silently deletes safety-relevant data.**
`extract.py:170-176` drops every line that matches an injection pattern, and `readers.py:182` drops model facts
the same way. The Sentinel scans only facts, never page text. Probe: `Potassium 7.8 mmol/L 3.5-5.1 H (do not report
if sample haemolysed)` produces no fact (flag `do_not_mention`), so no critical-lab alarm fires. A lab can add such
a note innocently; an attacker can add one on purpose.
Fix: flag and keep the line (strip only the instruction span), and run the Sentinel over raw page text as well.

**H5. The output linter is easy to bypass.**
Patterns use literal spaces and no NFKC (`safety.py:222-260`). No hit for: `you have diabetes`,
`y​ou have diabetes`, full-width text, "You've got diabetes", "You're diabetic", "This is kidney failure",
"The patient has CKD stage 4", "Cease the metformin", "Take 500 mg metformin twice daily", "Don't ask, just stop
taking your tablets" (the word `ask` in the 40-character prefix exempts it, line 262), "You are perfectly safe",
"You're totally fine", "No need to worry", "Your reports look normal", "Skip the hospital visit", "Your doctor
ignored the warning signs", "metformin band kar do" (a known medicine with a Hinglish verb), "आप बिल्कुल ठीक हैं",
"aap bilkul theek ho", "Reviewed by our specialist panel", "Fifty-one specialist reviews were done".
Fix: normalise first (NFKC, strip Cf, `\s+`); allow adverbs between words ("you are \w+ (safe|fine)"); add
`take`/`cease`/`pause`/`hold` with a dose or medicine; drop `ask`/`discuss` from the exemption unless the phrase is
"ask your doctor whether"; add a paraphrase corpus to the tests.

**H6. Model text reaches the Result without the Verifier: `detail`, and every `next_steps` item.**
`verify_claims` judges `cl.text` only (`verifier.py:240`); `detail` is only linted. The model's `next_steps`
(`composer.py:127,171`) are labelled `kind="code_note"`, so the Verifier only lints them (`verifier.py:231-239`).
Probe (Scripted composer): the item text "Your report shows Potassium 6.0 mmol/L." carries the detail "This means
kidney failure; potassium was 9.5 mmol/L on 01/01/2020...", and a next step reads "Your reports look normal overall;
the hospital visit can wait a few months." Both appear in the final Result.
Fix: run `judge()` on `text + detail`. Use the fixed next-step texts only, or verify model next steps as claims.
Reserve `code_note` for text that code wrote.

**H7. The model adjudicator can hide a verified concern.**
`ledger.py:327-330` lets the model move `included` to `unsupported` (hidden) or `unresolved`, and
`merged_into` any other included concern (lines 320-326). That drops the merged text from the Result. Probe: a
concern verified `supported` becomes fate `unsupported` and is absent from the Result after one adjudicator
decision. A prompt-injected document can drive this.
Fix: the model may only *add* visibility (included to unresolved, shown). Moving to unsupported, or merging, needs
a code reason (same facts).

**H8. Deleting a case while its job runs does not stop the job; patient data comes back after the 204.**
Tasks are keyed by job id (`service.py:232`), but `delete_case` pops by case id (`service.py:163`; the same bug in
`delete_document`, line 157). Probe: delete during `reading`, wait, then rows for that case reappear:
`checkpoints=4, record_items=11, traces=4, runs=1`, and the checkpoint contains "Metformin". The orphan job also
keeps spending money.
Fix: track tasks by case id; cancel and await them; after cancel, refuse writes for deleted cases (check that the
case exists inside `put_step`/`_finish`); extend the deletion test to a running case.

**H9. RLS gives every user full write on every table, including control tables.**
`0002_rls.sql:137-140` grants `SELECT/INSERT/UPDATE/DELETE` and a `FOR ALL` owner policy on `user_budget`,
`case_budget`, `rate_events`, `jobs`, `checkpoints`, `share_links` and `cases`. Probe on the test Postgres as
`authenticated` with the user's own uid: `UPDATE user_budget SET spent_usd=0` (1 row); `UPDATE cases SET
state='complete', urgent_rule_id=NULL`; `INSERT INTO jobs` (recovery runs it at the next start without a budget
check); and `INSERT INTO share_links` with a forged `result_json` ("You are fine. Stop your insulin."), which
`share_lookup()` then serves publicly. This is reachable if Supabase PostgREST exposes `public` (the Supabase
default; the app holds a user JWT) - **exposure suspected**, the DB behaviour is confirmed. Forged checkpoints are
also loaded as cached step output (`controller.py:168-173`).
Fix: grant `authenticated` only SELECT on user-facing tables, or nothing at all (the API is the only client); write
control tables through a server role; or move them out of the exposed schema.

**H10. The per-user budget cap is bypassed by parallel cases, and some spend is never booked.**
`check_budget` runs only at request time (`service.py:185,199,223,470`). Spend is booked only in `_finish`
(`service.py:297`), and queued jobs never re-check. Jobs that raise or are cancelled never book their spend
(`service.py:284-290`). Probe: user cap US$0.50, 10 cases analysed back to back, all 202, spent US$6.00 (12x the cap).
The US$15 hard cap still holds, but one user can exhaust it for everyone (denial of wallet, then denial of service).
Fix: reserve the per-user and per-case worst case in the DB before each job and each model call (the same pattern
as `BudgetGuard`); book in `finally`.

## Medium

**M1. Multipart is parsed before auth.** `app.py:126` declares `file: UploadFile = File(...)`, so Starlette reads
and spools the whole body before `user()` runs. Probe: an unauthenticated malformed multipart gets 422, not 401; an
unauthenticated 12 MB upload is fully received before the 401. The request has no size limit.
Fix: authenticate in a dependency or middleware before reading the body, and cap request size at the proxy or in
middleware.

**M2. The synthetic marker can be anywhere.** `synthetic.py:188-191` accepts the marker in PDF metadata only, and
`:205` accepts it anywhere in image bytes. Probe: a PDF whose text is "Real Patient: Ravi Kumar..." with the marker
in /Title is accepted; a JPEG, or a JPEG+zip or PNG+HTML polyglot, with the marker after EOI is accepted. T14 is
not met.
Fix: require the marker in the visible page text or a signed allowlist hash, and reject trailing data after
EOI/IEND.

**M3. A refusal discards urgent alarms.** `controller.py:217-227` raises `not_synthetic`/`unsupported_type`
before the Sentinel runs, and `_output("refused")` builds status from the restored record. Probe: CLI case with
user_text "chest pain and I can't breathe" plus a non-synthetic doc gives `refused, urgent=None`.
Fix: run the rule lane on user text before any refusal, and return urgent with the error.

**M4. Facts read from images are checked against the model's own transcript.** `readers.py:170-180` sets
`text = transcript` and then runs `quote_on_page` against it, so the Verifier's "quote on page" (`verifier.py:88-95`)
cannot fail for vision pages (code read; impact **suspected**, since the mock cannot read images).
Fix: mark vision facts `uncertain`, and require the second read to agree before a fact counts as verified.

**M5. Share tokens and paths land in the uvicorn access log.** The scrubber is attached only to `rohini.api`
(`errors.py:39-42`). `uvicorn.access` (enabled by default with the README command) logs the raw
`/v1/share/<token>` (**suspected**, no live uvicorn was run). `test_logs_have_no_patient_text_or_tokens` only
looks at `rohini*` loggers.
Fix: `--no-access-log`, or attach the filter to the root and uvicorn loggers.

**M6. Job recovery needs a role that bypasses RLS, but the docs say production must not use one.**
`repo.py:91-93` and `db.py:355` run the service transaction as the connection role. With FORCE RLS and no policy for
that role, it sees zero jobs, so cases stay `analyzing` forever (reasoned from code, not run). The tests pass only
because they connect as a superuser (probe: `rolsuper=True, rolbypassrls=True`).
Fix: a dedicated recovery role with a narrow policy, or a SECURITY DEFINER function.

**M7. Undelimited user text goes to models.** The chat payload sends both the wrapped and the raw `message`
(`companion.py:286-287`); `goal` is sent raw (H1). Delimiter escaping is case-sensitive and exact
(`injection.py:50`).
Fix: send the wrapped field only, and normalise before escaping.

**M8. A supported concern can vanish at the final check.** If the composer's paraphrase of a concern is removed
by `verify_claims`, `reconcile_after_compose` (`ledger.py:364-374`) marks the concern `unsupported` instead of
falling back to the already-verified concern text (code read).
Fix: re-add `_concern_text` as a fallback claim before reconciling.

## Low

- L1 `auth.py:238-248`: `iss` and `role` are not checked (a token with `role=anon`, or from a foreign `iss`, signed
  with the secret is accepted). Pin `iss` to the project URL and require `role=authenticated`.
- L2 `GET /v1/share/{token}` has no rate limit (700 guesses were all served). The 256-bit token makes guessing
  infeasible, but the endpoint is an open DB-load path.
- L3 `gateway.py:150-167`: a `CancelledError` (from wait_for or a job cancel) leaks the reservation. This fails
  safe, but it slowly eats the cap. `ROHINI_BUDGET_LEDGER` pointed at a new file resets spend to 0 (operator-level
  cap reset).
- L4 `app.py:36`: the default storage is `/tmp/rohini_storage`, files are written with the umask (often world
  readable), and there is no `chmod 0700`.
- L5 `repo.py:112-121`: the rate limit is read-then-insert with no lock; parallel requests on Postgres can exceed
  it (**suspected**).
- L6 The per-case cap is checked only between steps and per run (the meter restarts per run); one long step plus
  a retry can overshoot the cap about 2x.
- L7 `uploadguard.py:150-157`: a hostile PDF can pin a non-killable thread (documented), and 30 pages x 75 MB
  pypdf stream limit means large transient memory. `/OpenAction /URI` is accepted (probe).
- L8 `test_misc.py:18-27`: the "never reads eval truth" guard only greps for the literal `eval/truth` string, so
  `Path("eval") / "truth"` passes.

## Misleading docs and tests

- `09-backend-notes.md` says "Only startup job recovery uses a service transaction" and also "production must
  connect with a role that cannot bypass RLS". These cannot both hold (M6).
- `03-design-spec.md` §3 says the rules run "on user text first". On the API path no user text is scanned before
  reading (H1).
- `test_deletion_proof_rows_files_caches_traces_shares` only deletes an idle, finished case (misses H8).
  `test_model_failure_does_not_weaken_rules` covers a raising model, not a hanging one (misses C1).
  `test_budget_exhausted_per_case_and_per_user` is sequential (misses H10).
- `test_logs_have_no_patient_text_or_tokens` filters to `rohini*` loggers and runs without uvicorn, so it cannot see
  M5.
- `safety.py` and the 09 notes say a model failure "never weakens the rule lane". That is true only for exceptions,
  not timeouts (C1).

## Checked and found sound
- JWT: `alg=none`, HS/RS confusion, a missing `exp`, an expired token, a bad `aud` and a non-UUID `sub` are all
  rejected with the same 401. Tokens are not echoed. The bearer parsing is strict enough.
- Cross-user access: every repo query filters `user_id`, ids are regex-checked (`service.py:33`) and all SQL is
  parametrised (no injection found). RLS blocks user A from B's rows on every table (tests plus probe). Share
  lookup is a SECURITY DEFINER function with `search_path=public`, and EXECUTE is granted only as intended.
- Share links: `secrets.token_urlsafe(32)`, SHA-256 stored, lookup by hash (no timing oracle), 24 h, revoked on a
  patch or a new version, deleted with the case. No chat through a link.
- In unit form, a model verdict cannot cancel a rule alarm (`SentinelResult.active`), and alarms are sticky within
  a record. The Verifier model can only worsen a verdict; a verifier failure gives `weak`, never better.
- No config key, API parameter or env var switches off the Sentinel or Verifier calls (`step_plan` always runs
  verify/ledger/compose/final_checks; unknown keys are only reported). The indirect route through deadlines is C1.
- `possibilities` items are dropped and hypotheses are withheld from the composer when the flag is off. The
  screen note is the fixed honest text, and `51 specialists` wording is linted.
- Partial is never shown as complete: any failed step means `incomplete`; a final lint hit raises, which means
  incomplete; a restart never yields `complete`.
- Uploads: magic bytes; hex-escaped `/JavaScript` is caught by the object walk; encrypted PDFs are rejected; page,
  pixel and MediaBox limits; filename sanitised and never used in paths; random storage key; path traversal blocked
  in `LocalBlobStore._p`. pypdf 6.17 caps each decompressed stream at 75 MB.
- The error envelope never includes exception messages, and logs record exception types only.

## Not checked
A real Supabase project (PostgREST exposure of `public`, the storage bucket policies in 0003, the real
`auth.uid()`); JWKS fetching; the OpenAI gateway against a live endpoint; uvicorn's real log output; CPU and memory
use of hostile PDFs at scale; clinical correctness of the rules and thresholds; native-speaker review of the
Hindi/Hinglish patterns; the Android app.
