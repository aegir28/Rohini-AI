# What Practo and Doctronic teach Rohini AI

Written from public sources only (press, funding coverage, store listings). The companies' own pages could not be read
from the build sandbox, so every number below is a **company claim or press report**, not something we verified. Nothing
here is from their code or backend, which is not public.

## What they did

### Practo (India, founded 2008)
- **Free for patients first, paid for the professionals who depend on it.** Started as a doctor listing and discovery site,
  then sold doctors software: *Practo Ray* (clinic management, launched 2009; over 10,000 doctors by 2014, per its own
  history). Subscription revenue did not depend on how many bookings happened. An older price point reported: ₹999 and
  ₹1,999 per month.
- **Three products, one account base:** the patient app, *Practo Pro* (the doctor's app, which also handles profile, Ray,
  consult and ads support in one place), and *Ray* (the clinic's software). Each side sees only what its job needs.
- **The daily-use hook for a clinic is the schedule and the reminders.** Ray books and reschedules appointments and sends SMS
  and email confirmations and reminders. A clinic testimonial on Practo's own page claims reminders cut no-shows by over
  70% (a vendor claim).
- **Money layers added later:** commission on paid consultations (reported 15 to 25%, from a vendor blog, unverified),
  sponsored listings, consumer plans, pharmacy margin, diagnostics, insurance. These add scale and add regulatory risk.
- Reported first full year of operating profit in FY25: about ₹15 crore on ₹234 crore revenue (secondary sources). Seventeen
  years from founding to profit.

### Doctronic (US, founded 2022 or 2023)
- **Free AI first, a human second.** A free AI advisor gives possible explanations ranked by likelihood and an AI-written plan
  with a **SOAP note for the clinician**. When the patient needs a human, a video visit costs a flat $39 (uninsured) or the
  insurance copay.
- **The handoff is the product.** The AI does the history-taking so the doctor starts informed. It is the same idea as our
  Doctor Share Link and "send my case to a clinic".
- **A narrow, measurable, regulated wedge:** a state-backed pilot lets the AI renew about 200 common chronic-care
  prescriptions for a $4 fee. Phase one has a physician signing off each one. Reported: AI recommended approval in 72% of
  cases and physicians agreed with 91% of its recommendations.
- **The cost of autonomy:** 11 of 14 board physicians urged the state to stop the pilot. Regulators and doctors push back
  when AI acts alone.
- Described as a "micro-agentic consensus" of several AI agents (no detail public). Raised $5M seed, $20M Series A and
  $40M Series B within about a year (press).

## What we copy, and what we do not

| Lesson | What Rohini does |
|---|---|
| Free first value, human handoff is the business | Patient gets a short answer plus questions free. The handoff is "send to a clinic near me" / "request appointment" with the summary attached. |
| Sell professionals the tool that runs their day | Clinic flat subscription (never per patient). Next product investment: the clinic's **daily schedule** and **reminders**. |
| One account base, a separate experience per role | Done: Patient / Clinic / Owner views, chosen by who the account is. |
| The AI note saves the doctor time | The clinic opens a one-page case before the patient arrives. Measure minutes saved honestly. |
| Narrow wedge, measured accuracy | "Prepare for the doctor", not "diagnose". Keep publishing our own accuracy numbers. |
| Do not act alone | No prescribing, no autonomous decisions. Human always in the loop. This is also what keeps us clear of the regulator. |
| Money layers later | Clinic subscription now. Consults, pharmacy, diagnostics only after trust and legal review. |

**What we do not copy:** autonomous prescribing; commission on consultations (it reads as a cut under medical ethics rules);
selling leads; building a separate doctor app before the clinic side has real daily users.

## Principles for every screen

1. One screen, one job. A patient never sees clinic things; a clinic never sees patient things.
2. The first thing on a finished case is the answer, then the questions to ask. Everything else is one tap away.
3. A clinic's home is **today**: who is coming, who is waiting for an answer, what they sent.
4. Never show something we cannot stand behind: verified clinics only, uncertain things labelled as uncertain.
5. Every number we show about ourselves is an estimate unless measured, and says so.

## Order of work (owner decision)

1. **Stabilise what is built.** Test version 15 on real phones: roles, appointments, owner console, short result. No new
   features until this passes.
2. **Clinic schedule and reminders.** Clinic sets days and hours; confirmed appointments appear as "Today"; patient gets a
   push reminder the day before; the clinic marks "came" or "did not come". This is the habit that makes a clinic keep paying.
3. **WhatsApp and SMS for the patient side of reminders** (India's real channel), through an approved provider.
4. **One-tap handoff** from the finished case: "Send this to a clinic near me" with the appointment request pre-filled.
5. **Clinic plans in the app** once ten clinics use the schedule weekly.
6. **Measure:** clinics active weekly, requests answered within a day, no-show rate, minutes saved per case opened.

## Risks to watch

- Verifying every clinic by phone does not scale past a few hundred; plan a lighter check later (registration number lookup).
- Push and SMS cost money per message; budget before turning on reminders.
- Any claim of accuracy or time saved must be measured before it is printed anywhere.
