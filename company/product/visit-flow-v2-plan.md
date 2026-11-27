# Visit Flow v2: build plan (CTO/CEO, 2026-11-27)

Inputs: `research-booking-and-dashboards.md` (search summaries only, no measured competitor tap counts), `booking-gap-audit.md` (what the app does today).

## Today vs target
| | Today | Target |
| --- | --- | --- |
| Patient: result to request sent | 7 taps (8 first time), 3 screens, booking entry only on the chat-thread result | 3 to 4 taps from the result screen, one "Book another doctor" button on every result screen |
| Doctor: notice to Confirm | 3 taps (notice only opens the app, then scroll, then Confirm) | 2 taps (notice opens the request with the brief; Approve) |
| Timings | Morning / Afternoon / Evening, exact time typed in a note | Real clock slots the patient ticks |
| What the doctor gets | the full dashboard report, no patient details, one checkbox covers all | a one-page brief + a patient-details block the patient ticks; separate consents; revocable |
| Notifications | Android-only push, never run on a device, no inbox | in-app inbox + deep links (primary), push as an add-on; distinct Confirmed/Declined text; cancels and expiries notified |
| Clinic side | billing, Today, request list, hours, stats | day-centred dashboard: approvals queue first, day view, patient list and history, roles/invite doctor, profile |
| Rules conflicts | paid "Featured" ranking in Nearby; WhatsApp share button | removed |

## Design rules (founder + counsel)
Request-and-approve with a visible "pending" state; no payment; no commission or per-booking fee; no paid ranking; no WhatsApp; doctor decides; short screens; consent in the last step (what is sent, to whom, why, how long, stop any time); no AI diagnosis or "possible conditions" in the doctor brief; Hindi and English.

## Phases (all on branches, flags off, migrations as files only)
1. **Phase 1 (now, parallel):**
   * Backend (`claude/visit-flow-backend`): clock slots, atomic booking, status machine (requested, confirmed, declined, proposed another time, cancelled, expired), notices table (in-app inbox), push text per event, clinic cancel/propose, expiry with notices, patient revoke of clinic shares, roles and invite, owner booking-health view, abuse limits.
   * Patient and brief (`claude/visit-flow-patient`): one result screen (summary + top questions + one Book button), remove WhatsApp and paid-ranking UI, doctor brief builder and a "this is what the doctor will see" preview.
2. **Phase 2:** patient booking UI on the new API (slot picker, consent v2, waiting state, inbox, "shared with doctors" screen); clinic dashboard UI (approvals queue, day view, patients, staff, profile).
3. **Phase 3:** QA audit of the whole flow, Hindi review, real-phone test, then merge.

## Not changing the launch facts
The three trust gates, lawyer review and clinician review still apply. This work makes the product ready for launch; it does not close them. Android push has never been compiled or run on a device, so the in-app inbox is the primary notification path.
