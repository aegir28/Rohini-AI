# Visit Flow v2: patient booking UI (branch `claude/visit-flow-patient-ui`)

Status: built on top of `claude/visit-flow-integration`. Not merged, not deployed, no migration, no live database, synthetic data only. Contract: `visit-flow-api.md`. Plan: `company/product/visit-flow-v2-plan.md`.

## Flag
`NEXT_PUBLIC_VISIT_FLOW_ENABLED` (`true` or `1`, default OFF; `frontend/src/lib/visit-flow.ts`). Switch on together with the server's `ADVISORAI_VISIT_FLOW_ENABLED` (the new routes are 404 while it is off). Off: `bookDoctorHref` still opens `/nearby/`, `/appointments` shows the old list, no bell, no Settings row, `/book`, `/notices`, `/profile/shares` redirect to Home. Public variable list in `auth-hygiene.test.ts` updated.

## Screens
| Screen | Where | Notes |
| --- | --- | --- |
| Book button | `book-doctor-button.tsx` | the ONE `bookDoctorHref`: flag on goes to `/book/?case=&run=` |
| Doctor choice | `/book`, `components/visit/book-flow.tsx` | up to 5 nearest bookable clinics (distance only; no Featured, ratings; labs left out), name, speciality, city, km, next free time. Location: a saved city, or location already allowed (no prompt), else a card with "Use my location" and 12 city chips (no typing) |
| Time | same page, step 2 | day chips, clock chips (India time), next free slot preselected |
| Consent v2 | `consent-card.tsx`, above Send | Booking for (me / family with age; child line), what is always sent (name, age, sex), brief tick + "See what the doctor will see" (`doctor-brief-preview.tsx`, `GET /cases/{id}/doctor-brief`), days 7/14/30(default)/60, stop-any-time line, one explicit agree tick. No payment, no extra fields |
| Sent | step 3 | "Request sent", then the waiting card (answer-by time, what happens next, cancel with confirm) |
| Bookings | `/appointments` (flag on) | waiting, proposed (accept / decline), confirmed (Add to calendar .ics made in the browser, Get directions, call, change time, cancel), declined / expired / cancelled with "Choose another doctor". Refresh on focus and every 60 s |
| Notices | bell in header, `/notices` | unread count, tap opens the booking and marks read, mark all read; refresh on focus and every 60 s; no push needed. Deep links are only opened if they are `/appointments[?booking=id]` |
| Shared with doctors | Settings row, `/profile/shares` | clinic, what, until, times opened, Stop sharing with confirm (revoke) |

New files: `lib/api/visit-patient.ts` (+ `http/visit-patient.ts` decoders), `domain/visit-patient.ts`, `mocks/visit-patient-mock.ts`, `i18n/visit-patient-text.ts`, `features/visit/*`, `components/visit/*`. Shared files touched: `book-doctor-button.tsx`, `app-shell.tsx` (bell), `profile/page.tsx` (one row), `appointments/page.tsx`, `doctor-brief-preview.tsx` (optional `required` props), `http/partners.ts` (`featured` now optional, the deploy-coupling fix).

## Tap counts (from code and the test, not a phone)
Result screen to "Request sent", returning user (city saved or location already allowed), a free slot preselected:
1. Book another doctor, 2. pick the nearest doctor, 3. tick agree, 4. Send request = **4 taps**. Asserted at most 4 in `__tests__/visit/book-flow.test.tsx`.
First time with no saved place: +1 ("Use my location", plus the phone's own permission prompt) or +1 (a city chip). Changing the time or day: +1 each. Unticking the brief: +1.

## Tests
`src/__tests__/visit/`: `book-flow` (tap count, order, consent, child, brief, errors), `bookings-notices-shares` (each state, .ics, 60 s and focus refresh, inbox, revoke), `visit-api-and-text` (routes, strict decode, absent-never-null, wire parity with `backend/app/schemas/visit.py` and the API-surface snapshot, Hindi/Hinglish catalogue, placeholder parity, banned words), `flag-and-access` (flag off, 44 px chips, labels). Full run under Node 22: tsc clean, eslint clean, vitest all pass, repo_guards ok, `next build` (app target, flag on) ok.

## Test on a phone (360 px, Hindi and English)
Result screen Book button; first-run location allow and deny; city chips; doctor list order; day and time chips; tick agree and Send; Request sent and waiting card; cancel; clinic confirm then Add to calendar (file opens in the calendar app) and Get directions; clinic proposes then accept and decline; decline and expiry states; bell count updates within 60 s and on returning to the app; notice opens the booking; Settings, Shared with doctors, Stop sharing; TalkBack names on chips, ticks and bell; booking for a child.

## Gaps and questions
* **Closed on `claude/visit-flow-gaps`:** the confirmed card shows the clinic's address and Directions and the calendar file use it (clinic profile, migration 5); "Change time" is one step at the same clinic (`/book?reschedule=<id>`, `POST /visit/bookings/{id}/reschedule`; the booking carries `clinic_code`); notice title and body render in Hindi from type and params; a tapped push opens the booking (Android shell, needs a device test).
* Name, age and sex cannot be withheld (the API requires them): shown as locked ticks "needed to book". Phone tick is built but hidden because the account has no phone and no field may be added.
* Brief tick is preselected ON when a case is attached (the agree tick is not). For counsel.
* "Shared with doctors" lists only brief shares (a booking without the brief makes no link).
* Area typing is not possible; 12 city chips only. Up to 8 slot calls per list load against a 30 per minute limit.
* The bell polls every 60 s on every patient screen (extra requests; consider cost).
* Push never run on a device; the inbox is the sure path.
* Consent wording (`consent.*`, version vf2.1) is a draft for counsel; Hindi and Hinglish need a native read. Not run on a real device.
