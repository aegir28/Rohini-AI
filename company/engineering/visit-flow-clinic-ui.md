# Visit Flow v2: the clinic dashboard (frontend)

Branch `claude/visit-flow-clinic-ui` (from `claude/visit-flow-integration`). Not merged, not deployed. Synthetic data only. Backend contract: `company/engineering/visit-flow-api.md`.

## Flag
`NEXT_PUBLIC_VISIT_FLOW_ENABLED=1` turns it on (the same single flag as the patient screens) (default off; added to the allowed-variable list in `auth-hygiene.test.ts`). Off: `/clinic` shows today's workspace unchanged and the owner console shows nothing new. On: the API routes answer 404 until the server flag `ADVISORAI_VISIT_FLOW_ENABLED` and the migrations are on, so switch both together. Entry: `ClinicWorkspace` in `components/clinic/clinic-workspace.tsx` (old body renamed `LegacyClinicWorkspace`).

## Files
* New: `domain/visit-clinic.ts`, `lib/api/visit-clinic.ts` (HTTP client, mutation invalidation, mock/http switch), `lib/api/visit-clinic-wire.ts` (strict zod decoders, brief builder), `mocks/visit-clinic-mock.ts`, `lib/visit-clinic/{logic,flag}.ts`, `features/visit-clinic/hooks.ts`, `i18n/visit-clinic-text.ts` (en, hi, hinglish), `components/clinic-v2/*`, `components/admin/booking-health.tsx`, tests in `__tests__/visit-clinic/`.
* Edited (small): `clinic-workspace.tsx`, `admin/partners-console.tsx`, `auth-hygiene.test.ts`. Not touched: patient files, `components/visit/`, request-appointment, my-appointments, nearby, header bell.

## Screens
Tabs: Today, Calendar, Patients, Notices (unread badge), Settings (owner and doctor only; front desk does not get it).
1. Today: "N requests waiting" queue first; card = first name, age, sex (only what was shared), requested slot, answer-by time, up to 3 brief lines, Approve / Suggest another time / Decline. Tap the card for the request page (details, one-page brief, optional note, same actions, link to full report, block patient for owner/doctor). Then today's confirmed in time order with Came / Did not come (enabled once the slot begins, as the server requires), a 7-day strip, and this month's counts. Nudge when a waiting request has used half the promised answer time (the server expires at the full time, so "longer than" is never visible; documented choice).
2. Calendar: one day, bookings, slot occupancy (held of capacity), cancel with a warning that the patient is told, close/reopen a day with the count of bookings left on it.
3. Availability: presets, weekly windows, slot length, capacity, answer time, horizon, least notice, closed days, live 7-day slot preview (same grid rule as the server), overlap/order checks before save.
4. Patients: grouped by shared name and sex (two people with the same name can merge; the screen says so), last visit, status, search, request history. A share that was ticked but has no link reads "Access withdrawn".
5. Team (owner): members, role change, remove (second tap), invites, copy-the-instructions helper (no email is sent), last-owner and 25-member errors explained.
6. Profile: name and code from registration; speciality, address, phone, languages, description stored on the server (owners edit, other members read; `claude/visit-flow-gaps`), with the patient-facing preview.
7. Notices: unread count, mark all read, refresh on focus and every 60 s (hook `useLiveQuery`), localised titles by type, deep link `/clinic?partner=..&request=..` opens the request page (also `&tab=notices`). Phone-notification status: asked once, "OFF" shown clearly, "not available" shown plainly; the page never depends on push.
8. Insights: requests, answered within the promised time, not answered, cancelled, did not come, this month, counts only.
9. Owner: booking-health panel (counts and answer rate, server order, no score) and, per clinic, Add owner (member add) and Set plan. Phone verified and Location buttons already existed in the console and are kept. Billing card moved under Settings (owner).

## Tap counts (from code and tests)
* Home: Approve = 1 tap; Decline = 1; Came / Did not come = 1; Suggest = 3 (open, pick, send).
* Notice to Approve: push notice opens the request page, then Approve = 2 taps including the notification tap. In-app inbox: notice row, Approve = 2 taps (test counts clicks). From home: 1.

## Gaps and risks
* **Closed on `claude/visit-flow-gaps`:** the profile is stored on the server (`GET/PUT /clinic/{id}/visit/profile`, migration 5) and patients see the speciality and address; the brief is the server's stored snapshot (`GET /clinic/{id}/visit/bookings/{id}/brief`), the browser-side `briefFromCaseReport` is removed, the request page has no link to the full report, and notices render from type and params in Hindi. The Android shell now handles the tap (needs a device test).
* Push never run on a device. The inbox is the sure path.
* Hindi and Hinglish text needs a native-speaker read. 44 px targets and the 360 px layout are checked by class names in tests, not on a device or in a browser; a real-phone pass is still needed.
* Patient grouping by name is a heuristic (the clinic never gets account identity).
* Suggest-another-time uses the clinic's own slot list (14 days).
* Insights depend on the 500 most recent bookings returned by the list call.
* Brief for each queue card is fetched separately (N calls); fine for small queues.

## Checked
tsc, eslint, full vitest under Node 22 (133 files, 1305 tests), `scripts/repo_guards.py`. Not run: `next build`, a real browser, a device.
