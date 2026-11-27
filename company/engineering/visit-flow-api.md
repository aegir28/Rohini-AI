# Visit Flow v2: the backend contract

Status: built on branch `claude/visit-flow-backend` (2026-11-27). Not merged, not deployed, **no migration has been applied to any live
database**. Flag `ADVISORAI_VISIT_FLOW_ENABLED` is **off by default**. Synthetic data only. This is the document the frontend bots build
against. Plan: `company/product/visit-flow-v2-plan.md`.

Rules the backend enforces: a booking is a **request** the doctor decides; no payment, no commission, no per-booking fee; no paid ranking;
no WhatsApp; a notice, a push text, an audit row and a log line never carry a name or anything about health; the patient chooses what the
clinic receives and for how long; Rohini AI never presents itself as a doctor and nothing here diagnoses, prescribes or advises treatment.

## 1. Conventions

* Base path `/api/v1`. Every route needs `Authorization: Bearer <token>` (401 otherwise).
* While `ADVISORAI_VISIT_FLOW_ENABLED` is off, **every route in sections 3 to 9 answers 404** as if it did not exist. The old routes
  (`/appointments`, `/clinic/{id}/appointments`, `/clinic/slots`, `/clinic/{id}/schedule`, ...) are untouched and keep working.
* Wire keys are snake_case. Optional means **absent, never null** (the server omits an empty optional field; send an optional field
  only when you have a value; an explicit `null` is a 422).
* Times are real instants: ISO 8601 **with an offset**, for example `2026-12-01T10:30:00+05:30` (a trailing `Z` is accepted; a time with
  no offset is a 422). Responses give instants in UTC (`+00:00`); **show them in `Asia/Kolkata`** (UTC+05:30, no daylight saving). Dates
  (`created_at`) are ISO strings that start with `YYYY-MM-DD`. A day (`closures/{day}`) is `YYYY-MM-DD` in India time.
* Errors use the existing envelope `{"error": {"code", "message", "request_id", "details"}}`. **No new `code` values were added** (the
  frontend's error-text test lists every code). The screen tells refusals apart with `error.details.reason` (section 11).
* A person who is not a member of a clinic gets **404** from every clinic route, exactly like a clinic that does not exist.
* Roles: `owner`, `doctor`, `staff`. Matrix in section 8.

## 2. Status machine

```
                      patient asks for a slot (holds that slot)
                                    |
                                    v
                             +-------------+
        clinic confirms      |  requested  |      clinic declines (no reason needed)
      +--------------------- |             | ------------------------------+
      |                      +-------------+                               |
      |   clinic proposes        |   |   patient cancels / no answer in    |
      |   another time           |   |   time / slot begins                |
      |                          |   +-------------+                       |
      |                          v                 |                       v
      |              +---------------------+       |                 +-----------+
      |              | proposed_other_time | ---+  |                 | declined  | (final)
      |              +---------------------+    |  |                 +-----------+
      |        patient accepts |      | patient declines or cancels / expires
      |                        |      v           v
      v                        |   cancelled_by_patient (final)   expired (final)
 +-----------+  <--------------+
 | confirmed |
 +-----------+
   |    |    \
   |    |     \__ clinic cancels  --> cancelled_by_clinic (final)
   |    \________ patient cancels --> cancelled_by_patient (final)
   |
   +-- slot has begun: clinic marks  "came" --> completed (final)     "did not come" --> no_show (final)
```

* `requested` and `proposed_other_time` **hold their slot** (they count against its capacity); every final state releases it.
* A proposal moves the booking to the new slot; `requested_start` keeps the time the patient first asked for.
* A patient declining a proposed time ends the booking as `cancelled_by_patient`.
* Old rows made before Visit Flow v2 keep the old statuses (`cancelled`, day-part slots) and stay on the old routes; they never appear in
  the new lists.
* A waiting or proposed booking whose `expires_at` has passed **reads `expired` in every list immediately**, even before the sweep has
  run, and cannot be confirmed, proposed or accepted.

## 3. Slots (patient)

### `GET /visit/slots?code=<clinic code>&days=14`
`days` 1 to 60 (default 14; never beyond the clinic's own horizon). Only slots that still have room; **no counts**. A clinic that is not
taking patients, an unknown code and a clinic with no weekly windows all return `slots: []` with 200 (the screen cannot tell which, so a
stale code reveals nothing).
```json
{"timezone": "Asia/Kolkata", "slots": [{"start": "2026-12-01T04:30:00+00:00", "end": "2026-12-01T04:45:00+00:00"}]}
```
Slots exist only inside the clinic's weekly windows, on its slot grid (10, 15, 20, 30, 45 or 60 minutes), outside closed days and inside
the clinic's least-notice rule. Send the `start` back unchanged to book.

## 4. Booking (patient)

### `POST /visit/bookings`  (201)
```json
{
  "code": "CLINICA1",
  "slot_start": "2026-12-01T10:30:00+05:30",
  "consent": true,
  "consent_version": "vf2.1",
  "share": {"brief": true, "contact": false, "days": 30},
  "patient": {"name": "Asha K", "age": 41, "sex": "female", "booked_for": "self", "contact": "+91 98000 11166"},
  "case_id": "<uuid>", "run_id": "<uuid>"
}
```
* `consent` must be `true`. `consent_version` must equal the current version (**`vf2.1`**) or the answer is 422
  `reason: consent_version_outdated` with `details.current`. Bump it whenever the consent wording changes.
* `share.brief` (yes/no): the clinic may open the patient's finished case (the one-page brief). Needs `case_id` and `run_id` (both or
  neither); otherwise 422 `share_invalid`. `share.contact` (yes/no): the clinic sees the phone number once the booking is confirmed; needs
  `patient.contact`. `share.days` 1 to 60, default 30: how long the clinic keeps access to the brief (the patient chooses).
* `patient` is stored **with the request** (own table, deleted with it), never in the case row. `age` 0 to 120; `sex` `female|male|other`;
  `booked_for` `self|someone_else` (default `self`); `contact` optional, stored only if `share.contact` is true.
* **Brief snapshot (migration 5).** When `share.brief` is true the server builds the one-page brief at request time from the finished case with
  the pure `build_doctor_brief` (the same function as the patient's preview) and stores it with the request, so the clinic sees exactly
  what the patient saw. Built before the booking exists: an unfinished case is 409 `SHARE_LINK_NOT_READY` and nothing is written. If the
  snapshot cannot be stored the booking is cancelled again. It is deleted with the request, when the share is revoked, cancelled, declined
  or expires, and by the daily housekeeping when the chosen share period ends.
* Response: `{"id": "<booking id>"}`. The clinic's members get a `new_request` notice.
* The request is held until `expires_at` = the earlier of (now + the clinic's answer time, default 24 hours) and the slot time.
* Abuse limits (all return 409 with `details.reason`): `slot_unavailable` (slot taken, off the grid, closed, or **the clinic has blocked
  this account: deliberately indistinguishable**), `too_many_pending` (3 waiting or proposed at once across clinics),
  `too_many_requests` (10 requests in 24 hours), `already_requested_here` (one waiting, proposed or upcoming booking per clinic).
  Plus the HTTP rate limit (6 per minute).
* 404: unknown code or a clinic that is not taking patients (never says why). 409 without a reason: the case is not finished.

### `GET /visit/bookings`
```json
{"items": [{
  "id": "...", "clinic_label": "City Clinic", "clinic_phone": "+919800011122",
  "slot_start": "...", "slot_end": "...", "requested_start": "...",
  "status": "confirmed", "reply": "Come at 10:30", "expires_at": "...",
  "share_brief": true, "share_contact": false, "share_expires_at": "...", "share_active": true, "link_id": "...", "created_at": "...",
  "clinic_code": "CLINICA1", "clinic_address": "12 Example Road, Indore"}]}
```
`clinic_code` (migration 5) lets "change time" open the slot picker on the same clinic. `clinic_address` (from the clinic's own profile)
appears only when `status` is `confirmed` or `completed`; "Get directions" uses it. `clinic_phone` is the profile phone when set, else the
partner phone.
`clinic_phone` appears only when `status` is `confirmed` or `completed`. `reply` is the clinic's own words (at most 200 characters; the
clinic is warned not to type health details). `share_active` is false once the share was revoked, expired, or the booking ended without a
visit. Newest first, at most 100.

### `POST /visit/bookings/{id}/reschedule`  (204)  (migration 5)
Body `{"slot_start": "<instant>"}`. A one-step "change time" at the SAME clinic for a booking that is `requested` or `confirmed`. It is a new
request: the old time is released, the booking goes back to `requested` at the new time (so a confirmed visit is **not** kept while the
clinic has not answered), `answered_at` and the clinic's note are cleared, the answer time restarts, the brief share and its snapshot are
unchanged, and every clinic member gets a `rescheduled` notice. 404 when the booking is not this account's or not in that state; 409
`slot_unavailable` when the time is not free, is the same time, or the clinic stopped taking patients or blocked this account
(indistinguishable). Rate limit 20 per minute with cancel and respond.

### `POST /visit/bookings/{id}/cancel`  (204)
Waiting, proposed or confirmed, before the slot ends. Revokes the clinic's access to the brief, tells the clinic (`cancelled_by_patient`).
404 if not yours or not cancellable.

### `POST /visit/bookings/{id}/respond`  (204)
`{"accept": true}` confirms the proposed time (clinic gets `proposal_accepted`); `{"accept": false}` ends the booking as
`cancelled_by_patient` and revokes the share (clinic gets `proposal_declined`). 404 unless `status` is `proposed_other_time` and still
inside its time to answer.

## 5. Shared with doctors (patient)

Before Visit Flow v2 a case sent to a clinic was hidden from the patient and could not be revoked. Now:

### `GET /visit/shares`
```json
{"items": [{"link_id": "...", "clinic_label": "City Clinic", "booking_id": "...", "booking_status": "confirmed",
            "created_at": "...", "expires_at": "...", "revoked_at": "...", "active": true, "view_count": 2, "last_viewed_at": "..."}]}
```
Every case this account sent to a clinic (new bookings and the old "Send to clinic"), newest first. `view_count` and `last_viewed_at` say
whether and when a clinic member opened it. (The old per-case list `GET /cases/{case_id}/share-links` still shows only the patient's own no-account doctor links; clinic-bound links stay out of it.)

### `POST /visit/shares/{link_id}/revoke`  (200)
```json
{"revoked": true, "booking_cancelled": true, "booking_id": "..."}
```
The clinic loses access at once (its inbox open returns nothing). A waiting, proposed or upcoming confirmed booking that used the share is
**cancelled** (`booking_cancelled: true`; the clinic gets a `cancelled_by_patient` notice). A visit already marked completed or no_show is
left as it was. 404 if the link is not this account's or is already revoked. Cancelling, declining, expiry and a clinic's cancel also
revoke the share automatically.

## 6. Notices (in-app inbox)

The inbox is the **primary** notification path; push is an add-on. A notice has: `type`, short `title`, short `body` (English; localise
by `type` on the client; the body holds a clinic name and a time, **never a patient name or any health detail**), `deep_link`, `read`.

| Call | Notes |
| --- | --- |
| `GET /notices?audience=patient\|clinic&unread_only=false&limit=30&before=<instant>` | newest first, `limit` 1 to 100, page with `before` = the last item's `created_at`. Response `{"items": [...], "unread": n}` |
| `GET /notices/unread-count?audience=...` | `{"count": n}` for the badge |
| `POST /notices/read` body `{"ids": ["<uuid>", ...]}` (1 to 100) | `{"count": n}` marked |
| `POST /notices/read-all?audience=...` | `{"count": n}` marked |

`audience=patient` is the notices about your own bookings; `audience=clinic` is the clinic-side inbox (only for clinics you still belong
to). Omit it for both. Notices older than 90 days are removed.

Item:
```json
{"id": "...", "audience": "patient", "partner_id": "...", "type": "confirmed", "title": "Appointment confirmed",
 "body": "City Clinic confirmed your request for 01 Dec, 10:30.", "deep_link": "/appointments?booking=<id>", "created_at": "...", "read": false,
 "params": {"clinic": "City Clinic", "at": "2026-12-01T05:00:00+00:00"}}
```
`params` (migration 5) is what the app needs to write the notice in the person's language: the clinic's name and the booking's time as an
instant, stored with the notice when it is written (a database trigger fills it; never a patient name, never anything about health). The
app renders title and body from `type` and `params` in English, Hindi and Hinglish and shows the server's English `body` only as the
fallback (a notice written before migration 5 has no `params`; an unknown `type`).
`partner_id` is present on clinic notices. **Deep links** (paths in the web app): patient notices `/appointments?booking=<booking id>`;
clinic notices `/clinic?partner=<partner id>&request=<booking id>`. The frontend decides what those routes show.

### Notice types

| `type` | Goes to | Written when | In-app title | Push text (English; Hindi and Hinglish in `backend/app/push/service.py`) |
| --- | --- | --- | --- | --- |
| `new_request` | every clinic member | a patient requests a slot | New appointment request | You have a new appointment request. |
| `confirmed` | the patient | a member confirms | Appointment confirmed | Your appointment is confirmed. |
| `declined` | the patient | a member declines | Request declined | Your appointment request was declined. |
| `proposed_other_time` | the patient | a member proposes another slot | Another time suggested | The clinic suggested another time for you. |
| `proposal_accepted` | every clinic member | the patient accepts | Time accepted | The new time was accepted. |
| `proposal_declined` | every clinic member | the patient declines | Time declined | The new time was declined. |
| `cancelled_by_clinic` | the patient | a member cancels a confirmed booking | Appointment cancelled | Your appointment was cancelled by the clinic. |
| `cancelled_by_patient` | every clinic member | the patient cancels or revokes the share | Appointment cancelled | A booking was cancelled by the patient. |
| `expired` | the patient and every clinic member | the sweep expires an unanswered booking | Request expired | An appointment request expired without an answer. |
| `rescheduled` | every clinic member | the patient changes the time of a waiting or confirmed booking (migration 5) | Appointment time changed | A patient asked to change their appointment time. |
| `share_revoked` | (reserved, not written yet) | | | A patient stopped sharing their summary with you. |

Each push line is distinct, fixed words only (no name, no clinic, no date or time). The day-before reminder (`You have an appointment
tomorrow.`) is the existing reminder and is unchanged. Push data: `{"kind": "visit_notice", "type": "<type>", "target_kind": "booking|clinic_request", "target_id": "<uuid>"}`.
Hindi and Hinglish lines need a native-speaker read before launch.

### Push flags (existing infrastructure, all off by default)
`ADVISORAI_PUSH_ENABLED=true` and `ADVISORAI_FCM_SERVICE_ACCOUNT_JSON` switch push on; with push off notices still appear in the inbox.
Pushes are sent for notices younger than 15 minutes, once (`pushed_at`), after each action and by the sweep. Android push has never been
run on a device: do not rely on it.

## 7. Clinic: bookings

All below need membership (404 otherwise). Roles in section 8.

### `GET /clinic/{partner_id}/visit/bookings?status=&from=&to=&limit=200`
Waiting requests first (soonest slot first), then the rest by slot, newest first. `status` is one of the nine statuses; `from` / `to`
filter the slot time (ISO instants). `limit` 1 to 500.
```json
{"items": [{
  "id": "...", "status": "requested", "slot_start": "...", "slot_end": "...", "requested_start": "...", "is_new_patient": true,
  "reply": "...", "expires_at": "...", "answered_at": "...", "created_at": "...",
  "link_id": "<brief, only while valid>", "patient_name": "Asha K", "patient_age": 41, "patient_sex": "female", "booked_for": "self",
  "patient_contact": "+91 98000 11166", "consent_version": "vf2.1", "share_brief": true, "share_contact": true,
  "share_expires_at": "...", "patient_blocked": false}]}
```
The **patient-details block** (`patient_name`, `patient_age`, `patient_sex`, `booked_for`) is present while the booking is alive or done
and **absent after a decline, cancellation or expiry**. `patient_contact` is present only if the patient chose to share it and the
booking is `confirmed`, `completed` or `no_show`. `link_id` says a brief is available (present only while the share is valid: not revoked, not expired, patient said yes). Read it with
`GET /clinic/{pid}/visit/bookings/{id}/brief` (below), **not** by opening the legacy inbox link, which returns the whole case report.
The clinic never receives the patient's account identity.

### `GET /clinic/{partner_id}/visit/bookings/{booking_id}/brief[?open=true]`  (migration 5)
The brief the patient shared **for this booking, as it was when they asked** (the stored snapshot; the `DoctorBrief` shape of
`GET /cases/{id}/doctor-brief`: reason, medicines, conditions, allergies, allergies_none_known, results, done, pending, questions). Any
member of the clinic. 404 when you are not a member, the booking is not this clinic's, the patient did not share the brief, the share was
revoked or expired, the booking ended without a visit, or the request expired. `?open=true` counts one "opened" on the patient's Shared with
doctors screen (the request page sends it; the queue cards do not). The clinic dashboard uses only this route; nothing is derived in the browser.

### Clinic profile  (migration 5)
`GET /clinic/{pid}/visit/profile` (any member) returns `{"speciality"?, "address"?, "phone"?, "languages": [], "description"?}` (absent when
empty). `PUT /clinic/{pid}/visit/profile` (**owner only**, 204; 403 `owner_required` for a doctor or front-desk member, 404 for a stranger)
replaces the whole profile: speciality up to 80 characters, address 200, phone as elsewhere, up to 8 languages (30 each), description 300;
an absent field clears it; 422 `profile_invalid`. Free text the clinic types (the screen says not to put health details). Patients see the
speciality and address on `GET /partners/nearby` (`specialty` is overridden by the profile speciality when set; new `address`; both only
while the Visit Flow flag is on) and the address on a confirmed booking.

### Actions (all `204`; 404 when the booking is not in the right state, not the clinic's, or you are not a member)
| Call | Body | Effect |
| --- | --- | --- |
| `POST /clinic/{pid}/visit/bookings/{id}/confirm` | optional `{"note": "<=200 chars"}` | `requested` to `confirmed`; patient notice `confirmed`. Not possible after `expires_at` or once the slot has begun |
| `POST .../decline` | optional `{"note"}`; **no reason required** | `requested` to `declined`; share revoked; patient notice `declined` |
| `POST .../propose` | `{"slot_start": "<instant>", "note"?}` | `requested` to `proposed_other_time` at a free slot (409 `slot_unavailable` if the slot is not free, not on the grid, or the same time); patient notice `proposed_other_time` |
| `POST .../cancel` | optional `{"note"}` | `confirmed` to `cancelled_by_clinic`; share revoked; patient notice `cancelled_by_clinic` |
| `POST .../attendance` | `{"attendance": "came"\|"no_show"}` | once the slot has begun: `confirmed` to `completed` / `no_show` (also sets the old attendance mark) |
| `POST .../block` | `{"blocked": true\|false}` | stops (or re-allows) this booking's patient asking this clinic again; soft, audited, the patient only sees "not available". Owner or doctor |

`GET /clinic/{pid}/visit/blocks` (owner or doctor): `{"items": [{"id", "booking_id", "patient_name", "blocked_at"}]}`.

The notes are free text the clinic types; the backend never puts them in a notice or a log, but the screen should say "do not type health
details here".

## 8. Roles

| Action | owner | doctor | staff |
| --- | :-: | :-: | :-: |
| See the booking list, confirm, decline, propose, cancel a confirmed booking, mark attendance, see own slots | yes | yes | yes |
| Set slot length, capacity, horizon, notice, answer time, weekly windows | yes | yes | no (403 `role_required`) |
| Close / reopen a day | yes | yes | yes |
| Block / unblock a patient, list blocks | yes | yes | no (403) |
| Members, invites, roles | yes | no (403 `owner_required`) | no (403 `owner_required`) |

Members already in the database when this ships become **owners** (until now an administrator added them and they could do everything).
Members added through the old admin call `PUT /admin/partners/{id}/members` also become owners.

### Who am I: `GET /clinic-roles`
`{"roles": [{"partner_id": "...", "role": "owner"}]}`. (`GET /clinic/me` is unchanged so an older frontend keeps working.)

### Team (owner only)
* `GET /clinic/{pid}/members`: `{"members": [{"user_id", "email", "role", "is_me"}]}`
* `PUT /clinic/{pid}/members/{user_id}/role` body `{"role": "owner|doctor|staff"}` (204)
* `DELETE /clinic/{pid}/members/{user_id}` (204). The **last owner cannot be demoted or removed**: 409 `last_owner`.
* `POST /clinic/{pid}/invites` body `{"email": "...", "role": "owner|doctor|staff"}` (201 `{"id"}`). **Always pending**: the answer never says
  whether the email already has an account (no enumeration). **Nothing is emailed from the backend**: the owner tells the person
  (sending email is a founder-approved action). At most 25 members plus pending invites (409 `too_many_members`); an invite lasts 14 days.
* `GET /clinic/{pid}/invites`: `{"invites": [{"id", "email", "role", "created_at", "expires_at"}]}`; `DELETE /clinic/{pid}/invites/{id}` (204).

### Accepting an invite (the invited person)
* `GET /clinic-invites`: `{"invites": [{"id", "clinic_label", "role", "expires_at"}]}` matched on the sign-in email of the account.
* `POST /clinic-invites/{id}/respond` body `{"accept": true|false}` (204). 404 if the invite is not for this account, was used, or expired.
  Accepting makes the account a member with the invited role; the clinic then appears in `GET /clinic/me`.

## 9. Clinic: slots, hours, leave

Times of day are India time. A clinic with **no weekly windows has no bookable slots** (the old day-part requests are separate).

| Call | Notes |
| --- | --- |
| `GET /clinic/{pid}/visit/settings` | `{"slot_minutes": 15, "capacity": 1, "horizon_days": 14, "min_notice_minutes": 60, "expiry_hours": 24, "timezone": "Asia/Kolkata"}` (these are the defaults when nothing was set) |
| `PUT /clinic/{pid}/visit/settings` (204) | same body. `slot_minutes` one of 10, 15, 20, 30, 45, 60; `capacity` 1 to 20 bookings per slot; `horizon_days` 1 to 60; `min_notice_minutes` 0 to 10080; `expiry_hours` 1 to 168 (how long a request waits for an answer). Owner or doctor |
| `GET /clinic/{pid}/visit/availability` | `{"windows": [{"weekday": 0, "start": "10:00", "end": "13:00"}]}` (`weekday` 0 = Monday to 6 = Sunday; several windows per day allowed, e.g. a lunch break) |
| `PUT /clinic/{pid}/visit/availability` (204) | replaces the whole pattern, at most 28 windows, `HH:MM`, no overlap on a day (422 `availability_invalid`). `{"windows": []}` clears it. Owner or doctor |
| `GET /clinic/{pid}/visit/closures` | `{"days": ["2026-12-25"]}` closed days from today on |
| `PUT /clinic/{pid}/visit/closures/{YYYY-MM-DD}` body `{"closed": true}` | `{"affected_bookings": n}`: closing a day does **not** cancel bookings already on it (the clinic cancels or moves them); the count lets the screen warn. Any member |
| `GET /clinic/{pid}/visit/slots?days=14` | the clinic's own slots with `held` and `capacity`, to pick a time to propose: `{"slots": [{"start", "end", "held", "capacity"}]}` |

A change to slot length or windows does not move existing bookings (each keeps the start and end it was made with; capacity is counted by
overlap).

## 10. Owner (administrator) API

Administrators are the accounts in `ADVISORAI_ADMIN_USER_IDS`; anyone else gets 404 on every `/admin/...` route.

### New: `GET /admin/visit/booking-health?days=30`
`days` 1 to 365. Counts only (no patient, no name, nothing about health), new-style bookings created in the window, per clinic, busiest first:
```json
{"days": 30, "clinics": [{"partner_id": "...", "clinic_label": "City Clinic", "requests": 10, "answered_within_24h": 7, "unanswered": 2,
  "confirmed": 5, "declined": 1, "cancelled": 1, "expired": 2, "completed": 3, "no_show": 1}]}
```
`answered_within_24h`: the clinic confirmed, declined or proposed within 24 hours of the request. `unanswered`: no clinic answer at all
(still waiting or expired). `cancelled` = by patient or clinic. The other fields are the current status. These are counts of events, not
a quality score; do not turn them into an accuracy, savings or user claim.

### Existing admin calls (these existed only as API calls; documented here)
All `PUT`/`POST` bodies are strict JSON (unknown keys are a 422). All answer 404 for a non-administrator.

| Call | Body | Notes |
| --- | --- | --- |
| `POST /admin/partners` | `{"code": "CLINICA1", "label": "City Clinic", "kind": "clinic", "city"?, "lat"?, "lng"?, "specialty"?, "phone"?, "booking_url"?, "bonus_credits"?: 0-20 (default 1), "subscription_tier"?: "solo_doctor\|clinic\|hospital" (default solo_doctor), "trial_days"?: 0-365 (default 30)}` | Opens the partner on its **one** free trial. `kind`: hospital, clinic, lab, doctor. `code` 4 to 24 upper-case letters and digits (the code on its QR sign) |
| `GET /admin/partners` | | every partner with plan, redemptions, hidden, phone_verified, recent_reports (`featured` is still returned to the administrator, as a stored column that **nothing uses**) |
| `PUT /admin/partners/{id}/members` | `{"email": "doctor@example.com"}` | gives an **existing account** access to the clinic workspace; the person becomes an **owner**. 404 if no such account (the owner of a clinic invites staff with `POST /clinic/{pid}/invites` instead) |
| `PUT /admin/partners/{id}/subscription` | `{"subscription_tier": "clinic", "monthly_price_inr": 999, "subscription_status": "active\|cancelled"}` | flat monthly fee, never per patient. `"trial"` is refused (the trial can only be used once). The price here is whatever the founder sets: this document states no price |
| `PUT /admin/partners/{id}/active` | `{"active": true}` | switch a clinic on or off |
| `PUT /admin/partners/{id}/limits` | `{"max_redemptions"?: n, "expires_at"?: "2027-03-31T00:00:00Z"}` | full replacement: an omitted field clears that limit |
| `PUT /admin/partners/{id}/phone-verified` | `{"verified": true}` | a clinic with a phone is listed "near you" only after an administrator confirmed the number answers |
| `PUT /admin/partners/{id}/location` | `{"lat": 22.72, "lng": 75.86}` | no location, not shown "near you" |
| `DELETE /admin/partners/{id}/reports` | (none) | clears patient reports and shows the clinic "near you" again |
| `GET /admin/applications` and `POST /admin/applications/{id}/decision` | `{"approve": true, "code"?, "lat"?, "lng"?, "phone_verified"?}` | approve (opens the one trial, makes the applicant an **owner**) or reject |

(See `backend/app/api/partners.py` and `backend/app/schemas/partners.py` for the exact models; the OpenAPI document at `/openapi.json`
lists every operation id.) The booking-health route above is the only new administrator route.

### Near-you ordering (visit-flow change 12)
`GET /partners/nearby` is ordered by **distance only** and **no longer returns `featured`** to patients. The `partners.featured` column
stays in the database, unused. A hospital-tier plan buys no ranking.

**Deploy coupling (not behind the flag):** this change takes effect as soon as the new backend runs. The current frontend's wire schema
(`frontend/src/lib/api/http/partners.ts`, `frontend/src/domain/partners.ts`) still requires `featured: z.boolean()` and `nearby-care.tsx`
shows a "Featured" badge, so **Nearby would fail to parse until the frontend drops `featured`**. Merge the patient-flow branch (which
removes the badge and the field) no later than this one. The `/admin/partners` response still carries `featured` for administrators.

## 11. Error reasons (`error.details.reason`)

| HTTP | `error.code` | `details.reason` | When |
| --- | --- | --- | --- |
| 404 | `NOT_FOUND` | (none) | flag off; not a member; unknown clinic or booking; not in the right state; not your share or invite |
| 403 | `FORBIDDEN` | `role_required` / `owner_required` | a member whose role may not do this |
| 409 | `CONFLICT` | `slot_unavailable` | the slot is full, off the grid, closed, past, or the clinic blocked you |
| 409 | `CONFLICT` | `too_many_pending` | 3 requests already waiting |
| 409 | `CONFLICT` | `too_many_requests` | 10 requests in 24 hours |
| 409 | `CONFLICT` | `already_requested_here` | already a waiting, proposed or upcoming booking at this clinic |
| 409 | `CONFLICT` | `last_owner` | would leave the clinic without an owner |
| 409 | `CONFLICT` | `too_many_members` | 25 members and pending invites |
| 409 | `SHARE_LINK_NOT_READY` | (none) | the case chosen to share is not finished |
| 422 | `VALIDATION_ERROR` | `consent_required`, `consent_version_outdated` (+`current`), `details_invalid`, `share_invalid`, `action_invalid`, `attendance_invalid`, `booking_settings_invalid`, `availability_invalid`, `invite_invalid` | input the database refused or the model rejected |
| 429 | | | rate limit (booking 6/min, slots 30/min, clinic actions 60/min, patient cancel/respond/revoke 20/min, invites 10/min) |

## 12. Expiry

A sweep (`ADVISORAI_VISIT_SWEEP_INTERVAL_SECONDS`, default 300, runs only when the flag is on) expires every `requested` or
`proposed_other_time` booking whose `expires_at` has passed or whose slot has begun. `expires_at` = the earlier of (created or proposed
time + the clinic's `expiry_hours`, default 24) and the slot start. For each: status `expired`, share revoked, one notice to the patient
and one to every clinic member, one audit row, in one transaction. Rows another pass holds are skipped, so two backend instances cannot
expire one booking twice. Daily housekeeping removes notices older than 90 days and patient details of bookings that never became a visit
(7 days after they ended). Details of finished visits are kept unless `ADVISORAI_VISIT_DETAILS_RETENTION_DAYS` is above 0 (**a retention
decision for counsel**, default 0 = keep).

## 13. Data and audit

* `appointment_requests` (existing table, extended): slot start/end, expiry, answer time, consent record (`consent_version`,
  `share_brief`, `share_contact`, `share_expires_at`). `appointment_patient_details` (new): name, age, sex, booked_for, contact, one row per
  request, `on delete cascade` (deleted with the request, and with the account).
* `notices` (new inbox), `partner_invites`, `clinic_availability`, `clinic_booking_settings`, `clinic_closures`, `clinic_patient_blocks`,
  `visit_audit` (append-only; ids, an action word and a short code only: booking requested/confirmed/declined/proposed/cancelled/expired,
  attendance, share revoked, patient blocked or unblocked, settings or availability set, member invited/role set/removed). No health
  details, names, notes or free text. Every new table has row level security enabled **and forced** and no direct client grants.
* The backend logs only error types in the sweep and push paths, never a request body, name, note or contact.

## 14. Migrations (files only; none applied anywhere)

| File | Adds | Rollback | Database test |
| --- | --- | --- | --- |
| `20261127000001_visit_roles_notices.sql` | `partner_members.role`, invites, member management, `notices` and its functions, `visit_audit` | `supabase/rollback/20261127000001_visit_roles_notices.down.sql` | `supabase/tests/database/37_visit_roles_notices.test.sql` |
| `20261127000002_visit_slots.sql` | availability, settings, closures, slot generation, booking columns, patient-details table | `...000002_visit_slots.down.sql` (deletes new-style bookings) | `38_visit_slots_bookings.test.sql` (with 3) |
| `20261127000003_visit_bookings.sql` | request, confirm/decline/propose/cancel/attendance, patient cancel/respond, lists, shares list/revoke, blocks, expiry sweep, retention purge, booking health; the old `appointment_cancel` and `clinic_appointment_decide` also handle new-style rows | `...000003_visit_bookings.down.sql` (restores the old function bodies) | `38_visit_slots_bookings.test.sql` |
| `20261127000004_nearby_distance_only.sql` | `partners_nearby` orders by distance only, returns `featured = false` | `...000004_nearby_distance_only.down.sql` | `39_nearby_distance_only.test.sql` |
| `20261127000005_visit_gaps.sql` | brief snapshots, clinic profile, notice `params` and the `rescheduled` type, reschedule, address and clinic code on the patient list | `...000005_visit_gaps.down.sql` (deletes snapshots, profiles and `rescheduled` notices) | `40_visit_gaps.test.sql` |

Apply in order (five files); roll back in reverse. They are additive: an older backend keeps working after they are applied (`clinic_my()` was left as
it was; the old functions keep their signatures). Deploying the new backend **before** the migrations is safe because the flag is off
(every new route is 404 and the sweep does not run). The founder applies migrations (red). New SQL functions are `SECURITY DEFINER` with
`search_path` pinned; client functions are granted to `authenticated`, system functions (`visit_expire_sweep`, `visit_details_purge`,
`notices_push_pending`, `notices_mark_pushed`, `notices_purge`, `admin_booking_health`) to `app_system` only (new system operation
`visit.flow`).

### How it was checked
The five migrations, the four database tests (37 to 40) and the existing clinic tests 33 to 35 were run on a **throwaway local PostgreSQL 16
cluster** (never a live database); the rollbacks were run in reverse and the migrations re-applied cleanly. The pgvector extension was not
installed there, so the two reference-evidence migrations were skipped. A 30-connection race on one slot (capacity 2) booked exactly 2
(`supabase/tests/concurrency/`). pgTAP itself was not installed, so the new tests are plain `do $$ ... assert` blocks like tests 33 and 34.

## 15. Flags and settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `ADVISORAI_VISIT_FLOW_ENABLED` | `false` | all new routes (404 while off) and the sweep |
| `ADVISORAI_VISIT_SWEEP_INTERVAL_SECONDS` | `300` | sweep period (30 to 3600) |
| `ADVISORAI_VISIT_DETAILS_RETENTION_DAYS` | `0` | remove details of finished visits after this many days; 0 keeps them |
| `ADVISORAI_PUSH_ENABLED`, `ADVISORAI_FCM_SERVICE_ACCOUNT_JSON` | off | existing; push of waiting notices |
| `ADVISORAI_ADMIN_USER_IDS` | empty | who the administrators are |

Server constants: consent version `vf2.1` (`backend/app/schemas/visit.py`), 3 waiting per patient, 10 requests per 24 hours, one waiting or
upcoming booking per patient per clinic, 25 members plus pending invites per clinic, shares 1 to 60 days (database limit 60), invites 14 days.

## 16. Not in this backend (frontend and later)

Slot picker, consent v2 screen and wording, waiting state, inbox and bell, "shared with doctors" screen, clinic approvals queue and day view,
staff and invite screens, deep-link handling in the Android shell, the Hindi review of push and notice text. No WhatsApp, no payment, no
email sending. Reminders beyond the existing day-before push (SMS design, cost budget) are in `company/engineering/reminder-channel.md`.
