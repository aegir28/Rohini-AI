# Product direction: what Practo and Doctronic teach, and what Rohini AI does with it

Written as the owner's decision record. Facts below come from public web sources (2026); company numbers are company claims.

## What the research showed

**Practo** began as a doctor listing and booking site. The durable money came from software sold to the provider
(Practo Ray, a subscription practice-management tool), not from patients and not from per-lead fees. Its own claim is
about 90% of India's clinic-software market; revenue is reported at roughly ₹230 to 240 crore a year. Lesson: the
provider's daily workflow is the lock-in. Listing alone is easy to copy and patients walk around it.

**Doctronic** is an AI "doctor" that asks clinical questions, explains, and hands over to a licensed doctor by video. In
Utah's regulatory sandbox it renews about 190 chronic-condition prescriptions: a physician reviews its first 250 decisions
per drug class before it works alone, it escalates anything doubtful to a human, and it charges a small fee per renewal.
Lessons: (1) one narrow, frequent, low-risk job beats a general chatbot; (2) a human sits behind the AI and says so;
(3) the regulator was brought in on purpose; (4) even so it met strong resistance, and the "AI doctor" label itself was
attacked. In India only a registered medical practitioner may prescribe, so an AI that acts like a doctor is not an option
here. The AI must prepare people and doctors, never replace the doctor.

## What that means for Rohini AI

Our wedge is the thing neither does well: the patient arrives at the clinic with their own records already understood, and
the doctor opens a short, structured brief before the patient sits down. That is a pre-visit and between-visit product, and
it is legal in India because the doctor stays the decision maker.

The billion-dollar logic, stated honestly:
1. **Retention.** Reports are episodic. The reason to open the app every month is the family Health Book (parents' and
   children's records, lab trends, medicines, follow-ups), not one-off second opinions.
2. **Provider money.** Follow Practo: the clinic pays a flat subscription for a tool it uses every day (today's patients,
   pre-visit briefs, reminders), never per patient.
3. **Zero-cost acquisition.** Every clinic's QR sign and every shared family link brings in patients without ads.
4. **Trust as the moat.** Human doctor review behind high-risk results (the Doctronic lesson), visible and honest.
5. **Data rails.** ABDM/ABHA (hundreds of millions of accounts) lets records arrive with consent instead of photos.

## Decisions (in order)

| # | Build | Why | Blocked by |
|---|---|---|---|
| 1 | Clinic "Today": queue of patients with pre-visit briefs, confirm/decline, no-show reminders | Daily use by the provider = what Practo monetised | nothing |
| 2 | After the visit: patient records what the doctor said (voice, Hindi/English); app turns it into a plain plan, medicines and follow-up reminders | Retention loop; documentation, not advice | real AI provider |
| 3 | Family Health Book as the home screen for returning users | Retention | nothing |
| 4 | "Doctor check": a registered doctor reviews a high-risk result, paid add-on | Trust and revenue; Doctronic's human-in-the-loop | doctors on contract, lawyer |
| 5 | ABHA sign-in and consented record fetch | Removes upload friction; moat | ABDM registration |

## What could kill this (be critical)

- Real patients cannot be served until synthetic-only mode is lifted: paid Supabase, real AI provider, security review, lawyer.
- Two-sided cold start: no clinics means no appointments; no patients means no reason for clinics. Start with one city and
  ten clinics the founder personally visits.
- Liability and the "AI doctor" perception: never call it a doctor; keep the disclaimer and the doctor-decides rule.
- Unit economics: AI cost per case must stay well under the credit price; measure it per case before scaling.
- A billion-dollar outcome is a possibility to work toward, not a forecast. Most health startups fail on trust,
  regulation or cost of acquisition, so each milestone above is a real test, not a formality.
