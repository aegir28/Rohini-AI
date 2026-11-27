# Booking flow gap audit: the app today vs the founder's six-point flow

Status: written progressively, audit of the code on branch `claude/relaxed-gauss-mb0xu4` at commit bd62c3b, 2026-11-27. Nothing was changed in code. Every claim cites a file path read for this audit. "UNVERIFIED" marks anything not confirmed in code.

Fixed rules respected in every recommendation: no commission or per-booking fee, no paid ranking, no WhatsApp, the doctor decides, no source links, short and simple UI.

## 0. One-page verdict

A request-based booking flow exists end to end in code (patient asks, clinic confirms or declines, patient is told, day-before reminder, attendance, opening hours, owner approval). It is a **request for a part of a day**, not a booking of a time slot, and it is **not wired to the founder's order of screens**:

- The main result screen has no booking button on the screen the founder calls "the easiest result". The one entry is a "Send to clinic" button on a different, longer result view (the chat thread), and it leads to a map list, not to a doctor and slots.
- The clinic does not get the patient's details or a short brief. It gets the patient's full dashboard report and a label the patient may or may not have typed.
- Notifications are Android-only, opt-in, generic text, and there is no in-app inbox, no deep link from the notice, and no auto-refresh. A clinic must remember to open the app.
- A confirmed appointment cannot be cancelled or rescheduled by the clinic, and the patient is not told if the clinic cannot honour it.

Patient taps today: **7 taps minimum (8 with the Android location dialog)** from result to "request sent", plus 3 taps later to see the answer. Doctor taps today: **3 taps** from the notice to Confirm, plus 2 more to see the case.

---

## 1. Point 1: the patient gets only the easiest result (short summary plus questions to ask the doctor)

### What exists today
There are **two different result screens**, and they disagree:

| Screen | File | What it shows |
| --- | --- | --- |
| Result inside the chat thread (what a patient lands on after a review) | `frontend/src/components/app/report-message.tsx` (`ReportMessage`), mounted by `frontend/src/components/chat/case-conversation.tsx:381` | Urgent note if any; title plus one summary paragraph; a **findings list** (up to 3 (`MAX_FINDINGS`), each with label and evidence); the questions card; button "Send to a clinic near me"; button "Full report" |
| Result page `/cases/{id}/report` | `frontend/src/app/(app)/cases/[caseId]/report/page.tsx` with `frontend/src/components/report/result-summary.tsx`, `top-questions.tsx` | A short overview (bullets) plus the **top 3 questions**, then three buttons (Share, Listen, Re-analyse), then a collapsed "More details" block holding all questions, "Share with a doctor", the doctor link, doctor review, full report, "How we got this" |

The result page (`/report`) is close to the founder's wish: summary plus top questions first, the rest collapsed. The chat-thread result is heavier (findings list and a second CTA).

### Current step-by-step flow (patient)
1. Review ends; the chat thread shows `ReportMessage` (summary, findings, questions, two buttons).
2. Tap "Full report" (1 tap) to reach `/cases/{id}/report` (summary plus top 3 questions, `ResultSummary`).
3. Everything else sits behind "More details" (1 more tap). Printing opens everything.

### Missing or confusing
- Two result screens with different content; the founder's "nothing else on the main screen" is only true of `/report`, and a patient may never see it (the chat result shows findings and a different CTA).
- `/report` still has Share, Listen and Re-analyse buttons next to the summary. Share copies the page URL (`window.location.href`), which for a signed-in page is not a usable link for another person.
- Neither result screen carries the booking button (see point 2).
- The summary is one overview list built by `buildOverview` (`frontend/src/components/report/overview.ts`); how short it is depends on the case. UNVERIFIED for very long cases.

---

## 2. Point 2: one button, then doctor or clinic, available timings, tick a slot, confirm

### What exists today (files)
- Entry buttons: `report-message.tsx:183-191` ("Send to a clinic near me", testid `send-to-clinic`, links to `/nearby/?case=..&run=..`); sidebar link "Nearby" `frontend/src/components/layout/sidebar.tsx:136`; first-run location prompt `frontend/src/components/nearby/first-run-prompt.tsx`.
- List of clinics: `frontend/src/components/nearby/nearby-care.tsx` (card per clinic: name, kind, specialty, city, distance; buttons Request appointment, Call, Directions, optional external Book link; a quiet "report listing" control). Backed by `partners_nearby` in `supabase/migrations/20261121000001_clinic_safety.sql` (25 km, 10 results, hides reported and unverified-phone partners).
- Request form: `frontend/src/components/appointments/request-appointment.tsx` at `/appointment?code=..` (`frontend/src/app/(app)/appointment/page.tsx`): day (next 14 days, only days with an open part), part of day (Morning 9-12, Afternoon 12-4, Evening 4-8), optional typed name or phone ending, optional case picker (preselected when coming from a result), consent checkbox, "Send request".
- Server: `POST /appointments` `backend/app/api/appointments.py`, `AppointmentService.request` `backend/app/services/appointments.py`, DB function `appointment_request` in `supabase/migrations/20261123000001_clinic_schedule.sql`.
- Patient's list: `/appointments` (`my-appointments.tsx`): status pill, clinic's reply note, Call button when confirmed, Cancel while waiting or confirmed.

### Exact current flow and tap count (patient)
From the chat-thread result (the only place with the entry button):

| # | Action | Taps |
| --- | --- | --- |
| 1 | Tap "Send to a clinic near me" | 1 |
| 2 | Tap "Allow location" on the Nearby screen (skipped if the first-run prompt was already accepted, which auto-locates via `?locate=1`) | 1 |
| 2b | Android's own location permission dialog (first time only) | +1 |
| 3 | Tap "Request appointment" on one clinic card (no timings shown here) | 1 |
| 4 | Tap a day | 1 |
| 5 | Tap a part of day | 1 |
| 6 | (Optional: type name or phone ending; the case is already attached) | 0 |
| 7 | Tick the consent checkbox | 1 |
| 8 | Tap "Send request" | 1 |
| | **Total** | **7 (8 first time, with the OS dialog)** |

To see the answer later: menu (1), Settings (1), "My appointments" row (1) = **3 taps**, or Menu, Nearby, link at the bottom = 3 taps. `/appointments` is not in the patient sidebar (`sidebar.tsx`); it is reachable from the sent screen (1 tap), the bottom of Nearby, and Settings (`profile/page.tsx:200`).

From the `/report` page there is **no** booking button, so the path is: Menu, Nearby (the case is not attached; Nearby only carries `case` and `run` when coming from the chat result), then steps 2 to 8.

### What the patient sees and what is missing
- **Sees:** a clinic or doctor listing; then a day grid and three coarse windows. **Does not see** a specific doctor name, photo, qualification, fee, language, or specialty beyond one free-text word. A "partner" is one row of kind clinic, doctor, hospital or lab (`supabase/migrations/20261122000001_clinic_appointments.sql`); there is no separate doctors table.
- **No clock times.** The founder wants "available timings, tick a slot". Today the slot is morning, afternoon or evening; the exact time is whatever the clinic types in the reply note afterwards ("Come at 10:30"). The patient cannot choose a time and cannot see what the clinic offers inside a window.
- **Timings are shown on the second screen, not next to the clinic.** The list shows distance, not "next free slot".
- **It is a request, and says so** (`appt.intro` in `frontend/src/i18n/appointments-text.ts`: "Until it says Confirmed, this is a request, not a booking"). That is honest, but the founder's word is booking with a tick and confirm.
- **Nearby is a location-first map list, not a second-opinion chooser.** Ordering is `featured desc, distance asc`. `featured` is true for paid hospital-tier partners (`admin_partner_set_subscription` in `20261120000001_clinic_workspace.sql`: `featured = (p_tier='hospital' and p_status='active')`), and the card shows a "Featured" badge (`nearby-care.tsx`). **This is paid ranking and conflicts with the founder's rule.** Flagged as gap G7.
- No "another doctor" framing: nothing tells the patient "this is for a second opinion or a change of treatment", and no indication whether this clinic is the one that already treats them.
- QR and install link for a clinic: `clinicInstallLink` (`frontend/src/lib/links.ts`) is a Play Store link with a referrer that "a future release can read"; today the patient must type the clinic code at `/send` or find the clinic in Nearby. There is no deep link from a clinic's own link to its booking screen.
- Booking is also reachable without a case; the case attach is optional and the typed label is optional, so a clinic can receive a bare request with no context.

### Request limits that exist (anti-spam)
Max 5 waiting requests per account across all clinics; one open request per account per clinic per day-and-part; day must be today to 30 days ahead (IST); closed or full parts refused with 409 (`appointment_slot_unavailable`); a clinic that is not taking patients reads as "not found". See `20261122000001` and `20261123000001`.

---

## 3. Point 3: the clinic gets a notification and an approval request; on approval the patient is told in the app

### What exists today
- Clinic side: `frontend/src/components/appointments/clinic-appointments.tsx` (list of requests, waiting first; each row has an optional note field, Confirm and Decline), `clinic-today.tsx` (banner "N requests waiting", today's confirmed appointments with Came / Did not come).
- Server: `GET /clinic/{id}/appointments`, `POST /clinic/{id}/appointments/{id}/decision` (`backend/app/api/appointments.py`); DB `clinic_appointment_decide` (`20261122000001`).
- Push on request: `AppointmentService._notify_clinic` sends to every member, text "You have a new appointment request." (`backend/app/push/service.py` `REQUEST_BODY`).
- Push on answer: `_notify_patient` sends "Your appointment request has an answer." (`ANSWER_BODY`), the same text for Confirmed and Declined.
- Day-before reminder: `backend/app/services/appointment_reminders.py`, runs only 17:00-20:00 IST, one "You have an appointment tomorrow." per confirmed appointment; optional SMS channel via `backend/app/reminders/dispatcher.py` (only if the patient opted in and a provider flag is on; WhatsApp is not used).

### Exact current flow and tap count (doctor)
| # | Action | Taps |
| --- | --- | --- |
| 1 | Tap the push notice (opens the app; no deep link, see below) | 1 |
| 2 | App opens in the remembered view; a clinic member lands on `/clinic` (`features/role/role.ts` `pickMode`) | 0 |
| 3 | Tap the "N requests waiting" banner to scroll to the list (the list sits below the plan card, Today, so scrolling is needed) | 1 |
| 4 | (Optional) type a note for the patient | 0 |
| 5 | Tap Confirm (or Decline) | 1 |
| | **Total to approve** | **3** |
| 6 | To see what the patient sent: tap "Open the case they sent" | +1 |
| 7 | To return: tap Back | +1 |

### Patient told on approval: how, really
- Push only, **Android app only, and only if the patient allowed it.** `frontend/src/features/push/push.ts`: push is off unless the build sets `NEXT_PUBLIC_PUSH=1`; `pushSupported()` needs the native Android shell; the permission is asked once, when the patient starts their first review (`offerPushAfterFirstReview`, called from `chat-home.tsx:141`) or from the Settings switch. A patient who said no, or uses a browser, gets nothing.
- On the server push needs `ADVISORAI_PUSH_ENABLED=true` and the FCM service account (`docs/push-notifications.md`); off by default. The Android code "has not been compiled or run on a device" per that doc. UNVERIFIED whether this is live in production.
- Tapping an appointment notice **does nothing special**: `mobile/android/app/src/main/java/ai/rohini/app/MainActivity.java` `deliverPushOpen` only handles `kind == "summary_ready"`. An appointment notice just opens the app.
- **No in-app inbox or bell exists** (no notifications component in `frontend/src`). The only "in-app" answer is the status pill on `/appointments`. That screen does not poll (`useMyAppointments` in `frontend/src/features/appointments/hooks.ts` has no `refetchInterval`); it refreshes on open and after the patient's own mutations (`invalidateQueries`).
- The clinic's list also has no polling: a doctor with the screen already open does not see a new request until reload.
- **The notice text cannot say "confirmed" or "declined".** It says "has an answer" for both (by design: no health or clinic detail on a lock screen). The patient must open the app to learn the outcome, then find `/appointments` (3 taps).
- Confirmation text on the sent screen promises "we will tell you when it does" (`appt.sent`). That promise is only true for Android users who allowed push.

### Doctor notification: how, really
- Same Android-only, opt-in push. A clinic member is **never prompted** to enable push: the one-time prompt is tied to the patient's first review (`chat-home.tsx`), and a clinic's own Settings page shows the notifications switch only in the Android app (`profile/page.tsx`). So a new doctor who has never run a review is not subscribed unless they find the switch.
- No email, SMS or phone-call fallback to the clinic for a new request. The SMS dispatcher is patient-reminder only.
- A request not answered by the day expires silently (`appointment_my` shows "No answer in time"); neither side is told at the time (no job sends a "no answer" notice and no chaser goes to the clinic).

### Missing or confusing (point 3)
- No in-app notification centre; no badge on the menu for "requests waiting" (the banner exists only inside `/clinic`).
- Clinic cannot cancel or reschedule a confirmed appointment: `clinic_appointment_decide` only acts on `status='requested'`; the clinic has no cancel button; the patient is not told. Only the patient can cancel (`appointment_cancel`), and the clinic is **not notified** when they do (no `_notify` in `cancel`).
- Decide and Confirm carry no time: the clinic must type it in the 200-character reply note.
- No "propose another day" action; the clinic can only Confirm or Decline.
- No expiry sweep or reminder to the clinic for stale requests ("clinic not responding").

---

## 4. Point 4: after booking, the doctor gets a short brief with the patient's details, with consent

### What exists today
- The request can attach one finished case. The DB creates a hidden share link bound to that partner (`case_share_links.partner_id`, `consent_at`) and the clinic opens it at `/clinic/{partnerId}/{linkId}` (`frontend/src/app/(app)/clinic/[partnerId]/[linkId]/page.tsx`) via `clinic_inbox_open` (`20261120000001`), which returns the **full frozen `case_report` JSON** the patient has.
- The doctor sees the same `Dashboard` component as the patient (`frontend/src/components/dashboard/dashboard.tsx`): simple view, next steps, missing records, questions, urgent help, and the "checks" toggle with all details. A watermark reads "Doctor · clinic-case".
- A neutral clinician summary does exist in the product, `second_opinion_brief` (`backend/app/orchestration/journey_questions.py:698`, rendered by `frontend/src/components/medical/second-opinion-brief.tsx`), but it lives in the patient's `PatientReport` (section 10), **not** in the `case_report` the clinic opens, so the doctor never sees it. It is also only produced when a question is classed `second_opinion_doctor`.
- A "doctor link" for people with no account (`/shared`, `backend/app/api/case_share.py`, `DoctorLinkPanel`) is a separate feature and not part of booking.

### What data is shared with the clinic, and under what consent
| Data | Shared when | Consent | Evidence |
| --- | --- | --- | --- |
| Requested day and part of day | Always, with a request | Consent checkbox is required in the form; backend then sends a constant `consent: true` (`frontend/src/lib/api/http/index.ts:532`, `AppointmentService.request` passes `true`), so consent is enforced only by the checkbox in the UI, and the DB records `consent_at` as `now()` default, not as a user-supplied value | `request-appointment.tsx`, `20261122000001` |
| Name or phone ending | Only if the patient types it (80 chars) | Same checkbox. Never read from the account | `appt.label` text, `appointment_request` |
| The attached case's full report | Only if a case is attached | Same checkbox (text: "I agree to share what is above with {clinic}. They can see only what I choose here."). Link expires after 60 days | `appt.consent`, DB function |
| New or returning flag | Always | Same | `is_new_patient` |
| Account identity (email, phone, name, age, sex) | **Never returned to a clinic member** | n/a | comment in `20261122000001`: "The patient's identity is never returned to a clinic member" |

So today the clinic receives **no structured patient details** (age, sex, phone, name) unless the patient types them into a free label or they appear in the report text. UNVERIFIED whether the report's text items state age and sex; the `case_report.v3` schema (`frontend/src/domain/case-report.ts`) has no demographics block.

### Consent gaps
- One tick covers day, label and the whole case. There is no per-item choice ("send my summary, but not my name").
- **No way to withdraw.** Clinic-bound links are deliberately excluded from the patient's own link list (`case_share_list` in `20261120000001`: `where ... partner_id is null`), and `DoctorLinkPanel` only lists those. So the patient cannot see what they sent to which clinic, cannot revoke it, and the clinic keeps access for 60 days (unless the partner is deleted).
- No audit trail the patient can read of when a doctor opened the case; the clinic's own stats count opens, the patient is not shown.
- Cancelling an appointment does **not** revoke the attached case link.
- Consent text names the clinic but does not say "for how long" (60 days) or that the doctor can open the full report.

### Missing or confusing (point 4)
- No short brief; the doctor must read a full dashboard. Opening the case takes one tap, but the first screen is a general patient dashboard, not "what do I need in two minutes".
- No patient details block (age, sex, contact) for identification at the desk, other than the optional typed label.
- Wrong-person risk: the label is free text and optional; two patients can both be "A patient". No identity check at the desk.
- Children: no minor flag, no parent or guardian consent path, no age in what the clinic sees. A parent can attach a child's case under their own account label. See risks in section 9.

---
## 5. Point 5: doctor, clinic and hospital dashboard (admin panel)

### The clinic workspace today (`/clinic`, `frontend/src/components/clinic/clinic-workspace.tsx`)
Shown only to members of a clinic (`partner_members`). Top to bottom, per clinic:

| Order | Widget | File | What it holds |
| --- | --- | --- | --- |
| 1 | Name and plan status line | `clinic-workspace.tsx` `StatusLine` | Trial days left, Active, Payment overdue, Cancelled, Trial over |
| 2 | Plan and billing card | `clinic-billing.tsx` | Trial end, paid-through, Google Play subscribe, manage link, invoices. Backend flag `clinic_billing_enabled` is **false by default** (`backend/app/core/config.py`), so paying is manual invoice only until the founder switches it on |
| 3 | **Today** | `appointments/clinic-today.tsx` | "N requests waiting" banner (scrolls), today's confirmed appointments grouped Morning/Afternoon/Evening with New-patient tag, reply note, "Open the case they sent", Came / Did not come; one tile "Did not come, last 30 days" |
| 4 | Appointment requests | `appointments/clinic-appointments.tsx` | Up to 200 rows, waiting first; per row: label, date and part of day, New or Seen-before tag, status pill, optional note, Confirm, Decline, open case |
| 5 | Your hours | `clinic/clinic-schedule.tsx` | 7 days by 3 parts grid of open/closed toggles, one capacity number (1 to 200, default 10) for every part; Save; "Open every day" reset |
| 6 | Last 30 days numbers | `clinic-workspace.tsx` `Stats` | Cases received, cases opened, "estimated minutes saved" (opened x 2, labelled an estimate), plus Nearby taps: viewed, called, directions, booked |
| 7 | Share card | `clinic-workspace.tsx` `ShareCard` | Clinic code, QR (Play Store link), Copy link, a **WhatsApp share button** (`wa.me` link), Print sign |
| 8 | Inbox | `clinic-workspace.tsx` `InboxList` | Cases sent, newest first, New or Opened tag, Open case |

Other clinic-side screens: `/clinic/apply` (register a clinic or doctor, with "application pending/approved/rejected" state), `/clinic/{partnerId}/{linkId}` (case view).

### What is missing for a doctor
- **No calendar view** (week or day with times). "Today" lists by part of the day only; there is no list of future confirmed appointments at all (the Today widget filters `date === today`; confirmed future ones appear only inside the flat request list among all history).
- **No patient list or history** (no returning-patient view, no past visits per patient; the clinic cannot even identify a patient across requests, by design).
- **No search or filter** on requests or inbox. 200-row cap with no paging.
- **No per-doctor split inside a clinic or hospital.** Members all see everything; there are no roles (owner, doctor, receptionist); only the owner can add a member, by email, through the API (`admin_partner_member_add`); no UI.
- **No exact time-slot management**, no blocked dates or holidays (one weekly pattern; no per-date override), no different capacity per part (one number for all).
- **No notification settings** and no in-app notice centre for the clinic.
- **No profile editing** by the clinic (name, specialty, city, languages, phone, photo). Those are set by the owner during approval.
- **WhatsApp**: the Share card includes a WhatsApp button. This conflicts with the founder's "no WhatsApp" rule and should be removed or replaced (gap G9).
- Order of widgets puts billing above the day's work; the doctor's most important item (waiting requests) is not the first thing on the screen.

### The Owner (admin) console today
Owner is decided by the server (`ADVISORAI_ADMIN_USER_IDS`); the owner gets an "Owner" view with `ModeSidebar` entries (`frontend/src/components/role/role-parts.tsx`):
- **Clinics and doctors** (`frontend/src/components/admin/partners-console.tsx`, `/admin/partners`):
  - Applications waiting: Approve (with optional code, place as "lat, lng", tick "I called this number"), Reject.
  - Partner list: plan, trial end or price, "Switched off", "Hidden by patient reports", reports in 30 days, "Phone not verified"; buttons Phone answered, Clear reports, Save location.
- **Errors**, **Accuracy**, **Clinical review** (`/admin/errors`, `/admin/accuracy`, `/admin/clinical-review`): model quality and report review, not booking.
- **API only, no screen:** add a member by email (`PUT .../members`), set subscription tier and price, switch a partner on or off, set redemption limits, leads summary (ROI counts) (`backend/app/api/partners.py` `admin_*`), manual invoices and billing events (`backend/app/api/billing.py`, not read in depth for this audit).
- **Missing for the owner:** no view of booking health (requests per clinic, answer time, unanswered requests, no-shows, cancelled, declined rate), no way to message or deactivate a clinic that does not respond, no list of appointments, no complaint queue beyond the three-reports auto-hide.
- Onboarding steps for the owner are in `docs/launch/clinic-onboarding.md`; they depend on a phone call and manual map coordinates per clinic (pasting latitude and longitude).

---

## 6. Point 6: easy UI and few clicks for both sides

### Where it is already good
- Plain, large controls (48 px targets), three languages (English, Hindi, Hinglish) in every appointment string (`frontend/src/i18n/appointments-text.ts`, `clinic-text.ts`).
- The request form is one screen; consent and "request, not a booking" are in plain words.
- Doctor side: one confirm tap with an optional note; Came / Did not come on the day.

### Where it is not
- Patient: **7 taps and 3 screens** (chat result, Nearby list, request form), each with a different layout; a location permission step comes before any clinic is shown.
- Patient: two separate steps (day, then part of day) instead of one list of next free slots; the form also has two optional fields (label, case picker) and a consent checkbox before the send button.
- Patient must go to Nearby to find a clinic; there is no "my doctor" or "last clinic" shortcut. `/appointments` is hidden away from the sidebar.
- Doctor: confirmation is below a billing card and a Today card, and the notice does not deep-link to the request.
- The same word "case" is used for patient dashboards and clinic inbox; "Open the case they sent" opens a long dashboard.
- Time zone: the labels "Today" and "Tomorrow" in the day grid are built from the phone's own date (`nextDays` in `request-appointment.tsx`), while the server validates in IST (`ist_today`). A phone set to another time zone can see a mismatched day; low impact for India, noted for completeness.

---

## 7. Notification behaviour, in one table

| Event | Push to | Text | In-app | Needs |
| --- | --- | --- | --- | --- |
| Review summary ready | Patient | "Your summary is ready." Tap opens that case | Result appears in the thread | Android app, push on, permission granted |
| New appointment request | Every member of the clinic | "You have a new appointment request." Tap opens the app, no deep link | Banner on `/clinic` after reload | Android app on a member's phone, push on, permission granted, server push on |
| Clinic confirms or declines | Patient | "Your appointment request has an answer." (same for both) | Status pill on `/appointments` after reload | Same |
| Day before, confirmed appointment | Patient | "You have an appointment tomorrow." sent once, 17:00-20:00 IST | Not shown anywhere in-app | Same, or optional SMS if configured and patient opted in |
| Patient cancels | Nobody | none | Clinic list updates on its next reload | |
| Clinic cancels a confirmed appointment | Not possible today | none | none | |
| Request unanswered, day passes | Nobody | none | Patient pill "No answer in time" | |
| Application approved or rejected | Nobody | none | Status on `/clinic/apply` | |
| Case sent to clinic, clinic opens it | Nobody | none | Clinic's own counter | |

There is **no in-app inbox, no badge, no polling, no email, and no web push** for either side. Web and iOS users get no notices.

---

## 8. What would block the flow from working today

1. **Push may not be live.** It needs `NEXT_PUBLIC_PUSH=1` in the build, `ADVISORAI_PUSH_ENABLED=true` plus the Firebase service account on Render, `google-services.json`, and the doc itself says the Android code was never compiled or run on a device. Without it, a clinic is never told about a request and a patient is never told about an answer. UNVERIFIED in production.
2. **A clinic that is not approved, not located, or whose phone is not verified is invisible** in Nearby (`partners_nearby`). Every clinic needs a manual owner step (call, registration check, paste coordinates) before a single patient can see it. This is the first blocker for a real pilot.
3. **A clinic whose 30-day trial ends without a paid plan stops taking requests** (`clinic_accepting`: active, or trial not yet expired). Billing is off by default (`clinic_billing_enabled=false`), so the owner must record a manual payment or the clinic silently disappears for patients ("not taking appointment requests right now"). A `past_due` clinic is not accepting either (no grace for new requests).
4. **The booking button is not on the result screen the founder wants**; only the chat-thread result has it and leads to the location-first Nearby list.
5. **Doctor has to be a member of the clinic** and cannot be added from the app. Only the owner API adds a member by email, so the first doctor must be the applicant, and a second doctor needs an owner action.
6. **A patient who never installed Android notifications has no way to learn about the answer** except by opening `/appointments` by hand.
7. **Clinic QR does not open the booking screen**: it is a Play Store link; the clinic code must be typed at `/send` (which sends a case only and does not book).
8. **No identity for the doctor**: the clinic has no patient name, phone or age unless typed in the free label, so it cannot call a patient about a change.

---

## 9. Risks by theme (current state)

| Risk | Today | Severity |
| --- | --- | --- |
| **Privacy** | Full report goes to the clinic, with no way for the patient to see or revoke it; 60-day access; the doctor view has no field-level control; watermark is "Doctor" and a constant id | High |
| **Consent** | One checkbox for everything; backend assumes `consent: true`; consent text does not say how long or that the whole report is opened; no per-item choice; consent not logged as a separate event | High |
| **Children** | No minor flag, no guardian consent, nothing about age is shown to the clinic. DPDP Act 2023 requires verifiable parental consent for a child's data; not handled | High |
| **Wrong-person** | Label is optional free text; the clinic cannot tell two "A patient" rows apart or confirm identity | Medium |
| **Spam bookings** | Cap of 5 waiting per account and one per slot per clinic, but sign-in is the only identity check; a clinic with no hours set is open every day with no limit; waiting requests count against capacity and can fill a part of day with requests the clinic never answered | Medium |
| **No-show abuse** | Attendance is recorded and counted (30-day tile) but never used: no patient-side count, no limit, no flag to other clinics | Medium |
| **Clinic not responding** | No chaser to the clinic, no expiry notice to the patient, no escalation, no owner view of unanswered requests; reports against listings are the only signal | High |
| **Timezone** | Server logic is IST throughout (correct for India); device-local day labels in the form; reminder window fixed to IST evenings | Low |
| **Double booking** | `clinic_slot_open` counts rows then insert happens in a separate statement with no lock; two patients tapping at the same moment can overbook a part of day. A patient can also hold appointments at two clinics on the same day | Medium |
| **Clinic cancels or moves** | Not supported, patient is not told | High |
| **Paid ranking** | Featured hospital-tier partners are sorted first and badged | Conflicts with the founder's rule |

---

## 10. Prioritised gaps (effort S under 1 day, M 1 to 4 days, L over 4 days)

Each item is consistent with: flat plan only, no per-booking fee, no paid ranking, no WhatsApp, doctor decides, no source links, short UI.

| # | Gap | Why it matters | Effort | Main risks it addresses |
| --- | --- | --- | --- | --- |
| G1 | **Make the result screen exactly summary plus questions plus one "Book another doctor" button**, and make the chat-thread result match `/report` (drop findings list and second CTA there; add the button to `ResultSummary` too) | Points 1 and 2; today the button is on the wrong screen | S | Wrong place, tap count |
| G2 | **One-tap path to slots**: the button opens a short list of nearby doctors or clinics with their next free time shown on the card, then one screen with a list of slots to tick and a Confirm button; attach the current summary by default (no case picker); consent shown as one short sentence above the button, tap count 4 to 5 | Point 2 | M | Tap count |
| G3 | **Real clock slots** (for example 15-minute or 30-minute blocks a doctor publishes), replacing morning/afternoon/evening only, keeping capacity; clinic confirms a specific slot instead of typing a time | Point 2; patient "ticks a slot" | L | Double booking, confusion |
| G4 | **Doctor brief**: a 5-line pre-visit card at the top of the clinic's case view (summary, key findings, current treatment, what to ask, what is missing) plus a structured patient block (name, age, sex, contact) that the patient ticks to share, shown only after booking | Point 4 | M | Consent, wrong-person, saves consult time |
| G5 | **Consent v2**: separate ticks (appointment, summary, contact details), plain statement "visible to {clinic} for 30 days", a "Shared with doctors" screen for the patient to see and withdraw each share, withdrawal on cancel, and record the consent text version | Points 3 and 4 | M | Privacy, consent |
| G6 | **In-app inbox and deep links**: bell or badge for both sides (waiting requests, answers, reminders), deep link from every notice to the exact request or appointment, polling or refresh on focus; text on the notice distinguishes confirmed from declined without any health data; add SMS or email fallback to the clinic (not WhatsApp) | Point 3 | M | Clinic not responding, missed answer |
| G7 | **Remove paid ranking** from Nearby: stop sorting by `featured`, remove the "Featured" badge, order by distance and openness only | Founder rule; currently violated | S | Trust, rule conflict |
| G8 | **Clinic cancel and propose another time**: add "Cancel" and "Suggest another slot" to a confirmed or waiting request; tell the patient in-app and by notice; notify the clinic when the patient cancels | Points 3 and 6 | M | Wrong-person, clinic cancels |
| G9 | **Remove the WhatsApp share button** from the clinic's Share card (use Copy link and Print only); fix the QR to open the booking screen (needs the Play referrer to be read on first launch, or a small web landing page) | Founder rule | S for button, M for QR | Rule conflict |
| G10 | **Auto-expiry and chasers**: after 24 hours with no answer, nudge the clinic once; after the slot passes, tell the patient "no answer, here is the number" and free the capacity; owner view of unanswered counts per clinic | Clinic not responding | M | Spam, no response |
| G11 | **Doctor dashboard rebuild around the day**: first screen shows waiting requests, today's list, next days list; move billing and hours down; add a simple calendar or "next 7 days" list; add a returning-patient history by brief; add member roles and an invite-a-doctor screen | Point 5 | L | |
| G12 | **Minors**: ask "Is this for you or for a child?" at request time, collect the guardian's tick, show "Patient is under 18, booked by parent" to the doctor | Children risk | M | Children, consent |
| G13 | **No-show and spam controls**: patient-side count of confirmed-then-no-show, a soft limit (for example 2 per 90 days before requests need a call), cap on waiting requests per clinic per day when the clinic has set no hours, simple per-account rate limit | Abuse | M | Spam, no-show |
| G14 | **Atomic capacity check** (row lock or advisory lock in `appointment_request`) and block two same-day bookings by one patient at different clinics unless confirmed | Double booking | S | Double booking |
| G15 | **Owner booking panel**: requests, answer time, declines, no-shows and cancellations per clinic; screens for add member, switch on or off, set plan; no bulk messaging | Point 5 admin | M | Clinic not responding |
| G16 | **Doctor-side profile** (name, specialty, languages, photo, qualifications, registration number) shown on the card and the slot screen | Point 2 "sees the doctor" | M | Wrong-person trust |
| G17 | **Time zone**: build day labels from the server's IST list, not the device | Low | S | Timezone |

---

## 11. Top 10 gaps by priority (for the report)

1. G1 and G2: put the single "Book another doctor" button on the summary-plus-questions screen and cut the flow to 4 to 5 taps.
2. G4: doctor brief and structured patient block, shared only with consent.
3. G5 and G12: consent v2, visible and revocable shares, and child or guardian handling.
4. G6: in-app inbox, deep links, refresh, and a non-WhatsApp fallback so a clinic is told and a patient learns the answer.
5. G8: clinic can cancel or propose another time; patient and clinic both told of cancels.
6. G10: stale requests expire with notice to both sides; owner sees unanswered counts.
7. G3: real slot times chosen by the patient.
8. G7 and G9: remove paid ranking and the WhatsApp button (founder rules).
9. G11 and G16: day-first doctor dashboard, member roles, doctor profile on the card.
10. G13 and G14: no-show and spam controls, atomic capacity check.

---

## 12. Sources read for this audit
`frontend/src/components/{appointments,clinic,nearby,dashboard,app/report-message,report/result-summary,report/top-questions,layout/sidebar,layout/app-shell,role/role-parts,admin/partners-console}.tsx`, `frontend/src/features/{appointments,push,role}`, `frontend/src/i18n/appointments-text.ts`, `frontend/src/lib/{use-query,links}.ts`, routes under `frontend/src/app/(app)/{appointment,appointments,nearby,clinic,send,cases/[caseId]/report,admin}`, `backend/app/api/{appointments,clinic,partners,case_share,push,admin}.py`, `backend/app/services/{appointments,appointment_reminders,clinic,case_share}.py`, `backend/app/push/service.py`, `backend/app/main.py` (reminder wiring), `mobile/android/app/src/main/java/ai/rohini/app/MainActivity.java`, migrations `20261112000001`, `20261120000001`, `20261121000001`, `20261122000001`, `20261123000001`, `20261125000002` (header and status rules only), `docs/launch/clinic-onboarding.md`, `docs/push-notifications.md`, `docs/design-direction.md`. `docs/frontend-data-contract.md` was searched and has no appointment or clinic content. Billing internals (`billing.py`, Play webhook) were not audited in depth.
