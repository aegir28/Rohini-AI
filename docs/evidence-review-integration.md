# Prescription evidence review: how it is wired

Verified against the code on `patient-demographics-mark-aware` (base `ca66693`), then completed.

## What was really there (verified) and what was missing

| Area | Found | Gap closed here |
| --- | --- | --- |
| Patient profile | `profiles.patient_age_*`, `patient_sex` (migration `20261026000001`), `GET /me`, `PUT /me/patient-profile`, intake prefill in `chat-home.tsx` (editable per case) | none (checked by `test_case_snapshot.py`) |
| Case demographic snapshot | the case already has its own `patients` row (age, sex) created with the case, but `age_months` / `age_group` were accepted by the API and **dropped** | stored (`patients.age_months/age_group`), exposed in `CaseSummary`, derived when absent, **frozen** by a trigger, read by the orchestration path (`CaseInputs`); old cases keep working (columns are nullable) |
| `prescription-evidence.v1` | Pydantic contract (`docintel/evidence.py`), TS schema, fixture | not produced anywhere in the pipeline, never stored |
| `prescription-mark-detection.v1` + Pillow detector | `docintel/mark_detector.py`, unit tests | not run on any upload; pure-Python flood fill was too slow for a phone photo (now runs on a reduced copy; boxes are normalised so nothing changes) |
| `EvidenceReview` component | static component with **placeholder local state**, used nowhere | rewritten against the real API |

## Pipeline

`registry/workflows.yaml`: new stage `prescription_evidence` (kind single, **critical: false**, timeout 40 s, depends on `document_text`, runs next to `fact_extraction`). For every image that is a prescription (document type `prescription`, or the vision reading says `prescription_photo`):

1. read the stored original; the repaired copy (`docintel/imagerepair.py`) only decides whether the photo is too poor to look at;
2. printed lines with boxes (tesseract TSV, line level; none when tesseract is absent);
3. marks (ticks, crosses, circles, underlines, strike-throughs ...) from the **original** image, so the boxes match what the browser shows (coordinates are normalised 0-1; the original's width and height are stored);
4. one artifact per document: kind `prescription_evidence`, key = document id, payload `EvidenceBundle` (`state`, optional `reason_code`, `evidence` = `prescription-evidence.v1`, `marks` = `prescription-mark-detection.v1`, image size).

Every state is explicit: `ok`, `not_present` (no artifact; the API says so), `unreadable`, `detector_unavailable`, `low_confidence`. A failure in the stage (including an unexpected exception) is logged and skipped; it never fails a run.

Deliberate deviation from "repair then detect": marks are detected on the original, not the repaired copy, because a repair can rotate or resize the picture and the overlay would no longer match what the person sees.

## Marks are observations only

`docintel/mark_guard.py` is the only exit of marks toward anything a person reads. A note has no medicine / dose / frequency / duration field; its text is fixed ("A line on your prescription appears marked. Ask your doctor whether it still applies.") and `assert_inert` refuses adherence wording. Reviews of marks are stored but `evidence_review.apply_to_facts` and `service._apply_evidence_reviews` read **lines only**. Tests: `test_mark_safety.py`, regression `SEVO-REG-MARK-001`.

## Review API (owner scoped, caller's own RLS session)

* `GET /api/v1/cases/{case}/evidence[?run_id=]` - lines, marks, clarity in words, review state per item, neutral notes.
* `POST /api/v1/cases/{case}/evidence/{document}/items/{item}/review` - body `{contract_version, item_kind, action, expected_version, corrected?, note?}`, optional `Idempotency-Key`. Typed corrections only (`LineCorrection`: medicine name, strength, frequency shorthand, days 1-365; a mark can only be re-typed). Errors: `CASE_NOT_FOUND` (also for another person's case), `DOCUMENT_NOT_FOUND`, `EVIDENCE_NOT_FOUND`, `EVIDENCE_REVIEW_INVALID` (422), `EVIDENCE_REVIEW_CONFLICT` (409 with `current_version`).
* Table `evidence_reviews` is append-only (no UPDATE/DELETE privilege, no policy, and a trigger). The current value is the newest event; the original extraction is never overwritten. Repeating the current decision is a no-op; the same `Idempotency-Key` never writes a second row; a stale `expected_version` is a conflict.
* A reviewed **printed line** reaches the report only through the next analysis (the person starts "Re-analyse with my corrections", which uses the existing re-analysis endpoint and keeps v1/v2): a rejected line removes the medication facts read from it; a corrected line becomes one medication fact (`ur_<item>`, the person's own review) built from the typed fields and run through the normal code (schedule parsing, course end date, registry lookup). No automatic run is started.

## Database

`supabase/migrations/20261027000001_evidence_review_and_snapshot.sql` (additive; rollback in `supabase/rollback/`): `patients.age_months/age_group` + `patients_snapshot_frozen` trigger, `evidence_reviews` with RLS (owner select/insert; `app_system` read-only while a run of that case is active), column grant for `app_system`. pgTAP: `22_evidence_review_and_snapshot.test.sql` (+ updates to `01_schema_and_privacy`).

## Frontend

`components/case/evidence-review.tsx` (+ `features/evidence/logic.ts`, `lib/api/http/evidence.ts`): shown on the documents page and in the report page whenever the case has a prescription. Percent-based overlays (exact at any size/zoom), focusable overlays with arrow-key movement, side panel on desktop and bottom sheet below 1024 px, words instead of scores, optimistic confirm/correct/reject with rollback and conflict refresh, double-submit disabled, explicit states (none, unreadable with the fix, detector unavailable, low confidence, picture failed to load). Strings are in `i18n/en.ts` under `evidence.*`.

## Not done / limits

* Hindi and Hinglish: every `evidence.*` string has a Hindi and a Hinglish version in `frontend/src/i18n/evidence-text.ts` (same `{en,hi,hinglish}` idea as the report, followed by the case's report language; English is the fallback). The rest of the UI catalogue is still English only.
* OCR language: the Docker image installs tesseract with English and Hindi data (`tesseract-ocr-hin`); the reader uses `eng+hin` only when `tesseract --list-langs` shows both, otherwise `eng` as before.
* The mark detector is the existing conservative baseline (no confidence); on real photos it will miss and mis-type marks. Association to a printed line needs tesseract boxes; without them marks stay unassigned.
* A PDF prescription has no raster page here, so it gets no evidence (`not_present`).
* Marks do not feed the case report at all (by design); the neutral notes are returned by the evidence API only.
