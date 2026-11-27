# Visit Flow: real-phone test script

Who runs it: the founder or a tester the founder names, on a real Android phone (and, for the clinic part, a second phone or a laptop browser). Synthetic data only: use made-up names ("Asha Test"), no real record, no real clinic. Nothing here needs money, WhatsApp or a real doctor.

Status: written 2026-11-27 with the gaps branch `claude/visit-flow-gaps`. The automated tests (`frontend/src/__tests__/visit/flow-end-to-end.test.tsx`, `backend/tests/unit/test_visit_flow_e2e.py`) cover the logic and the tap counts in code. **They are not a phone.** This script is what proves the feel on a real device. Android push has never been run on a device: part D is the first time.

## Before you start (setup)

1. A throw-away test stack, never the live one: backend with `ADVISORAI_VISIT_FLOW_ENABLED=true` and `ADVISORAI_DOCTOR_BRIEF_ENABLED=true`, a test database with migrations `20261127000001` to `20261127000005` applied (see `visit-flow-final.md`, "Migration apply order"), and an app build made with `NEXT_PUBLIC_VISIT_FLOW_ENABLED=1`.
2. Accounts: one **patient** account (finish one case so a result screen exists), one **clinic owner** account added to a test clinic (`PUT /admin/partners/{id}/members`). The clinic needs: a location near the tester, "phone verified" set by an administrator, weekly opening times (Settings, Availability: use a preset), slot length 15 or 30 minutes, and a profile with a speciality and a made-up address (Settings, Clinic profile).
3. Phone 1 = patient. Phone 2 or laptop = clinic. Language set to English first, then repeat the marked steps in Hindi.
4. Turn on push for both accounts only in part D. Parts A to C must work with push off (the inbox is the sure path).
5. Have a stopwatch or a screen recording (synthetic data only) for the tap and time notes.

## What to record (for every part)

For each step write: pass or fail, anything that confused you, the words you read aloud, and for tap counts the number of taps you made. At the top of the sheet: phone model, Android version, app build or date, browser for the clinic, network (Wi-Fi or mobile), language, who ran it, date. Take a screenshot of any failure (synthetic data only). Do not record any real person.

## A. Patient: ask for a time (target: at most 4 taps from the result screen)

| # | Do | Expect | Record |
| --- | --- | --- | --- |
| A1 | Open a finished result. Look for the one Book button. | One clear button to book another doctor. No WhatsApp button, no payment, no price, no "Featured". Rest of the page is short. | taps so far = 0; button text |
| A2 | Tap **Book**. | A doctor list, nearest first: name, speciality, city, distance, next free time, and the clinic address if the clinic filled it in. No ratings, no ads. A lab is not listed. | tap 1; time the list took; is the address shown |
| A3 | If asked for location, allow it (or choose a city chip). | No typing needed. The list appears. | extra taps for location |
| A4 | Tap the first doctor. | The time screen: days and clock times in India time, the next free time already chosen. | tap 2 |
| A5 | Read the consent card. Open "See what the doctor will see". | Plain words: who the visit is for, what is always sent (name, age, sex), the one-page summary tick, how many days, "you can stop any time", "Rohini AI is not a doctor". The preview shows facts from your records, no possible condition, no source link. | does the preview match your case; anything you did not understand |
| A6 | Tick **I agree**. Tap **Send request**. | "Request sent", then a waiting card with the answer-by time and what happens next. | taps 3 and 4. **Total must be 4 or fewer.** Write the total. |
| A7 | Repeat A2 to A6 in **Hindi**. | Every word is Hindi (or Hinglish if chosen), no English leftovers except names. | list every English leftover |

Fail if: more than 4 taps, any payment, price, WhatsApp, source link or diagnosis wording, a layout that needs sideways scrolling at 360 px width, a tap target you cannot hit with a thumb.

## B. Clinic: see the request and answer it (target: at most 2 taps from a notification)

| # | Do | Expect | Record |
| --- | --- | --- | --- |
| B1 | On the clinic device open the clinic page. | The home shows "1 request waiting": first name, age, sex, the time asked, answer-by time, up to 3 lines of the brief. | how long until it appeared after A6 (without refreshing, up to about a minute) |
| B2 | Tap the request card. | The request page: details as shared, the one-page brief, link to the full report is NOT needed. The brief is **exactly what the patient previewed in A5** (same reason, same medicines). | compare line by line with A5 |
| B3 | Tap **Approve**. | A short "done" message. The request leaves the queue. | tap count: from the notice or card to Approve. **At most 2 from a notification (notice tap + Approve), 1 from the home card.** |
| B4 | On the patient phone open the bell. | A notice "Appointment confirmed" with the clinic name and time, in the chosen language (Hindi shows a Hindi sentence, not English). | time from B3 to the bell count; language check |
| B5 | Tap the notice, then **Add to calendar**. | The booking shows Confirmed, the clinic **address** and phone. The calendar app opens a one-event file with the right time and place. | did the calendar app open; time and place correct |
| B6 | Tap **Get directions**. | The maps app opens on the clinic address (not only the clinic name). | right place |

## C. Change time, decline, cancel, stop sharing

| # | Do | Expect | Record |
| --- | --- | --- | --- |
| C1 | On the confirmed booking tap **Change time**. | The slot picker opens for the SAME clinic (no doctor list), the next free time chosen, a line saying the clinic will confirm again. | taps: Change time + "Ask for this time" should be 2 |
| C2 | Tap **Ask for this time**. | "New time requested". The booking is waiting again. The clinic gets a notice "Appointment time changed" and the request in its queue; the brief is still there. | clinic side result |
| C3 | Clinic: tap **Suggest another time**, pick one, send. Patient: Accept. | Patient sees the clinic's other time, accepts in one tap, booking confirmed at the new time. | taps |
| C4 | Make a second request (another test patient or after cancel). Clinic: **Decline**. | Patient sees a friendly line and "Choose another doctor". Clinic can no longer open the brief (page says access ended). | brief gone on clinic side |
| C5 | Patient: Settings, **Shared with doctors**, **Stop sharing**. | Confirm step, then the waiting or confirmed booking at that clinic is cancelled, the clinic is told, the brief is gone for the clinic. | does the clinic page update |
| C6 | Leave a request unanswered past its answer-by time (or shorten the clinic's answer time to 1 hour for the test). | Patient sees "No answer in time"; clinic sees it expired. | time it took |

## D. Push tap (Android only; first ever device run)

Needs Firebase on the test build and `ADVISORAI_PUSH_ENABLED=true` with a test FCM service account. If push is not set up, record "not run" and stop.

| # | Do | Expect | Record |
| --- | --- | --- | --- |
| D1 | Patient phone: turn notifications on (Settings). Allow the Android prompt. Put the app in the background, then lock the phone. | A device token is registered (the settings line says on). | prompt shown; any error text |
| D2 | Clinic: Approve a waiting request. | Within a minute the patient phone shows a notification: "Your appointment is confirmed." No name, no clinic, no time in the text. | time to arrive; the exact text; lock-screen shows no detail |
| D3 | Tap the notification (app in background). | The app opens on **My bookings** with that booking highlighted. | opens on the right booking: yes or no |
| D4 | Close the app completely, trigger another notice, tap it. | The app starts and then opens the booking (it may take a few seconds). | cold start works: yes or no; seconds |
| D5 | Clinic phone: make a new request arrive; tap the clinic's "new appointment request" notification. | The clinic page opens on that request (Approve is one tap away). If the account belongs to two clinics and the request is in the second, it may open the wrong one: write down what you see. | right request; two-clinic behaviour |
| D6 | Sign out, trigger a notice, tap it. | Nothing opens until you sign in; no health detail is visible on the lock screen. | |

Known to verify on the device: the shell code that reads the tap (`MainActivity.deliverPushOpen`) was written but could not be compiled or run in the build session. If D3 to D5 fail, record whether Firebase delivered the extras (`kind`, `target_kind`, `target_id`).

## E. Quick accessibility and layout pass (about 10 minutes)

* Font size set to the largest: no cut-off words, buttons still readable.
* TalkBack on: the chips, ticks, bell and Approve button have sensible names.
* 360 px wide screen and a small phone: nothing scrolls sideways.
* Airplane mode mid-flow: a plain error, nothing half-sent, retry works.
* Rotate the phone on the consent card: the ticks keep their state.

## Pass rule

Parts A and B pass only if the tap counts are met on the real phone (patient 4 or fewer, doctor 2 or fewer from a notification) and the brief the clinic reads is the one the patient previewed. Any appearance of a payment, WhatsApp, a source link or a diagnosis is an automatic fail. Part D can fail without blocking A to C (the inbox is the primary path); record it as a launch-readiness item.

Hand the filled sheet to the CEO bot. Do not send it outside the company.
