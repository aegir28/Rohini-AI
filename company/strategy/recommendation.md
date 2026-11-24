> **CORRECTION 2026-11-24 (founder):** source links in the brief make it longer to read, so they are wrong for patients and doctors. Also, most USPs listed below (prepared patients, checked statements, neutral/ethical, doctor brief) ALREADY exist in the product; they are not new. Only the Confirmed Case File and the per-clinic measured proof are candidate additions, and the founder has not approved them. Treat this file as a draft to rework.

# Recommendation: the business upgrade for clinics, hospitals and doctors (CEO, 2026-11-24)

Built from `research-landscape.md`, `research-buyers.md`, `research-regulation.md`. **Caveat: all three rest on web-search summaries; no primary page was opened, so no figure here may be quoted externally until verified. This is not legal advice; counsel confirms every regulatory point.**

## 1. The honest starting point
* "AI explains your records" is no longer unique: OpenAI (ChatGPT Health, Jan 2026) and Anthropic (Claude for Healthcare, Jan 2026) launched consumer record features, built on US record plumbing. Ambient scribes (Abridge, Microsoft, Epic, Eka, HealthPlix) are crowded and funded. Anyone claiming "nobody can copy this" is wrong: big AI firms and Eka/Practo could copy features. We can only build a defensible position, not a magic one.
* The gap the research found: **messy Indian records (photos, handwritten prescriptions, regional lab formats, WhatsApp PDFs, Hindi), handed to the doctor in a form the doctor can trust.** No Indian, multi-perspective, patient-originated brief product was found (shallow search, not proof of absence). The pain (patients arriving with scattered records, 2 to 10 minute consults) is plausible but the time lost is unmeasured.
* Reminders and scheduling are cheap and crowded (a reminder costs about INR 0.12 to 0.15, nobody pays much for it alone). Never the lead.

## 2. The product to build: Rohini Case-Ready, with a Confirmed Case File
**What the clinic gets:** before the visit, a one-page brief of the patient's own records (timeline, medicines as written, results next to printed ranges, what is missing, where records disagree), delivered through the clinic's QR or share link to the clinic inbox, exportable into the doctor's own notes or EMR. The doctor reads one page instead of a pile of photos.

**What makes it different, and what is honestly defensible (none of it proven yet):**
1. **Checked behind the scenes, simple on screen.** Statements are checked against the person's own documents and unsupported ones are removed, but the brief itself stays short and plain. NO source links, chips or click-throughs in the doctor or patient view: they add reading time. (Already how the product works: `docs/sevoai-upgrade-brief.md` removed source chips on purpose.)
2. **Treating-doctor confirmation loop (the unique idea).** The doctor can mark facts "confirmed / corrected" (one tap) at the visit. The patient then carries a *Confirmed Case File*: AI-read facts plus the treating doctor's confirmations, travelling to the next clinic. Over time this is a clinician-confirmed record layer that a chatbot cannot produce alone, and each confirmation improves our measured reading accuracy on Indian documents. This is the data and trust moat, and it needs consent, a measured benchmark and real clinics.
3. **Measured Indian-record accuracy.** We publish only measured, method-stated results on consented Indian records (a benchmark nobody has shown). Honest status: not yet measured; real data is gated.
4. **Neutral and patient-controlled.** No commission, no referrals, no lead selling, delete-your-data; works across clinics and labs because the patient holds it.
5. **Clinic-side proof of value:** each clinic sees its own "records-review time" evidence (see section 5), not our claims.

**Keep the doctor view factual.** No "possible conditions", no test suggestions, no medicine-conflict alerts in the doctor brief at first; label differences as "records disagree" (dates, medicine lists). That is the safer side of CDSCO software rules (counsel to confirm).

## 3. Who pays, and why it is profitable for them (to be proven)
| Buyer | Pain (evidence) | What they pay | Profit logic |
| --- | --- | --- | --- |
| Solo and small-clinic specialists (first) | Short consults, scattered records (anecdotal) | Flat monthly seat; software anchors INR 12,000 to 25,000 per year | Minutes returned per consult x consults per day; fewer repeat tests; stronger follow-up. Test with a stopwatch, not claims |
| Nursing homes, 10 to 50 bed hospitals with out-of-town or international patients (second) | Fragmented case files; about 650,000 international patients in 2024 (HFS, unverified) | Flat annual plan for the referral/international desk | Faster triage by the desk, fewer back-and-forth calls |
| Diagnostic labs (third) | Patients want understandable reports | Flat subscription, never per referral | Retention. Higher regulatory risk (explaining reports): test later |
Not now: insurers/TPAs (long cycles; completeness-only is the safe version), corporate benefits (low per-head, incumbents), pharma programmes (ethics and legal exposure).

## 4. Our economics (estimates, from `company/finance.md`)
* AI cost per full case is estimated INR 3 to 46 (about INR 6 to 17 base). **A clinic subscription alone can lose money if a clinic sends many cases**: 300 briefs a month at INR 17 is about INR 5,100, more than a INR 1,999 seat. So price it as: clinic **seat** (workspace, inbox, confirmation tools) + **cases paid by the patient's credit** (first report free, then packs) or a fair-use allowance per seat. Use the routed plan (60 to 75% cheaper) for briefs.
* Scenario arithmetic, not a forecast: 50 clinics x INR 1,999 per month = INR 99,950 per month before GST and costs. Fixed monthly cost estimated INR 3,090 to 12,722.
* Flat fees only. No per-patient, per-report-to-doctor or per-referral fee (NMC referral and cut-practice rules; counsel to confirm).

## 5. How we prove it before building more (no real patient data needed)
1. **Time-and-motion test on fictional cases:** 10 to 20 doctors read a raw pile of synthetic records, then our brief, for the same case; we time how long it takes to get the key facts and record accuracy. First hard evidence, legal today. (The doctor-validation packets are the starting material.)
2. **10 to 20 doctor interviews** (founder-led, in Indore first) on: records time, what they would pay, where the brief must not go.
3. **5 clinic design partners** on the test version with fictional cases, then real consented pilots only after the gates close.
4. Decide on a first price by asking, not guessing (INR 999 to 1,999 per month is the test range, founder confirms).

## 6. What to stop or change now
* Do not lead with reminders, scheduling or "AI doctor". Do not compete with ambient scribes.
* Remove or hold the "ranked first in nearby care" paid perk: NMC advertising guidelines (reported Oct 2026) reportedly ban paid rankings and platform ads; counsel decides.
* No doctor names, testimonials or endorsements in any marketing.
* Defer ABDM integration (reported 4 to 9 months, audit cost unverified) until a clinic partner needs it and gates close.
* Hold the clinic-side "possible conditions" and medicine-conflict output out of the doctor view until counsel and doctors review (CDSCO risk).

## 7. Top risks
1. Doctors may not use another screen: one-tap confirmation must take seconds; test early.
2. The time saved may be small: measure before pricing on it.
3. OpenAI, Anthropic, Eka or Practo could ship similar features; our edge must be measured Indian-record accuracy, the clinician-confirmed layer, the clinic network and trust. Review quarterly.
4. Regulation: CDSCO device boundary, DPDP (SPDI until about May 2027; children's data), NMC rules. All need counsel.
5. Real data gates are still open: nothing here reaches real patients before the three gates and doctor validation.

## 8. Decisions for the founder
1. Confirm the lead: "Rohini Case-Ready" (patient brief to clinic) with the Confirmed Case File idea.
2. Approve the time-and-motion test and doctor interviews as the next 30 days.
3. Pricing test range and the seat + patient-credit structure.
4. Which first segment: solo/small specialist clinics (my pick) or international-desk hospitals.
