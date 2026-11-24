# Confirmed Case File v0: design, privacy notes, questions for counsel (DRAFT for founder review)

Status: built on branch `claude/confirmed-case-file`, behind the backend flag `ADVISORAI_CONFIRMED_CASE_FILE_ENABLED`, **OFF by
default**. Migration `20261126000002_confirmed_case_file.sql` is a new file with a rollback and a pgTAP test and has **not** been
applied to any database (no database was touched). Nothing merged, nothing deployed. Synthetic data only.

## 1. What it is, in one paragraph

A patient sends a finished review to a doctor with the Doctor Share Link. When the doctor opens it they see, above the report, a
short list of the key facts in the brief, each in the records' own words: medicines as written, conditions the records state,
allergies if the records state one, results that need attention, dates. For each fact the doctor taps **Confirmed**, **Corrected**
(and types a short correction) or **Not sure**, or taps **Looks right overall** once. The patient then sees one plain line on their
own case: "Your doctor reviewed these facts on 21 Nov 2026: 3 confirmed, 1 corrected." and, for each corrected fact, what the
report said beside "Corrected by your doctor: ...". The AI text is never rewritten.

## 2. Principles (the founder's rules) and how the build keeps them

| Rule | How |
| --- | --- |
| Short and simple | One list, at most 40 facts (`MAX_FACTS`), results capped at 8 (4 when nothing needs attention), three buttons each |
| No source links, chips, click-throughs | The card has no anchor element; a test asserts zero `<a>` |
| Never call the AI a doctor | The intro says "Rohini AI is not a doctor and gives no diagnosis or advice; you decide what is right" (English and Hindi); a test guards the catalogue |
| The doctor decides | The product only records what the doctor tapped; it computes no verdict, score or "agreement" figure |
| No diagnosis, no "possible conditions", no medicine advice | Facts are taken only from lines the report already shows as `documented` or `reported`. The report's ranked `conditions` list and any `suspected` condition are **never** offered (tested) |
| No doctor names in marketing | Nothing here is marketing; no name is stored (section 4) |
| Synthetic data only | Tests, mock and fixtures are synthetic; the feature is off, so no real case can reach it |

## 3. Design

### 3.1 Where the facts come from

`backend/app/services/case_facts.py::derive_facts(report)`: pure, deterministic, no model, no network. It reads the frozen
`case_report.v3` of the run the link was made for:

* medicine: `prescription_cards` name, dose, form, as printed;
* condition or allergy: `findings_by_area` items of kind `condition` whose certainty is `documented` or `reported`; the word
  "allerg" in the line makes it an allergy (the report has no separate allergy field, so an allergy appears only when the records
  state it as a condition line; **if none, none is shown**);
* result: `test_cards` tests whose colour is amber or red (else the first four), as "name value (range), date";
* date: the prescription date and the follow-up date.

A fact key is `kind_` plus ten hex characters of a SHA-256 of kind and normalised text, so a tap is tied to what was shown, not a
position. The **server** derives the facts on every call; a client can only answer a key the report produced, and the stored label
is the server's, never the client's.

### 3.2 Data (migration `20261126000002`)

* `case_share_fact_checks`: one row per (link, fact): key, kind, label shown, state, correction (required for `corrected`, absent
  otherwise: a table check), timestamps. Unique on (link, key): the latest tap replaces the earlier one.
* `case_share_fact_reviews`: one row per link, set by "Looks right overall".
* Both tables: RLS enabled and forced, **no grants to any role**; every read and write is a `SECURITY DEFINER` function with
  `search_path = ''`, the same pattern as `case_share_links`.
* `case_share_peek(token)`: the report lookup **without** counting a view (a tap must not use up a view cap). `app_system` only.
* `case_share_fact_set`, `case_share_fact_overall`, `case_share_fact_list`: `app_system` only (the unauthenticated route, after the
  backend's token-shape check, like feedback). Accepted only while the link is not revoked and not expired. A dead link gives the
  same 404 as every other failure (no oracle).
* `case_fact_review_for_case(case_id)`: `authenticated`, scoped by `auth.uid()`; returns the latest link's review of the caller's
  own case.
* `admin_list_fact_corrections(limit)`: `app_system` only; returns only kind, label, correction, time (no owner, case, link or run
  id).
* Rollback: `supabase/rollback/20261126000002_confirmed_case_file.down.sql` drops the six functions and two tables.

### 3.3 API (all return 404 "not available" while the flag is off, and touch nothing)

* `GET /shared/{token}/facts`, `PUT /shared/{token}/facts/{fact_key}`, `POST /shared/{token}/facts/overall`: no sign-in.
* `GET /cases/{case_id}/share-links/fact-review`: the patient (404 when there is no review).
* `GET /admin/fact-corrections`: reviewer role and above (404 for anyone else).

### 3.4 Audit

One content-free `audit_logs` row per doctor write, through the existing audit writer: action `share.fact_check` (status = the
state) or `share.fact_overall` (count), target type `case_share_link`, target id = the link id, no actor (the doctor is anonymous).
Never the fact text or the correction (the audit table forbids content by constraint).

### 3.5 Feeding the internal list of reading mistakes

A correction is evidence that the reading of a record was wrong (or the record itself changed). `GET /admin/fact-corrections`
gives an administrator the list; `backend/scripts/corrections_to_regression.py --corrections export.json` turns each into a DRAFT
regression case and DRAFT lesson through the existing `feedback_to_regression.draft` (mistake code `doctor_corrected_fact`).
Drafts are skipped by CI, the lesson has `applies_to: []`, **no registry is edited**, and a person writes the expectation and the
fix. Caveat: a correction can be the doctor's own opinion or the record being outdated, not a reading error; a person decides
before any case is kept. Real corrections must not be pasted into a public repo; the script is for synthetic data now.

### 3.6 Frontend

`components/report/doctor-facts-card.tsx` (doctor, on `/shared/[token]`), `components/report/doctor-review-line.tsx` (patient, on
the report page). Strings are `cfile.*` in `i18n/en.ts` and `i18n/hi.ts`; the doctor card has a small English / Hindi switch
because the doctor has no saved language. Both components render **nothing** when the server answers 404, so with the flag off
the pages are unchanged.

## 4. Privacy and DPDP notes (engineering view, UNVERIFIED legal reading)

* Who is stored: nobody. The share link is anonymous by design, so a row carries only the link id. No name, phone, email, IP or
  registration number of the doctor is collected or stored by this feature. The audit row carries no IP hash either (the
  unauthenticated path does not pass one). **Consequence:** we cannot tell who confirmed, so we can never state "a doctor verified
  this" in the product or in marketing. The patient line says "Your doctor", on the patient's own say-so that they sent the link to
  their doctor: anyone holding the link could answer.
* The clinic inbox path (`/clinic/{id}/inbox/{link}`) is **not** wired in v0 (see gaps). When it is, a clinic member's id is already
  known to the clinic model; we would store at most the existing member id, never a name.
* What the doctor types is health data about the patient (a corrected medicine or value) and, if the doctor types more than asked,
  could contain anything. The field is 200 characters, plain text, rendered as text (never HTML). It is shown only to the patient
  who owns the case and (without any identifier) to a named administrator.
* The patient's data processed here is the patient's own, already in the report; this adds the doctor's answers to it. The
  processing basis, notice text and purpose for the doctor's answers need counsel (below).
* No data leaves the backend: no model call, no email, no push is sent on a confirmation (a push to the patient would be a possible
  later feature and would need its own consent check).

## 5. What counsel must confirm (for the founder to send; bots do not contact lawyers)

1. **Confirming a fact versus endorsement.** Does a doctor tapping "Confirmed" on a line, anonymously and through a link, amount to
   any clinical endorsement, opinion, or doctor-patient relationship, for the doctor or for us? Do we need a different word than
   "Confirmed" (for example "Matches the record")? May the patient-facing line say "Your doctor reviewed" when we cannot verify who
   tapped (anyone with the link can)? Does the Indian Medical Council professional conduct code or the telemedicine guidelines
   restrict a doctor from doing this, and does it matter that the doctor is unpaid and anonymous?
2. **Advertising.** The principles forbid doctor names in marketing. Is even a count ("doctors confirmed N facts") a claim we must
   avoid? (Engineering assumption: yes, never publish it; the line is shown only to the patient on their own case.)
3. **Retention and deletion.** Current rule: checks live as long as their link, so they are deleted with the case, the run or the
   account (cascade); revoking a link keeps them (so the patient keeps seeing the review); links expire after at most 60 days but
   expired rows are **not** purged by time today. Is that acceptable, or must a retention period be set? Can a doctor ask us to
   delete what they typed, and how, given we do not know who they are? The backup question is the same open item as for every table.
4. **Children's data.** The case may belong to a child (family members are supported). Under the DPDP Act a parent or guardian gives
   consent for a child; does the doctor's confirmation of a child's medicine or condition need anything extra? The feature adds no
   tracking or targeting, but counsel should confirm that, and whether the patient (parent) must be told at the moment of sharing
   that the doctor may leave answers on the case.
5. **Corrections as a data source.** May we use the doctors' typed corrections, without identifying them, to improve our own reading
   (the regression list)? Is that a new purpose needing its own notice, and must it be real-data-free until then? (It is
   synthetic-only today.)
6. **Liability if a correction is wrong or ignored.** The report is not changed, so the original and the doctor's correction both
   show. Is the "report text itself has not been changed" line enough, and who is responsible if a patient follows the report and
   not the correction?
7. **Hindi wording.** Whether the Hindi strings carry the same meaning legally ("सही है" for Confirmed, "सुधारा" for Corrected).

## 6. Test evidence (see the final report of the build for the run results)

* Backend: `backend/tests/unit/test_confirmed_case_file.py` (derivation rules, flag off touches nothing, every route, audit
  content-free, admin gate), `test_corrections_to_regression.py` (drafts only, real registries untouched), API surface snapshot.
* Database: `supabase/tests/database/36_confirmed_case_file.test.sql` was **written but not run** (no database was available or
  allowed); it must be run on a throwaway local Supabase before any apply.
* Frontend: `src/__tests__/family/confirmed-case-file.test.tsx` (doctor card, patient line, English and Hindi, no links),
  `confirmed-case-file-mock.test.ts`, the existing Hindi-catalogue and wire-contract tests.

## 7. Known gaps and risks

* The clinic inbox view does not show the card yet (share-link path only).
* No fact shows for a report with no prescription cards, conditions or tests; the card then does not appear.
* An allergy is shown only when the records state it as a condition line; there is no dedicated allergy extraction in the report.
* Anyone holding the link can answer (no identity); a leaked link lets a stranger mark facts. Mitigated by the existing expiry, view
  cap and revoke; the patient line never names a person. Counsel item 1 covers the wording.
* The patient sees the latest link's review only; if two links have answers, the earlier is not shown.
* Facts are in the report's language (English labels of the records); the Hindi UI translates the screen, not the records.
* Expired links' checks are not purged by time (item 3).
* The pgTAP file has not been run.

## 8. To turn it on later (founder decision, after counsel)

Apply the migration to a throwaway database, run the pgTAP file, then production; set `ADVISORAI_CONFIRMED_CASE_FILE_ENABLED=true`
on the backend. To roll back: set the flag false (pages revert at once); drop with the rollback file if desired.
