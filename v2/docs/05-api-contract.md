# 05 — API contract v1 (backend <-> Android). Source of truth for both sides.

Base path `/v1`. JSON. Auth: `Authorization: Bearer <Supabase access token>` on everything except `/v1/health` and
`/v1/share/{token}`. Languages: `en`, `hi`, `hinglish`. All user-facing text in responses is already in the case
language; the app translates only its own labels. Data is synthetic only in v2 (server refuses anything else).

## Case states
`created -> reading -> facts_ready -> awaiting_answers -> analyzing -> complete | incomplete | failed`
(`facts_ready` = early view is available, label it "review still running"; `awaiting_answers` only if questions exist.)

## Errors
`{"error":{"code":"<snake_case>","message_key":"err_<code>","retry_after_s":null|int}}` HTTP 4xx/5xx.
Codes: `unauthorized, forbidden_not_found (use 404 for other users' cases), file_too_large, too_many_files,
unsupported_type, unsafe_file, not_synthetic, budget_exhausted, rate_limited, case_not_ready, run_failed, validation`.

## Endpoints
| Method path | Body -> Response |
|---|---|
| GET /health | -> `{status:"ok", version}` |
| POST /cases | `{language}` -> Case |
| GET /cases | -> `[Case]` |
| GET /cases/{id} | -> Case |
| DELETE /cases/{id} | -> 204. Removes rows, files, caches, traces, share links. Next GET is 404. |
| POST /cases/{id}/documents | multipart `file` -> Document (limits: 10 MB, 30 pages, 15 files/case; pdf, png, jpg only) |
| DELETE /cases/{id}/documents/{docId} | -> 204 (starts new record version) |
| POST /cases/{id}/analyze | `{goal_text?}` -> `{run_id}` (202). Starts reading. |
| GET /cases/{id}/status | -> Status |
| GET /cases/{id}/facts | -> `[Fact]` |
| PATCH /cases/{id}/facts/{factId} | `{action:"confirm"|"correct"|"reject", name?, value?, unit?, date?}` -> `{record_version}` |
| GET /cases/{id}/questions | -> `[Question]` (max 5, first one is always the "what do you want decided" question) |
| POST /cases/{id}/answers | `{answers:[{question_id, choice_ids?:[], text?, skipped?:bool}]}` -> 202 (starts analysis) |
| GET /cases/{id}/result | -> Result, or 409 `case_not_ready` |
| POST /cases/{id}/retry | -> 202 (after `incomplete`/`failed`) |
| POST /cases/{id}/chat | `{message}` -> Chat |
| POST /cases/{id}/share | -> `{token, url, expires_at}` (24 h, revocable) |
| DELETE /cases/{id}/share/{token} | -> 204 |
| GET /share/{token} | no auth -> Result (read-only, no chat) |

## Shapes
Case: `{id, language, state, record_version, document_count, created_at, urgent: Urgent|null}`
Urgent: `{active:true, message:"<fixed approved text in case language>", rule_id}`. When active, the app shows it
at once, full screen, above everything, and keeps it visible on the result. Never dismissible into "you are safe".
Document: `{id, name, mime, pages, status:"queued|reading|read|failed", scan_quality:"good|poor"|null}`
Status: `{state, elapsed_s, review_running:bool, steps:[{name, status:"pending|running|done|skipped|failed", ms}], urgent:Urgent|null, message_key}`
 Step names (display keys `step_<name>`): `upload_check, reading, case_building, questions, interim_review, domain_screen, deep_review, challenge, verify, ledger, compose, final_checks`
 Steps switched off on the server appear as `skipped`.
Fact: `{id, kind, name, value, unit, ref_range, date, status:"verified|uncertain|user_reported", confidence, source:{document_id, page, exact_text}}`
Question: `{id, text, why, type:"single|multi|text", choices:[{id,label}], allow_skip:true}`
Result: `{case_version, language, completeness:"complete"|"incomplete", disclaimer, screen_note,
 sections:[{id, title, summary, items:[{id, text, detail|null, source_fact_ids:[], kind:"model|code_note"}]}],
 top_questions:[{id, text, why_ask, source_fact_ids:[], could_change:"urgency|understanding|tests|treatment_discussion"}],
 next_steps:[{id,text}], sources:[Fact.source + {fact_id}], urgent:Urgent|null}`
 Section ids (render in this order, hide empty): `attention, connections, changes, conflicts_missing, possibilities, next_steps`.
 `possibilities` is OFF by default and absent from results unless the server enables it.
 Simple view = section summaries + top_questions; "details" = items, sources one tap away.
Chat: `{answer, source_fact_ids:[], refused:bool, urgent:Urgent|null}`

## Fixed texts (source: shared/fixed_texts.json, doctor sign-off pending = UNREVIEWED)
Disclaimer, urgent-care message, screen note, "review still running" — in en/hi/hinglish. Android must display server
text where given and use these same keys for offline screens.

## v1.1 additions (Chief Supervisor decision, 2026-11-30)
- `GET /cases/{id}/documents` -> `[Document]` (lets the app list files and poll `Document.status`).
- `Fact.source` and every `Result.sources[]` entry carry `document_name` (original file name) next to `document_id`.
- `POST /cases/{id}/answers` with `{answers: []}` is valid and starts analysis (used when there are no questions or all are skipped).
- HTTP codes used (apps key on `error.code`, not the HTTP code): 201 create case/upload/share; 202 + `{run_id}` analyze/answers/retry;
  402 budget_exhausted; 413 file_too_large/too_many_files; 415 unsupported_type; 404 forbidden_not_found; 409 case_not_ready; 429 rate_limited.
- Urgent is present on Case, Status, Result and Chat at all times once raised, including while analysing, at `facts_ready`, and after
  an alarm raised in chat or by a fact correction (implemented; sticky until a new record version).
- Result items carry `kind`: `model` (written by a model, verified) or `code_note` (fixed text written by code, e.g. unreadable pages,
  document-instruction notice, next steps). Clients may style or skip `code_note` items; evaluators must not template-match them.
- Next steps are fixed code text only; model-written next steps are never shown.

## v1.2 clarifications (found by the contract-drift test, 2026-11-30)
- `Status.elapsed_s` is a JSON number (may be decimal). `Result.screen_note` is `string | null` (null when the domain screen did not run;
  the app then shows no note). `share.url` should be absolute when the server setting `public_base_url` is set; clients resolve a relative
  url against the API host. `retry` on a complete case returns 409 `case_not_ready`.
- (round 2) `Fact.source` and `Result.sources[]` may include `extraction_method` ("text_layer" | "vision" | ...); facts read from images are
  `uncertain` until the person confirms; model-written `why_ask` and next steps are replaced by fixed texts; the public share uses generic
  "Document N" labels in place of file names.
