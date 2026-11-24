# Clinic pilot checklist (first visit or call; founder only)

Use with `docs/launch/clinic-onboarding.md`. Nothing is listed until every "Check" is ticked. Synthetic-data-only mode: no real patient data in the trial.

## Before you go
- [ ] Take the clinic's number from its own listing or Google Maps (tracker phones are "not verified"). Business number only.
- [ ] Look up the doctor on the MP Medical Council register and the NMC Indian Medical Register. Note registration number, name match, status.
- [ ] Re-check the tracker row (area, clinic name); listings may be out of date.

## Ask
1. Who is the right person to speak to (doctor, receptionist, manager)? Is it a solo practice, or part of a hospital or group that must consent?
2. Who would open the daily schedule each day (doctor, receptionist), and on what device?
3. How do appointments get booked today (phone, walk-in, WhatsApp, book, Practo)? How many days a week and which parts of the day are open? (Do not ask for patient names.)
4. What do they do about missed visits now?
5. Are they happy to try a free 30-day trial, and understand what happens after it (no charge without their agreement; no per-patient fees, commissions or referral payments)?

## Check and record
- [ ] Registration number confirmed on MP Medical Council / NMC (write the number and date checked).
- [ ] Phone confirmed: you called and a person at the clinic answered (the Owner console tick "I called this number and a person answered").
- [ ] **Consent to listing**: the clinic agrees, in writing (message or signed note), to be listed by name, address and business phone only. No doctor photos or endorsement quotes without separate written consent.
- [ ] Location: pin the clinic on the map (Google Maps coordinates).
- [ ] Name of the clinic member who will log in; their business email.

## How reminders will be sent without health details
- Reminders are in-app notices and phone notices that say only "You have an appointment tomorrow". No patient name, no diagnosis, no medicines, no visit reason, no lab values. (As built: see section 5 of `docs/launch/clinic-onboarding.md`.)
- Confirm with the clinic: they will not type health details into the trial; names and visit notes stay inside the app's clinic screens, not in notices.
- Explain what the tool is not: not a doctor, no diagnosis, no treatment advice, no accuracy claims. The doctor stays the decision maker.
- Reminder timing is the evening before (17:00 to 20:00 India time); clinics can ask for reminders to be switched off.

## Do not
- Promise outcomes (fewer no-shows, revenue, accuracy), ABDM, or doctor endorsements.
- Collect or photograph patient data, or take a personal mobile number.
- Sign, pay or agree anything without your own decision; log decisions in `company/decision-log.md`.

## After
- [ ] Update `company/clinic-tracker.md` status and what was verified (phone, registration, consent, date).
- [ ] Notes of the visit go in the tracker, with no patient information.
