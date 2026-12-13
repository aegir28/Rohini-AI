# Rohini AI 2.0 - API contract for the new and changed endpoints

Owner: backend/Supabase lead. Consumers: web and Android. All paths are under `/api/v1`, all calls need
`Authorization: Bearer <Supabase access token>` unless stated. Errors keep the existing envelope:

```json
{ "error": { "code": "CONSENT_REQUIRED", "message": "...", "request_id": "req_...", "details": {} } }
```

Conventions kept from v1: optional means **absent** (never `null`); ids are UUID strings; times are ISO-8601 UTC;
another account's row is always the same `404` as a row that does not exist.

Status of this file: written first, then kept in step with the code. Everything marked **(implemented)** exists in
`backend/` on this branch and is covered by tests named in the final section.

---

## 1. Consent (one time, versioned, per account)

Case creation no longer needs a per-case consent. It needs the account to have accepted the **current** consent
version. The server holds the current version (`ADVISORAI_CONSENT_VERSION`, `ADVISORAI_CONSENT_POLICY_VERSION`);
the client never decides it.

### GET `/consent/status` (implemented)

```json
{
  "scope": "account",
  "current_version": "2026-12-v1",
  "current_policy_version": "2026-12-v1",
  "accepted": true,
  "accepted_version": "2026-12-v1",
  "accepted_policy_version": "2026-12-v1",
  "accepted_at": "2026-12-01T09:30:00+00:00",
  "requires_consent": false
}
```

`accepted` means "the newest, not-withdrawn record equals the current version AND policy version" (withdrawing
consent in Settings > Privacy, `consent_withdraw_all`, makes it `false` again). When `false`, `requires_consent`
is `true` and `accepted_*` describe the older record, or are absent when the account never accepted.
Show the consent screen again only when `requires_consent` is `true` (a material version bump).

### POST `/consent` (implemented)

Request:

```json
{ "version": "2026-12-v1", "policy_version": "2026-12-v1", "scope": "account" }
```

`scope` is optional (default `account`). Response: the same body as `GET /consent/status`, `200`.
Idempotent: the same (version, policy_version, scope) twice stores one record. `409 CONSENT_VERSION_MISMATCH`
(`details.current_version`, `details.current_policy_version`) when the client sent an old or unknown version: refetch
the status and show the current text.

### Case creation gate

`POST /cases` (and only case creation) answers `403` when the account has not accepted the current version:

```json
{ "error": { "code": "CONSENT_REQUIRED", "message": "Please review and accept the current terms to continue.",
             "request_id": "req_...", "details": { "required_version": "2026-12-v1", "required_policy_version": "2026-12-v1" } } }
```

Client flow: on `CONSENT_REQUIRED` show the consent screen, `POST /consent`, retry the same `POST /cases` with the same
`Idempotency-Key`. The old `POST /me/consent` keeps working and is not used by 2.0 clients.

---

## 2. Tutorial (once per account, replayable)

### GET `/onboarding/tutorial` (implemented)

```json
{ "completed": true, "completed_at": "2026-12-01T09:31:00+00:00" }
```

`completed_at` is absent while `completed` is `false`.

### POST `/onboarding/tutorial` (implemented)

```json
{ "action": "complete" }
```

`action` is `complete` or `reset` (replay: the next sign-in shows the tutorial again). `complete` keeps the first
completion time when repeated. Response: same body as GET, `200`.

---

## 3. Profiles (people) - at most five per account

Existing `/people` endpoints are unchanged. New guarantees:

* The database refuses a sixth live profile (owner + 4): `409 PERSON_LIMIT_REACHED` from the API, even if two requests
  race or a client bypasses the service. Removing a profile frees a place.
* Every case belongs to exactly one profile owned by the same account (`cases.person_id` is now `NOT NULL`, composite
  foreign key to `people (id, owner_user_id)`). `POST /cases` without `person_id` uses the account's own ("self") profile.
  `person_id` of another account or of a removed profile is `404 PERSON_NOT_FOUND`.
* Documents, analysis runs, reports and chat messages are bound to the case with composite keys, so they are bound to
  the profile transitively. `GET /cases?person_id=` returns only that profile's cases.

## 3a. Active profile: server-enforced scoping (implemented)

Every patient-facing call carries `X-Profile-Id: <person id>`, the profile the person is acting as. The server validates it on
every call; it never trusts it blindly and never reveals another account's ids.

| Situation | Answer |
|---|---|
| Header absent, empty or not a UUID on a patient route | `400 PROFILE_REQUIRED` |
| Header is a profile that is not this account's, was removed, or never existed | `403 PROFILE_NOT_ALLOWED` (one answer for all three; the id is never echoed) |
| Valid profile, but the case (or run) belongs to another profile of the same account | the SAME `404` as a case that does not exist (`CASE_NOT_FOUND`, or `RUN_NOT_FOUND` for run routes) |
| `POST /cases` with a body `person_id` that is not the active profile | `400 PROFILE_MISMATCH` (nothing created) |
| `GET /cases?person_id=` that is not the active profile | `400 PROFILE_MISMATCH` |

* **Scoped routes** (all patient-facing routes that name a case or a run): `GET/POST /cases`, `GET/PATCH/DELETE /cases/{id}`,
  `PUT /cases/{id}/concern`, `PUT .../report-language`, `/documents/*` (list, upload-url, complete, view-url, delete),
  `POST .../analysis`, `.../reanalysis`, `GET .../progress`, `.../report`, `.../report-versions`, `/chat` (GET, POST),
  `/second-opinion*`, `/second-opinions`, `/evidence*`, `/share-links*` (owner side), `/results/*` that are patient views
  (timeline, questions, comparison), `/analysis/{run}/what-changed|cancel|resume`, `/runs/{run}/questions`,
  `POST /cases/{id}/report-downloads`, `POST /cases/{id}/safety-check`, and the two body-case routes `POST /appointments`
  (when it names a case) and `POST /clinic/send`.
* `POST /cases` binds `person_id` to the active profile (a body `person_id` is optional but must equal it). The account's own
  ("self") profile keeps the pre-2.0 rule: the age and sex in the body are used and the case is linked to it.
* `GET /cases` returns only the active profile's cases.
* **Not scoped** (they never take the header): consent, tutorial, credits, billing, `/people` (profile management), push,
  data export, account deletion and data rights, partners, public share views, and every operator/admin route
  (`x-audience: operator`, `/admin/*`).
* **Bridge** (`ADVISORAI_PATIENT_INTERNAL_VIEWS=true`, the staged cut-over switch): an ABSENT header means "no scoping"
  (pre-2.0 behaviour) so old clients keep working. A header that IS sent is always validated. With the switch off
  (the default) the header is mandatory on the routes above.
* The OpenAPI document lists the header on every scoped operation (`backend/tests/contract/test_profile_scope_coverage.py` fails
  when a new case or run route forgets it).
* Emergencies still come first: `POST /cases` runs the red-flag screen before the profile check.

---

## 4. Case creation: idempotency (implemented)

`POST /cases` accepts an optional header `Idempotency-Key: <8-128 chars [A-Za-z0-9_.:-]>`.

* First call: `201` with the case.
* Same key again (same account): `200` with **the same case**, nothing new is created.
* Different key: a new case.

Body unchanged (`concern`, `person_id`, ...). No credit is charged by creating a case.

### Emergencies come first (implemented)

`POST /cases` runs the server-side red-flag screen on `concern` and `proposed_treatment` before anything else. Words that
describe an emergency answer `422 URGENT_HELP_NEEDED` (`details`: `{ "red_flag": true, "category": "..." }`) whose
`message` is fixed, plain wording that names **112 or 108 (ambulance)** and, for thoughts of self-harm, **Tele-MANAS 14416**.
Clients show that `message` as the emergency card. The screen runs **before** the "new cases paused" gate
(`423 NEW_CASES_PAUSED`), the invite gate and the consent check, so a person in an emergency is never answered with
"paused" or sent to a consent screen. Nothing is stored or logged and the person's words are never echoed back.

### PUT `/cases/{case_id}/concern` (implemented)

Files are attached to a case before the person presses Send, so the story typed in the same message has to reach that
case. Request: `{ "concern": "<1-4000 chars>" }`. Response `200`: `{ "saved": true }`.

* The same red-flag screen runs first: urgent words answer `422 URGENT_HELP_NEEDED` (same body as above) and store nothing.
* `409 CONFLICT` when an analysis has already started for the case; `404 NOT_FOUND` for a case that is not the caller's.
* Clients call it once, right before `POST /cases/{id}/analysis`, when the case already holds the attached files.

---

## 5. Patient-safe progress feed (implemented)

### GET `/cases/{case_id}/progress`

Progress of the newest analysis of the case. Derived **only** from persisted `analysis_events` rows (never from time).
The response contains exactly these fields:

```json
{
  "state": "in_progress",
  "stage_code": "review",
  "step": 3,
  "total_steps": 6,
  "percent_from_events": 50,
  "events": [
    { "seq": 1, "stage_code": "received", "at": "2026-12-01T09:40:00+00:00" },
    { "seq": 2, "stage_code": "history",  "at": "2026-12-01T09:40:25+00:00" },
    { "seq": 3, "stage_code": "review",   "at": "2026-12-01T09:41:10+00:00" }
  ]
}
```

* `state`: `not_started` (no analysis yet) | `in_progress` | `ready` | `failed`.
* `stage_code`: `received | history | review | connect | prepare | ready | failed`; absent when `not_started`.
  Suggested copy (client-owned): received "Received", history "Reading your history", review "Reviewing",
  connect "Connecting the dots", prepare "Preparing your report", ready "Ready", failed "Needs another try".
* `step`: 0..6 = position of the newest non-failed code in the fixed order above; `total_steps` is `6`.
* `percent_from_events`: `round(100 * step / total_steps)`; `ready` is `100`. On `failed` the percent stays where the
  run stopped.
* Events are idempotent per (analysis, stage_code) and only move forward; a resumed run never repeats or rewinds.
* A stage that is skipped (for example when a run is cancelled) never counts as progress.
* If the analysis finished before this feature existed (no events stored), `state` is still taken from the stored run
  status and `ready` reports `percent_from_events: 100`. An `in_progress` run with no event yet reports `received`, step 1.
* `failed` also covers a run the person cancelled.
* Poll every 2-3 s while `in_progress`; stop on `ready` or `failed`. A run that stays `in_progress` with no new event for
  a long time is a client-side "taking longer" state, not a server field.
* `404 CASE_NOT_FOUND` for a case that is not the caller's, or that belongs to another profile (section 3a).
* `failure_message` is present **only** when `state` is `failed`: one fixed, plain sentence in the case's report language
  (`en`, `hi`; `hinglish` has its own wording; anything else falls back to English). It carries no cause, stage, provider or
  run detail, and it is the only text a client shows for a failed run:

  ```json
  { "state": "failed", "stage_code": "failed", "step": 2, "total_steps": 6, "percent_from_events": 33,
    "events": [ ... ],
    "failure_message": "We couldn't finish your report this time. Your information is saved and your report credit has been returned. You can try again." }
  ```

  Hindi: "इस बार हम आपकी रिपोर्ट पूरी नहीं कर सके। आपकी जानकारी सुरक्षित है और आपका रिपोर्ट क्रेडिट वापस कर दिया गया है। आप फिर से कोशिश कर सकते हैं।"
  The credit really is returned (section 7). The client offers "Try again" (a new `POST .../analysis` with a new `Idempotency-Key`).

Nothing in this response names a specialist, agent, model, provider, route or internal stage.

---

## 6. Patient report (implemented)

### GET `/cases/{case_id}/report?version={n}`

Returns the report of the newest finished analysis, or of version `n` (`GET /cases/{id}/report-versions` lists them).

```json
{
  "snapshot_id": "0b0e1c1e-4a55-4a4f-9a4a-2f7c4c1d3b11",
  "version": 2,
  "case_id": "6d1f0c7e-...",
  "generated_at": "2026-12-01T09:45:00+00:00",
  "summary": [
    { "id": "n_1", "text": "Your records mention ...", "flag": "uncertain", "source": "your_information" }
  ],
  "questions_current_doctor": [
    { "id": "q_1", "text": "Could you explain ..." }
  ],
  "questions_second_opinion": [
    { "id": "q_9", "text": "Would you recommend ..." }
  ],
  "partial": false
}
```

* `snapshot_id` identifies the immutable stored report of that analysis (it never changes for a given version; a new
  analysis produces a new snapshot and version). Use it as the cache key and in share/PDF requests.
* `summary` comes from the report's "case summary" section; the two question lists from its "questions for your current
  doctor" and "questions for a second-opinion doctor" sections. Nothing is generated or rewritten for this view.
* `flag` is optional and is `uncertain` or `missing` only (the stored `disagreement` flag is an internal notion and is
  shown as `uncertain`); `id` is absent on fixed explanatory lines; `text` is never empty.
* `source` is optional and says where a summary line comes from, as far as the stored report records it:
  `your_information` (what the person told us or shared; the stored report does not separate "told us" from "from
  your documents"), `interpretation` (a reading of it) or `reference` (general background). Absent when not recorded.
  Backend gap: a finer split (told us / from documents / calculated) needs the stored lines to carry it.
* `partial` is always present: `true` when the analysis finished as `partial` (one or more documents could not be read
  clearly, so the report is based on the rest). Clients show a visible note: "One or more documents could not be read
  clearly, so this report is based on the rest. Add a clearer copy or ask your doctor to look at the original."
* No case-specific urgent-help text is exposed: the stored report has no patient-safe urgent section (its priorities
  section is operator only), so clients show a fixed "When to get help urgently" card (112 or 108, Tele-MANAS 14416).
* Question lists contain real questions only (the fixed "no questions were generated" note is not a question: an empty
  list means none). A line of text that names the machinery (specialist panel, agents, routing, model or provider names)
  is dropped rather than shown.
* `404 RUN_NOT_FOUND` when no analysis has finished (or the version does not exist).
* A message that describes an emergency in `POST /cases/{id}/chat` is answered with the urgent text FIRST even when no
  questions are left (the limit reply follows it, nothing is counted).
* No other field is returned. The long 12-section report, specialist section, priorities, evidence list, run internals,
  `review_reasons` etc. are **operator only** (section 8).

---

## 7. Follow-up questions (20 per analysis) and credits

### Follow-up allowance (implemented)

`GET /cases/{case_id}/chat` and `POST /cases/{case_id}/chat` keep their shapes (`messages`, `remaining`, `limit`).
Changed rules, all server side:

* 20 counted follow-ups **per analysis**. The counter row is created for the case's newest finished analysis and is
  incremented in the same transaction (under the case lock) as the stored question. Reopening the case, signing out, a
  second device or a retry never resets it.
* A new analysis (re-analysis after adding records) gets a fresh counter of 20; the earlier analysis keeps its own.
* The 21st question of an analysis is answered with the fixed "you have used all your questions" reply (`kind: "limit"`),
  `remaining: 0`, and is not counted. Declined, urgent-only, not-ready and unavailable replies are never counted.
* Follow-ups never touch credits.

### Credits (implemented, verified by tests)

* One credit is charged when an analysis is accepted (`POST /cases/{id}/analysis` and `.../reanalysis`), keyed by the run.
* Same `Idempotency-Key` again: same run, **no second charge**.
* A run that ends `failed` returns its credit once (idempotent). A retry with a new `Idempotency-Key` charges once.
* Not enough credits: `402 INSUFFICIENT_CREDITS`, the run is closed as failed and nothing is charged.
* Payments stay disabled by default (`ADVISORAI_PAYMENTS_ENABLED=false`); this change does not alter any payment path.

---

## 8. Confidentiality: what moved behind the operator role (implemented)

The patient surface never carries specialist or agent names or counts, routing, run stages, reviewer or disagreement
internals, model or provider names, or prompts. These endpoints are now **operator only** (admin role `viewer` or
higher, see `ADVISORAI_ADMIN_USER_IDS` / `ADVISORAI_ADMIN_ROLES`); anyone else gets the same `404` as for a route that
does not exist:

| Endpoint | Patient replacement |
|---|---|
| `GET /cases/{id}/results/perspectives`, `GET /runs/{id}/perspectives` | none |
| `GET /cases/{id}/results/cross-review`, `/synthesis`, `/evidence` | none |
| `GET /cases/{id}/results/trace/{item}`, `GET /runs/{id}/trace/{item}` | none |
| `GET /cases/{id}/results/report`, `GET /analysis/{run}/report`, `GET /runs/{id}/report` (12-section report) | `GET /cases/{id}/report` |
| `GET /cases/{id}/results/case-report`, `GET /analysis/{run}/case-report` | `GET /cases/{id}/report` |
| `GET /analysis/{run_id}` (step list, warnings) | `GET /cases/{id}/progress` |

Still open to patients (unchanged): `GET /cases/{id}/results/timeline`, `.../questions` (+ `PATCH`),
`.../comparison`, `GET /analysis/{run}/what-changed`, `GET /cases/{id}/report-versions`, `POST .../analysis`,
`.../reanalysis`, `.../cancel`, `.../resume`.

The operator routes carry `x-audience: operator` in the OpenAPI document and keep working unchanged for admin roles.

Rollout switch: `ADVISORAI_PATIENT_INTERNAL_VIEWS` (default `false` = the table above applies). Setting it to `true`
restores the legacy open behaviour for a staged cut-over; do not set it in production once clients are migrated.

Contract test: `backend/tests/contract/test_patient_confidentiality.py` walks the OpenAPI response schemas of every
non-operator route and fails on forbidden keys, enum values and descriptions. Errors and log lines of patient routes
carry codes only.

---

## 9. Error codes added

| Code | HTTP | When |
|---|---|---|
| `CONSENT_REQUIRED` | 403 | case creation without acceptance of the current consent version |
| `CONSENT_VERSION_MISMATCH` | 409 | `POST /consent` with a version that is not the current one |
| `PROFILE_REQUIRED` | 400 | `X-Profile-Id` missing or malformed on a patient route (not under the bridge) |
| `PROFILE_NOT_ALLOWED` | 403 | `X-Profile-Id` is not a live profile of the caller's account |
| `PROFILE_MISMATCH` | 400 | a body or query `person_id` differs from the active profile |

Existing codes reused: `PERSON_LIMIT_REACHED`, `PERSON_NOT_FOUND`, `CASE_NOT_FOUND`, `RUN_NOT_FOUND`,
`INSUFFICIENT_CREDITS`.

## 10. Database objects added (migration `20261201000001_v2_foundation.sql`)

`consent_records`, `profiles.tutorial_completed_at`, `people` live-profile cap trigger, `cases.person_id NOT NULL`
(+ default-to-self trigger), `cases.request_key`, `analysis_events` (+ `analysis_event_append`), `case_chat_allowance`
(+ `case_chat_messages.run_id`); `export_my_data()` and `consent_withdraw_all()` extended (consent history, progress events, counters exported; withdrawal stamps consent records). Rollback: `supabase/rollback/20261201000001_v2_foundation.down.sql`.
pgTAP: `supabase/tests/database/38_v2_foundation.test.sql`.

## 11. Doctors near you, booking, and the doctor brief (implemented)

None of this calls a model: no tokens, no AI credits. Ranking is plain SQL plus word matching; the brief is built in
plain code from the report already stored for the case (`case_report.v3`).

### GET `/cases/{case_id}/doctors-nearby?lat=&lng=&radius_km=10&limit=10`

Profile-scoped. Tied-up doctors and clinics within the radius (default 10 km, at most 50), ranked by how well their
listed specialty fits the specialist the report suggests (`app/services/doctor_match.py`): `match` is `best`, then
`general` (a general physician), then `other`; within each group featured (paid) first, then nearest. A paid listing
never rises above a better clinical match. `run_id` is the finished analysis to attach when booking (absent when there
is none). The location is used for the one query and never stored.

Without a location (refused, unavailable, or a browser that has none), `?city=` replaces `lat`/`lng`: the listed
partners of that city, same ranking, `city` set and `radius_km` absent; distances are then unknown (0) and the screen
hides them. `GET /partners/cities` lists the cities with at least one listed partner, so the picker never offers an
empty city. Both lists show exactly the partners `partners_nearby` shows (migration
`20261214000001_partners_by_city.sql`). The screen tells refused, unavailable, timed-out and unsupported apart:
"Try again" where it can help, the city list every time. The patient screen does not name the suggested
specialist (see `no-internals.test.tsx`); it shows "Best match for your report".

### Booking

`POST /appointments` (unchanged) with `case_id` + `run_id` shares the report with the clinic, only when the person
ticks the consent box. `POST /appointments/{id}/cancel` now also revokes the shared report unless another waiting or
confirmed appointment at that clinic still uses it (migration `20261213000001_doctor_brief.sql`).

### GET `/clinic/{partner_id}/appointments/{appointment_id}/brief` (`doctor_brief.v1`)

Members of the clinic only, only once the appointment is **confirmed**, only while the shared link is valid; 404
otherwise (no oracle). Opening it counts as opening the case. Sections, each capped so the brief is one phone screen
(median about 130 words over the 32 fixture cases, at most about 270): patient (age, sex, pregnancy; never a name),
visit, urgent + warning signs, problems, symptoms + duration, results outside range (value, H/L, reference range,
date) + count of normal results, imaging/ECG findings, medicines in 1-0-1 notation, treatment so far (dated events),
tests done, tests advised without a result, points where records disagree or a value is impossible, what is missing,
the patient's top questions, the specialist the report suggested and why, and a fixed caveat.

Other clinicians' and facilities' names ("Dr ...", "... Hospital/Clinic/Labs/Diagnostics/Nursing Home/Institute"),
phone numbers, emails and record numbers are removed (`app/casemodel/doctor_brief.py`, rule-based and best-effort:
a chain's bare brand name without such a suffix is not caught). Identity and authenticity checks (R02, R11) are
dropped because they quote names.

When a clinic confirms, its other members get a push notice (`appointment_brief`, no health or identity detail); the
member who confirmed is taken straight to the brief.
