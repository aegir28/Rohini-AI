> **NEEDS REWRITE 2026-11-24: this page leads with reminders, which misstates the product. See company/playbooks/positioning.md.**

# Website clinic page: DRAFT (copy, English only)

**DRAFT: not published. Founder approves; compliance-trust audits; counsel sees the privacy and trial lines first.**
Guardrails applied: `company/playbooks/marketing-guardrails.md`. Facts checked against `company/content/brand-kit.md` section 10 (features that exist in the test version). No prices, numbers, user counts, testimonials, doctor names or "51 specialists" figure. No WhatsApp/SMS promise (not built).

**URL:** `/clinics`
**Page title (SEO):** Daily schedule and appointment reminders for clinics | Rohini AI
**Meta description:** A simple daily appointment list and next-day reminders for independent clinics. Free 30-day trial. Test version.

---

## Hero
**A calmer clinic day: see who is coming, and remind them the evening before.**
Rohini AI gives your clinic one simple list of today's appointments and sends each patient a short reminder the evening before, to help reduce missed visits.
[Button: Ask for a 10-minute demo] [Link: See how it works]

*Rohini AI is a test version. It is not a doctor and does not diagnose or suggest treatment. Every clinical decision stays with you.*

## What your clinic gets
1. **Today at a glance.** Confirmed appointments grouped by morning, afternoon and evening, with one tap to mark **Came** or **Did not come**.
2. **Your hours, your limits.** Choose which parts of each day you are open and how many requests you will take for each part. Patients see only what you offer.
3. **A reminder the evening before.** One notice: "You have an appointment tomorrow." It carries no names and no health details.
4. **Requests inside the app.** Patients ask for an appointment in the app; you confirm or decline.
5. **A QR sign for your waiting room.** (Available when the app goes public; we will not ask you to put one up during the test.)

## How a 30-day trial works
1. We talk for 10 minutes and I show you the app.
2. Once the clinic agreement and privacy terms are ready, we open your clinic on a free 30-day trial. [HOLD: wording depends on counsel; do not promise a start date.]
3. You use the Today list for your own appointments. The trial needs no patient health details.
4. After 30 days you choose whether to continue. [HOLD: price not confirmed by founder; do not publish a price.]

## Your patients' privacy
* The trial needs no patient health details, and reminders carry none.
* Patients decide whether to share anything with your clinic.
* We are a small team building carefully. Our privacy notice and clinic terms are being reviewed by a lawyer before launch. [HOLD: link when counsel signs off.]

## What Rohini AI is not
* Not a doctor, not a diagnosis, not a treatment suggestion.
* Not a marketplace: we do not sell leads, take commissions or charge per patient.
* Not endorsed by any doctor or hospital. We do not use anyone's name without written permission.

## Frequently asked questions
**Is this free?** The first 30 days are free. Pricing after that is not decided yet and we will tell you before the trial starts. [HOLD]
**Do I need to enter patient records?** No. The trial needs no patient health details.
**Does it send WhatsApp or SMS?** Not yet. Today it sends an in-app notice the evening before. We will say so clearly if that changes.
**Which clinics is it for?** Independent clinics and small practices that see patients by appointment and have repeat visits.
**What if my staff are not technical?** The Today list is one screen. I will set it up with you on the demo call.
**Who is behind it?** Akshat Gupta, founder, Indore. [HOLD: founder to confirm he wants his name and city public.]
**How do I stop?** Tell us, and we stop contacting you straight away.

## Contact
[HOLD: founder decides whether the company email is public.] Option A: `ai.rohinicorp@gmail.com`. Option B: a short form (clinic name, city, preferred contact, best time) that emails the founder.

*Rohini AI. Before you take a second opinion, know exactly what to ask.*
*Test version. Not a medical device and not a substitute for a doctor.* [HOLD: "not a medical device" wording only after counsel, see `company/legal/claims-audit-status.md` item 7; otherwise use "not a substitute for a doctor".]

---

## Guardrail self-check
| Rule | Pass? | Note |
| --- | --- | --- |
| No "AI doctor", diagnose, treat, prescribe, cure, safe, accurate, validated | Yes | "doctor" appears only in "not a doctor" and "substitute for a doctor" |
| No unmeasured numbers | Yes | Only "30 days" (the trial rule) and "10-minute demo" |
| No endorsement or testimonials | Yes | Says none exists |
| Features exist in repo | Yes | Today list, hours/limits, push notice, requests, QR sign (in app) |
| No unbuilt features promised | Yes | WhatsApp/SMS stated as not yet |
| Needs counsel before publish | Yes | Trial terms, privacy line, medical-device wording |

## Implementation notes (for engineering, not published)
* The public pages live in `frontend/src/content/public-pages.ts`; add a `/clinics` route in that style, with English only for now, or ship as a static page on the marketing site.
* Do not link the page from the Play listing or the app until the HOLD items are resolved.
* Preview file: `company/website/clinic-page-preview.html`.
