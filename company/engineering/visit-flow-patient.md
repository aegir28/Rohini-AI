# Visit flow: patient side (branch `claude/visit-flow-patient`)

Status: built, not merged, not deployed, no migration, no live database, synthetic data only. Scope from `company/product/visit-flow-v2-plan.md` (Phase 1, patient and brief). Slots and booking API belong to `claude/visit-flow-backend`; nothing here touches those tables or endpoints.

## 1. One simple result screen
Both result screens now show the same short view: the urgent note (only when present, unchanged), a short plain summary, the top 3 questions (most important first), ONE button "Book another doctor" (English, Hindi, Hinglish where `app-text` has them), one short "not a doctor" line. Everything else sits behind ONE closed "More details".

| | Before | After |
| --- | --- | --- |
| Chat result (`report-message.tsx`) | summary, up to 3 findings, up to 6 questions with Copy and WhatsApp, "Send this to a clinic", "Open the full report" | summary, top 3 questions with Copy, Book button; findings and "Open the full report" behind More details |
| `/cases/{id}/report` | summary, top 3 questions, Share, Listen, Re-analyse (3 buttons), More details (closed) | summary, top 3 questions, Book button; Share, Listen, Re-analyse moved inside More details |
| Urgent note | in the chat result; on the report page only inside the full report (behind More details) | always visible at the top of both (`UrgentBanner`, same markup); not shown twice |

Single component: `frontend/src/components/report/book-doctor-button.tsx`. `bookDoctorHref(caseId, runId)` is the ONE place that decides where the button goes. Today it opens `/nearby/?case=..&run=..` (the existing nearby-clinics then request flow). The next phase changes only that function. Without a run id it opens `/nearby/` (the case is not attached to the request); the button is no longer hidden when there is no run.

Short disclaimer: new key `disclaimer.brief` ("Rohini AI is not a doctor. It does not diagnose or advise treatment.", English and Hindi) used by the report page's note; chat result uses `report.notDoctor`. The long `disclaimer.short` is untouched (legal pages use it).

## 2. Rule conflicts removed from the UI
* WhatsApp: the clinic "Share on WhatsApp" button and its text, the WhatsApp button on the questions card, the `whatsappHref` helper, and the WhatsApp words in the clinic sign text (EN/HI/Hinglish) are gone. Copy link and Print stay.
* Paid ranking: the "Featured"/"Partner" badge is gone; the Nearby list is always sorted nearest first in the browser, whatever order the server sends; the mock no longer sorts by `featured`; comments fixed.
* NOT changed (backend or SQL, not this bot): `partners_nearby` in `supabase/migrations/20261121000001_clinic_safety.sql` still orders `featured desc, distance asc`, and `admin_partner_set_subscription` still sets `featured` for paid hospital-tier partners; the API still returns the `featured` field (the frontend ignores it). Needs a decision and a migration file from the backend side (see "For the backend bot").

## 3. Doctor brief builder (backend)
* `backend/app/services/doctor_brief.py`: `build_doctor_brief(report, reason=None) -> DoctorBrief`. Pure: no model, no network, no database. Reuses `case_facts.derive_facts` for medicines (as written, with dose and form), conditions (only certainty "documented" or "reported"), allergies.
* Fields: `reason` (the patient's own reported symptoms, or the `reason` text if the caller has the patient's words), `medicines`, `conditions`, `allergies` + `allergies_none_known` (true when none are stated: the screen says "None known in your records"), `results` (only amber or red results, value with its unit, the printed range, date), `done` (tests and prescription already in the records, with dates), `pending` (written follow-up date, and the records still to be collected as the report lists them), `questions` (top 5, highest score first).
* Never read: ranked possible conditions, red flags, team findings, doctor verdicts (`doctor_wrote`), evidence map or links. Caps keep it to about one page (tested: under 4,500 characters even for a huge report).
* Endpoint `GET /api/v1/cases/{id}/doctor-brief` (`backend/app/api/doctor_brief.py`): owner only (uses the same owner-scoped `_results` read as `/results/case-report`; another person's case is 404), read-only, 404 while `ADVISORAI_DOCTOR_BRIEF_ENABLED` is off (default off, `Settings.doctor_brief_enabled`), 404 `RUN_NOT_FOUND` when the case has no finished analysis. API surface snapshot regenerated (one new path).
* Tests: `backend/tests/unit/test_doctor_brief.py` (builder facts, banned content, empty and odd reports, caps, determinism, flag default, 404 off, owner 200, other owner 404, 401).

## 4. Patient preview ("This is what the doctor will see")
`frontend/src/components/visit/doctor-brief-preview.tsx`, strings in `frontend/src/i18n/visit-text.ts` (English, Hindi, Hinglish), domain type and decoder in `frontend/src/domain/doctor-brief.ts`. Presentational, controlled, NOT wired into booking and NOT in the API client yet.

Props (`DoctorBriefPreviewProps`):
* `brief: DoctorBrief` (camelCase; build with `decodeDoctorBrief(wire)` from the endpoint's JSON; the decoder is strict and refuses unknown fields).
* `lang: "en" | "hi" | "hinglish"`.
* `details: { name, age, sex, phone? }` (strings; an empty string shows "Not added" and the tick is disabled; leave `phone` undefined to omit the optional phone row).
* `ticks: { name, age, sex, phone: boolean }` one tick per field.
* `onTick(field, checked)` called per tick; the component holds no state.
Empty blocks are left out; the allergies block is always shown. No links, no source chips.

## Tap counts, patient result screen
Counted from the moment the result is on screen to the request form open (the Nearby list and request form are unchanged for now):
* Chat result: before 1 tap to the clinic list (Send this to a clinic), after 1 tap (Book another doctor). Not an improvement in taps; the change is that the button is the only action and the screen has no findings, Copy-heavy question list or second CTA competing with it.
* `/cases/{id}/report`: before there was NO booking button (Menu, Nearby, no case attached: at least 2 taps and the case was lost); after 1 tap, with the case attached.
* To read the findings or full report: before 1 tap (chat: Full report) or 1 tap (More details on the report page); after 1 tap on More details (chat result: then 1 more to open the full report). Buttons visible on the first screen: chat 3 (Copy, Send to clinic, Full report) to 2 (Copy, Book); report page 4 (Share, Listen, Re-analyse and nothing to book) to 1 (Book).
These are counted by reading the code, not measured on a phone. The phone-test list (`docs/app-test-checklist.md`) should be re-run on a real device.

## Decisions and risks
* Listen (read aloud) was moved behind More details with Share and Re-analyse, because the instruction was "one clear button". Low-literacy users may rely on Listen on the first screen; the founder may want it kept next to the questions.
* The chat result still has a Copy button on the questions card (kept; it is not WhatsApp).
* The questions on the main screen are capped at 3 (was up to 6); the rest are reachable in the full report.
* The brief's `reason` is from the symptoms the patient reported in the case; if the product keeps the patient's own sentence somewhere, the endpoint can pass it as `reason`.
* "None known" means "none stated in the records", and the wording says so; this is not a statement that the patient has no allergy.
* Hindi and Hinglish strings are drafts and need a native review before launch (phase 3 of the plan).
* Nothing here measures accuracy, savings or user numbers.

## For the backend bot (`claude/visit-flow-backend`)
* Re-point: when booking moves to slots, `bookDoctorHref` is the single change on the frontend; tell this branch the new route and which ids it needs (case id and run id are passed today).
* The booking request should accept and store, per field, what the patient ticked (name, age, sex, phone) and a consent for the brief; the preview's `ticks` map one to one. The brief is built on read from the case; if the clinic must see exactly what the patient saw, snapshot `build_doctor_brief` output at request time (the function is pure and deterministic).
* Offer the brief to the clinic request view through `build_doctor_brief` (do not rebuild a second derivation).
* Decide the `featured` ordering and field: change `partners_nearby` ordering and stop returning or setting `featured` (migration file only, not applied).
* Both branches edit `app/api/router.py` and `app/core/config.py`; expect a trivial merge conflict. The api-surface fixture changes on both; regenerate after merging (`UPDATE_API_SURFACE=1`).
