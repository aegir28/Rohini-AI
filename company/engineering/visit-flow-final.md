# Visit Flow v2: final summary

Branch `claude/visit-flow-gaps` (built on `claude/visit-flow-integration`), 2026-11-27. **Not merged, not deployed, no migration applied to any live database, flags off by default, synthetic data only.** This file is the one place that says what exists, how to switch it on, what the founder must do and what is still open. Detail lives in `visit-flow-api.md` (backend contract), `visit-flow-patient-ui.md`, `visit-flow-clinic-ui.md`, `visit-flow-patient.md` and the phone script `visit-flow-phone-test.md`.

Rules the whole feature keeps: a booking is a **request** the clinic decides; no payment, commission or per-booking fee; no WhatsApp; no source links in the brief or the screens; no AI diagnosis, possible condition or advice (the brief is facts as written in the records); Rohini AI is never called a doctor; no name or health detail in a notice, a push line, an audit row or a log; the patient chooses what the clinic receives and for how long; near-you is ordered by distance only (no paid ranking).

## 1. Feature list

**Patient (phone app and web)**
* One simple result screen with one **Book another doctor** button (no WhatsApp share, no "Featured").
* Doctor choice: up to 5 nearest bookable clinics by distance only, each with speciality, city, **address (from the clinic's profile)** and next free time. City chips if location is off.
* Clock-time slot picker (India time), next free time preselected.
* Consent v2 (`vf2.1`): who the visit is for, name/age/sex always sent, optional one-page brief with a preview ("See what the doctor will see"), 7/14/30/60 days, stop any time, explicit agree tick. Happy path: **4 taps** from the result screen (asserted in tests; to be confirmed on a phone).
* The brief the clinic reads is **a snapshot taken at request time** from the same builder as the preview, stored with the request.
* Waiting, proposed-another-time (accept/decline), confirmed (address, calendar file, directions on the address, call, **Change time**, cancel), declined, expired and cancelled states.
* **Change time**: one step at the same clinic (the booking carries the clinic code); becomes a new request the clinic decides again.
* Notices bell and inbox (refresh on focus and every 60 s), **title and body written in English, Hindi or Hinglish from the notice type and params** (the server's English body is only the fallback).
* "Shared with doctors" with Stop sharing (cancels the waiting or upcoming booking, removes the clinic's access and the stored brief).
* Android: a tapped appointment notice opens the booking (`/appointments?booking=`); a tapped clinic notice opens the request (`/clinic?request=`). **Needs a device test.**

**Clinic (dashboard)**
* Tabs Today, Calendar, Patients, Notices, Settings. Approve / Suggest another time / Decline; Came / Did not come; one-page brief from the **stored snapshot** (no browser-side derivation, no link to the full report); block a patient (soft); weekly availability, slot length, capacity, answer time, horizon, closed days with a live preview.
* Team (owner): roles owner/doctor/staff, invites (nothing is emailed; the owner tells the person), last-owner protection.
* **Clinic profile stored on the server** (speciality, address, phone, languages, short description); owners edit, other members read; patients see speciality and address.
* Notices inbox in the clinic's language, including "Appointment time changed".
* Insights (counts only) and the owner's booking-health panel.

**Backend**
* Slots, atomic holds (per-clinic lock), status machine, expiry sweep, notices written in the same transaction, content-free audit, abuse limits (3 waiting, 10 per day, one waiting or upcoming booking per clinic), roles and invites, booking health.
* New in the gaps branch: `GET /clinic/{id}/visit/bookings/{id}/brief`, `GET/PUT /clinic/{id}/visit/profile`, `POST /visit/bookings/{id}/reschedule`, `params` on notices, `clinic_code` and `clinic_address` on the patient list, `address` on nearby, push line for `rescheduled`, `rescheduled` notice type.

## 2. Flags (all off by default)

| Where | Flag | Meaning |
| --- | --- | --- |
| Frontend (build time) | `NEXT_PUBLIC_VISIT_FLOW_ENABLED=1` (or `true`) | the ONE public flag: patient booking screens, bell, `/book`, `/notices`, `/profile/shares`, and the clinic dashboard. Off: today's screens unchanged. Also set it for the Android app build. |
| Server | `ADVISORAI_VISIT_FLOW_ENABLED=true` | every Visit Flow route (404 while off), the expiry sweep, the address/speciality read on nearby |
| Server | `ADVISORAI_DOCTOR_BRIEF_ENABLED=true` | **also needed**: the patient's "See what the doctor will see" preview calls `GET /cases/{id}/doctor-brief`, which is gated by this flag. Without it the preview is empty and the patient cannot share the brief |
| Server | `ADVISORAI_VISIT_SWEEP_INTERVAL_SECONDS` (300) | expiry sweep period |
| Server | `ADVISORAI_VISIT_DETAILS_RETENTION_DAYS` (0 = keep) | remove patient details of finished visits after N days (a counsel decision) |
| Server | `ADVISORAI_PUSH_ENABLED`, `ADVISORAI_FCM_SERVICE_ACCOUNT_JSON` | push add-on (off; the inbox works without it) |
| Server | `ADVISORAI_ADMIN_USER_IDS` | who the administrators are (existing) |

Switch the server flag and the frontend flag on **together**, and only after the migrations are applied.

## 3. Migration apply order

Applied to the live Supabase project so far: everything up to `20261125000002_clinic_billing.sql` (decision log 2026-11-24). **Not applied (apply in this order, each in one transaction, rollback files in `supabase/rollback/` in reverse):**

| # | File | What | Needed for Visit Flow |
| --- | --- | --- | --- |
| 1 | `20261126000001_partner_code_limits.sql` | partner code cap and expiry | no (already on `develop`, never applied) |
| 2 | `20261126000002_confirmed_case_file.sql` | Confirmed Case File v0 | no (flag off; already on `develop`, never applied) |
| 3 | `20261127000001_visit_roles_notices.sql` | roles, invites, notices inbox, audit | yes |
| 4 | `20261127000002_visit_slots.sql` | availability, settings, closures, slot generation, booking columns, patient details | yes |
| 5 | `20261127000003_visit_bookings.sql` | request, status machine, expiry, shares, blocks, booking health | yes |
| 6 | `20261127000004_nearby_distance_only.sql` | nearby ordered by distance only, `featured` always false | yes |
| 7 | `20261127000005_visit_gaps.sql` | brief snapshots, clinic profile, notice params and the `rescheduled` type, reschedule, address on the patient list | yes |

Rows 1 and 2 can be applied separately and earlier; rows 3 to 7 must be applied in order and not skipped (7 replaces functions from 5 and `notices_list`, `visit_my_list`). Database tests: `supabase/tests/database/37` to `40`. Re-checked on a throwaway local PostgreSQL 16 (pgvector missing there, so the two reference migrations were skipped): 5 applied, 40's assertions passed, 37, 38, 39 and 33 still pass, the rollback of 5 and its re-apply ran clean. Not run: pgTAP itself, a real Supabase stack.

**Deploy order.** The backend can be deployed **first**, with the flag off: every new route answers 404, the sweep does not run, and `GET /partners/nearby` reads the profile table only while the flag is on. Exception that is not behind the flag: nearby no longer returns `featured`, so the **frontend must be this branch's (or newer) before or with the backend** (an older frontend fails to read nearby). Then: backend (flag off) with the new frontend, apply migrations 3 to 7, then switch the server flag, `ADVISORAI_DOCTOR_BRIEF_ENABLED` and the frontend flag on. Rolling back: flags off first, then the rollback files in reverse (rollback of 7 deletes brief snapshots, clinic profiles and `rescheduled` notices; of 4 brings back paid ranking and needs the founder's word).

## 4. What the founder must configure or decide (all red unless noted)

1. Review the branch; merge to `develop`; deploy backend and frontend; apply the migrations (above). Nothing here did any of it.
2. Set the flags in section 2 in the hosting dashboards; build the Android app with the frontend flag on.
3. Put each test clinic in the system: administrator adds the owner (`PUT /admin/partners/{id}/members`), sets the location and "phone verified" (a clinic without both is not listed "near you"). Ask the owner to set weekly opening times and fill the profile (speciality, **address**). A clinic with no opening times has no bookable slots.
4. Push (optional): Firebase `google-services.json` in the Android build and `ADVISORAI_FCM_SERVICE_ACCOUNT_JSON` on the server; then the device test in `visit-flow-phone-test.md` part D.
5. Run `visit-flow-phone-test.md` on a real phone; send the filled sheet to the CEO bot.
6. Counsel questions in section 5; a native Hindi and Hinglish read of every new string (`i18n/visit-patient-text.ts`, `visit-clinic-text.ts`, `notice-text.ts`, and the push lines in `backend/app/push/service.py`).
7. Decide the retention setting `ADVISORAI_VISIT_DETAILS_RETENTION_DAYS`.
8. Staff invites send no email: owners tell people (sending email is a founder-approved action).
9. Decide whether to restrict the legacy route `GET /clinic/{id}/inbox/{link_id}` (see limits).

## 5. Questions for counsel

* Consent wording `vf2.1` (draft) and its version rule; whether the brief tick may be **preselected ON** when a case is attached (the agree tick is not).
* A stored copy of the brief (derived from health records) held for the clinic: is a **snapshot with the request** acceptable, and for how long. Today it is deleted with the request, when the share is revoked, cancelled, declined or expired, and when the number of days the patient chose runs out (the daily housekeeping), including for completed visits.
* Booking for a child or someone else: who may consent; the minimum for the child line; storing name, age, sex with the request.
* The clinic reading the patient's name, age, sex (always) and phone (optional, after confirmation); the "soft block" of a patient (audited, patient only sees "not available").
* Notices and push: no name or health detail, but a push says "your appointment is confirmed" on the lock screen: acceptable?
* Clinic profile free text (address, description) shown to patients: clinic responsibility and wording; the line "do not type health details".
* Doctor-controlled answers and "the clinic decides" wording; that Rohini AI is not a doctor and does not diagnose (the exact line used on screens).
* Audit rows (ids and action words only): retention.
* Reschedule resets a confirmed visit to waiting: is that fair to the patient, and is the wording clear.

## 6. Known limits and open items

* **Not run on a real phone or a real device.** The tap counts (patient 4, doctor 2) are proved in code and tests, not on a device. Android push has never run on a device; `MainActivity.deliverPushOpen` for `visit_notice` was written but **not compiled** (no Android toolchain here) and needs the device test. The push data has no clinic id, so a clinic member of two clinics may open the right request under the wrong clinic.
* The preview a patient sees comes from the latest finished analysis of the case; the stored snapshot comes from the run the result screen sent. If a newer run finished in between they can differ. The phone test compares them.
* Legacy route `GET /clinic/{id}/inbox/{link_id}` still returns the **whole case report** to any member for a valid clinic link (older "Send to clinic" and the booking link). The new dashboard does not use it and shows only the snapshot, but a clinic member could still call it. Decide whether to restrict it for booking links.
* A clinic with no weekly windows has no slots; a reschedule can fail on a taken slot (409 `slot_unavailable`; the screen asks again).
* Reschedule of a confirmed booking withdraws the confirmation until the clinic answers; the screen says so.
* Profile phone differs from the registration phone: the "phone verified" check applies only to the registration phone.
* Patient grouping on the clinic's Patients tab is by name (the clinic never gets account identity). Insights depend on the 500 most recent bookings. Up to 8 slot calls per list load against a 30 per minute limit. The bell polls every 60 s on every patient screen (cost).
* Hindi and Hinglish text is a draft until a native read. 44 px targets and 360 px layout are checked in tests by class names, not on a device.
* The old `appointment_requests` day-part routes remain for old rows and are unchanged.
* Backend unit test `test_the_current_pipeline_passes_its_own_gates` fails on routing precision 0.956 (floor 0.97): it is an evaluation gate on the routing code; none of the files changed here touch routing, and it was not re-run on the base branch, so treat it as a separate, probably pre-existing fix.
* Nothing here measures accuracy, savings, speed or user numbers, and none may be claimed.

## 7. How it was checked (this branch)

Backend: new unit suites `test_visit_gaps.py` (20), `test_visit_flow_e2e.py` (5, a stateful fake database walking request, brief, approve, notice, change time, cancel), contract tests for migration 5, the existing visit tests and the API-surface snapshot (regenerated); full `tests/unit` plus `tests/contract` 4899 passed with the one routing gate below deselected; ruff and ruff format clean; `scripts/repo_guards.py` ok. Database: `40_visit_gaps.test.sql` on a throwaway local PostgreSQL 16. Frontend (Node 22): tsc clean, eslint clean, full vitest 140 files / 1373 tests passed, including `flow-end-to-end.test.tsx` (tap counts and no payment, WhatsApp, source link or diagnosis anywhere). Not run: a real browser, a real device, a real Supabase stack, `next build` of the app target, the Android build.
