# Research: patient booking flows and doctor dashboards (public information)

Prepared 2026-11-27 for founder review. DRAFT. Not legal advice; every legal point is for counsel to confirm.
Positioning rules applied (company/playbooks/positioning.md): Rohini AI prepares people for a second opinion; the doctor decides; simple UX; flat fees only (no commission, no paid ranking, no per-booking fee); no WhatsApp (founder decision 2026-11-24, engineering/reminder-channel.md); we take no consultation fees; the clinic schedule is a secondary tool, never the lead.

## 0. How to read this file, and the limits of the research

- **Evidence labels.** `[S]` = the claim comes from a web-search result summary naming that URL; **I could not open the page itself** (see the next point), so treat it as "reported by the search tool", not "read by me". `[V]` = vendor marketing claim (not independent). `[R]` = user review or complaint-site anecdote. `[U]` = unverified: from general knowledge or inference, no source read. Date accessed for every URL: 2026-11-27.
- **Fetching was blocked.** The session's WebFetch could not resolve www.zocdoc.com or www.practo.com (host not on the session's allowed network list), and I stopped trying other sites as instructed by the tool. So no page was read directly; everything below rests on search summaries. Where a source would settle a point, it is listed in section 9 ("sources not opened").
- **Tap counts of competitors are NOT measured.** I did not walk through any app. Where a count appears for a competitor it is marked `[U]` (estimated from the described flow). The only counts I treat as designs are Rohini's own targets in section 6.
- **App-store review themes** come mostly from complaint aggregators and a few store reviews surfaced by search, not a systematic read of store reviews. Anecdotal; complaint sites over-represent problems.
- Mfine: a search returned nothing about it (it may have wound down; `[U]`). Cure.fit/cult.fit and Tata Health: only thin, partly unofficial sources. Marked as such.

## 1. Part A. Patient-side booking in leading apps

### 1.1 Per-product notes (find, slots, taps, form, consent, confirm, reschedule, waitlist, model, no-show, language, complaints)

**Practo (India)**
- Find: search by specialty or doctor, then profile. Sources describe booking, cancel and reschedule only from the help side; the search flow itself was not described [S].
- Slots / model: instant booking of a slot shown by the doctor/clinic; "cashless" and prepaid paths exist [S]. Patients book free of charge (older catalogue, may be dated) [S] https://www.slideshare.net/slideshow/practo-for-doctors-product-catalogue/56055488
- Cancel/reschedule: cancel any time before the slot, from Appointments > "I need help with my appointment"; cashless appointments can be rescheduled until 2 hours before, subject to the doctor's availability [S] https://www.practo.com/company/payment-faq
- No-show: Practo's Patient No-Show Policy: for prepaid appointments marked no-show or cancelled, a refund may be processed after verification; if verification shows the patient attended, the refund is rejected [S] https://www.practo.com/company/pns-policy . A Rs 50 no-show fee on a prepaid booking with the remainder refunded is stated in the same help text [S] (payment-faq above; confirm the exact current wording).
- If the doctor is unavailable: patient is told to ask the clinic to cancel, then the full amount is refunded; otherwise contact Practo the same day [S] payment-faq.
- Complaint themes `[R]`: paid appointment, doctor on leave or clinic no longer takes Practo bookings, patient not told; refunds slow or unanswered; support routes to "reinstall and retry"; fake helpline scams. https://ca.trustpilot.com/review/practo.com , https://www.consumercomplaints.in/bycompany/practo-a445326.html
- Languages, consent text, taps: not found. `[U]`

**Eka Care (India)**
- Patient app is mainly an ABHA and records app; it advertises booking doctor visits through ABHA and booking hospital appointments through ABHA "Scan & Share" [V][S] https://apps.apple.com/in/app/eka-%20care/id1561621558 , https://eka.care/s/for-patients
- A sample doctor-profile page says online consultations booked on the Eka site are "confirmed by the doctor instantly" (example page, not a real listing) [S] https://www.eka.care/doctor/john-doe-1753682218 . So the model appears to be instant confirm. `[U]` for slot display, form, consent.
- Doctor side takes bookings, walk-ins, and WhatsApp/Google-sourced appointments [V][S] (see Part B).

**Apollo 24|7 (India)**
- Flow per Apollo's own help text: choose doctor/specialty, choose an available slot, pay to confirm, join the consultation room at the time [S] https://apollo247.com/faq . (A freshdesk page on a test subdomain says the same; less authoritative.)
- Reschedule an online consultation up to 3 times free; Apollo reserves the right to reschedule or cancel without notice; refund in 5 to 7 working days; online consultations from Rs 200 [S] https://apollo247.com/terms , https://apollo247.com/refund-policy , https://perfpatients.apollo247.com/faq
- Model: prepaid instant slot; payment is part of confirmation. For Rohini this is the opposite of what we do (no fees).
- Complaint themes `[R]`: doctor late or the app says "doctor will join in 15 mins" and then asks you to cancel; refunds stuck; mostly pharmacy/lab delivery complaints elsewhere. https://apps.apple.com/IN/app/id1496740273 , https://www.consumercomplaints.in/bycompany/apollo-247-a613810.html

**Tata 1mg (India)**
- Consultations are symptom-driven and chat/voice/video based, not a calendar: "Consult Doctor in 1 click ... select a symptom to book in 1 step", from Rs 199, "talk within 30 min", free follow-up 3 days [V][S] https://www.1mg.com/online-doctor-consultation
- Lab tests: search/add, pick lab, details plus time slot, phlebotomist assigned on confirmation [V][S] https://www.1mg.com/labs . The lab slot flow is the useful pattern (four steps).
- Not a clinic-appointment model. Cited here mainly as the "fewest taps" extreme (1 step) for urgent text consults.

**Lybrate (India)**
- Instant online consult or book a clinic visit; fee range wide [S] https://www.businessinsider.in/indian-app-built-by-ex-facebook-employee-helps-you-meet-doctors-through-text-voice-video-chat/articleshow/53064076.cms
- Complaint themes `[R]`: doctor did not join a booked call, refund not received, support hard to reach. https://www.consumercomplaints.in/bycompany/lybrate-a403121.html , https://voxya.com/consumer-complaints/booked-online-appointment-doctor-not-joined/263799

**Cure.fit / cult.fit care and Tata Health (InstaDoc)**
- Only weak sources: care.fit launched video consults [S] https://inc42.com/buzz/curefit-launches-telemedicine-services-under-care-fit-vertical ; InstaDoc: 24x7 instant online consults, 15 specialities (2021) [S] https://www.biospectrumindia.com/article/pdf/19788 . A cloned page claims cancellation only until 60 minutes before; that is a clone site, `[U]`. Not enough to analyse. Do not rely.

**Mfine**: nothing found. `[U]`

**Docplanner / ZnanyLekarz / Doctoralia**
- Marketplace of reviews plus instant online booking; the doctor software adds SMS, email and WhatsApp reminders and campaigns [V][S] https://capterra.com/p/253301/Doctoralia-Pro/ ; claims "cut no-shows by half" [V][S] https://docplanner.com/ . Patient screen flow not described in any source I got. A Trustpilot item shows a slot shown as taken ("doctor already has a visit") `[R]` https://www.trustpilot.com/review/znanylekarz.pl . Everything else `[U]`.

**Doctolib (France/Germany/Italy)**
- Registration for patients needs phone, email, date of birth, password [S] https://www.thelocal.fr:443/20220128/how-to-use-french-medical-website-doctolib
- Confirmation by email or SMS, reminder about 48 hours before or the day before [S] https://www.connexionfrance.com/healthcare-guide/doctolib-is-widely-used-for-making-appointments/771078
- Waiting list: patient can click to be alerted if a slot is cancelled (not all appointments offer it) [S] same Connexion page.
- Vendor claim: no-show about 2%, some sites under 1% [V][S] https://icthealth.org/news/how-this-platform-mastered-the-art-of-appointment-management
- Cancellation rules and ID verification: not found `[U]`. A 2023 press item says cancelling became "more complicated" (reason not retrieved) https://www.journaldugeek.com/2023/07/05/sur-doctolib-annuler-un-rendez-vous-va-devenir-plus-complique/
- Patient complaint (letters page, anecdotal): booking is a mess when slots are scarce [R] https://www.connexionfrance.com/magazine/letters-online-bookings-for-french-medical-appointments-are-a-mess/693977

**Zocdoc (US)**
- Real-time openings pulled from the practice's scheduling system, rules by visit type, length, new vs returning; books instantly [S] https://www.zocdoc.com/resources/blog/article/how-zocdoc-works-for-patients/ , https://www.zocdoc.com/blog/guides/can-i-book-a-doctor-online-with-my-insurance/
- Insurance matched to the practice's accepted plans; verification does not guarantee in-network [S] https://www.zocdoc.com/blog/facts/insurance-matching-and-verification/
- After booking: practice intake forms sent automatically, no account needed to complete them; patients asked by default to upload insurance card images right after booking [S] https://www.zocdoc.com/provider-help/en/articles/8699758-understanding-your-appointment-card
- Reminders: several from a week before; SMS asking to confirm attendance; cancellation policy text soon after booking [S] https://www.zocdoc.com/provider-help/en/articles/8774438-what-does-zocdoc-do-to-prevent-cancellations-and-no-shows , https://www.zocdoc.com/provider-help/en/articles/8774519-what-communications-do-patients-receive-from-zocdoc-after-booking
- Reschedule/cancel: from the confirmation email, site or app; email confirmation of the change [S] https://www.zocdoc.com/patient-help/en/articles/8724732-how-do-i-reschedule-or-cancel-my-appointment
- Model: instant booking, then the practice reviews a "New booking" in its Inbox within 24 hours to confirm insurance, visit reason, readiness [S] https://www.zocdoc.com/provider-help/en/articles/8695490-how-to-use-inbox . So it is "instant book plus after-the-fact practice check", not request-and-approve. (The tool could not confirm any approve/decline step.)
- Provider rules: minimum lead time, max daily new-patient slots, buffer time, accepted plans [S] https://www.zocdoc.com/provider-help/en/articles/8818254-patient-reach-network-bookings . New-patient fee per booking (a per-booking fee: the exact thing Rohini must not copy) [S] same article.
- Waitlist: described as a practice-side tool in blog posts; I did not confirm a patient-facing waitlist [S] https://www.zocdoc.com/resources/blog/article/how-to-improve-patient-waitlist-management-and-fill-cancellations-faster/

**NHS App (UK)**
- Shows GP slots the surgery has released online, up to the next 16 weeks; no urgent booking; surgery may switch online booking off [S] https://www.nhs.uk/nhs-app/help/appointments/managing-gp-appointments/ , https://www.nhs.uk/nhs-app/help/appointments/book-gp-appointment/
- Cancel: from the appointment; late cancellation may be blocked by the surgery. No direct reschedule for GP slots: cancel and rebook [S] same.
- Hospital e-Referral: "Ask to reschedule" goes to the provider, the appointment shows "pending"; cancelling may remove you from the waiting list and need a new referral [S] https://www.nhs.uk/nhs-services/online-services/nhs-app/nhs-app-help-and-support/using-the-e-referral-service-in-the-nhs-app/ . Useful pattern: a clearly labelled "pending" state and a warning before an irreversible cancel.
- "Add to calendar" for appointments [S].

**Halodoc (Indonesia)**
- Site/app booking for hospitals and clinics; some via WhatsApp or Google listing; schedules can change so availability shown may not be final; HaloAssist in-person helper at partner hospitals [S] https://www.halodoc.com/haloassist . A review says Halodoc itself confirms the booking and complained the clinic had not changed the schedule [R] https://apps.apple.com/sg/app/id1067217981 . Rest `[U]`.

**General pattern: Calendly-style self-scheduling**
- No Calendly-specific source was retrieved. Pattern from general knowledge `[U]`: pick a day, pick a time chip, enter name and email, confirm; calendar invite and a reschedule/cancel link in the confirmation. Healthcare-booking blogs say fewer fields and showing insurance (or other conditional) fields only when needed raise completion, every extra screen is an exit point, and 60%+ of healthcare web visitors are on mobile [V][S] https://www.marceldigital.com/blog/optimizing-healthcare-appointment-forms-with-cro-and-ux-strategies , https://www.zocdoc.com/resources/blog/article/high-converting-healthcare-booking-experience-looks-like/ . A form-field test of 5 vs 7 vs 9 fields (lead-gen, not healthcare) favoured 5 [V][S] https://blog.adobe.com/en/publish/2018/07/09/less-dos-donts-designing-web-forms . One physical-therapy vendor case study: conversion 25% to 45% after simplifying the form and adding reminders (anecdote) [V][S] https://www.zigpoll.com/content/how-can-i-optimize-the-client-intake-process-within-my-physical-therapy-clinic's-sales-funnel-to-significantly-increase-appointment-bookings-and-reduce-dropoffs

### 1.2 Cross-product findings for patient booking

1. Two models exist. **Instant confirm** (Practo, Apollo, Zocdoc, Doctolib, Eka sample page) and **request then approve** (NHS e-Referral reschedule, and Halodoc-style partner-hospital bookings; also any clinic that does not publish live slots). Instant confirm only works if the clinic's slot data is live and honest; the biggest complaint theme in India is the broken promise (doctor on leave, clinic not taking bookings, doctor not joining) `[R]`.
2. The money step is a complaint magnet in India (refunds, no-show fees). Rohini has no payment step, which removes that entire complaint class. Keep it that way.
3. Reminders are standard (about 1 week to 1 day before); evidence of effect: digital notifications gave about 25% relative fewer no-shows in a 2016 meta-analysis of 26 studies (21% to 15%) [S] https://bmjopen.bmj.com/content/6/10/e012116.full ; message wording changed the rate in a large A/B test (guilt-framed text 14.2% vs 21.1% control) [S] https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7310733/ ; one review found no difference between day-before and week-before timing [S] same search. Implication: one well-worded evening-before reminder is enough (matches the repo's current design).
4. Waitlists are rare for patients in the sources: Doctolib has them on some appointments; Zocdoc's is practice-side. An automated-waitlist study (not a product) moved visits up by a mean 22.6 days [S] https://pmc.ncbi.nlm.nih.gov/articles/PMC11938453/ . For Rohini: avoid at launch (clinics are small, slots few).
5. Reschedule is often weaker than cancel (NHS GP: cancel and rebook; Practo: depends on availability).

## 2. Part B. Doctor / clinic side

Evidence here is thinner: most India vendors publish marketing pages only. Labels as above.

| Product | What the sources say | Source |
| --- | --- | --- |
| Practo Ray (India) | Advanced calendar, multi-doctor management, billing, charting, SMS/email reminders, reporting and analytics `[V]`; virtual-number calling with recordings; no source on a live queue or role permissions (an unofficial Scribd doc lists appointments per day, revenue per doctor, acquisition source, conversion: unverified) | https://www.practo.com/ray , https://www.techjockey.com/detail/practo-ray `[S]` |
| Eka EMR (India) | Set up calendar, online appointments, add walk-ins, bill per consultation `[V]`; Queue Management Services `[V]`; "real-time revenue and appointment insights" `[V]`; also tracks appointments from WhatsApp, walk-ins and Google `[V]`; no pre-visit intake feature found; pricing example Rs 16,999 per year for 1 doctor, 2 staff (third-party review, may be stale) | https://www.eka.care/eka-for-doctors/emr-ehr-medical-software/endocrinologists , https://apps.apple.com/us/app/id1598859349 , https://www.g2.com/products/eka-care `[S]` |
| DocPulse (India) | Central calendar fed by website, IVR phone booking, mobile app and front desk; IVR booking/cancel without staff, 24x7; SMS/email reminders; claims fewer double-bookings `[V]`; no dashboard widgets described | https://docpulse.com/appointment-booking-software-ivr/ `[S]` |
| Healthray (India) | Own blog: tokens and queue software are different; a system that only does scheduled appointments "will not work in an Indian OPD", so handle appointments plus walk-ins and send updates to a waiting-room screen; EMR lists dashboards, OPD and appointment management `[V]`; HMIS from Rs 99,999 and EMR from Rs 49,999 (third-party listing) | https://healthray.com/blog/doctor-appointment-system/from-long-lines-to-fast-care-the-power-of-doctor-queue-management-software/ `[S]` |
| Drlogy (India) | QR-code quick appointment and patient registration, online appointment book for patients and medical representatives, patient app, reminders by SMS/email/WhatsApp/app, payments, feedback `[V]` | https://drlogy.com/clinic-software , https://www.capterra.com/p/213153/Drlogy/ `[S]` |
| Doctolib Pro (EU) | Agenda with appointment reasons, individual booking rules per practice, automated reminders, statistics: share booked online, new patients, no-shows `[V]`; secretary/assistant role details not found; price about EUR 129 to 139 per month (aggregators, may be stale) | https://www.capterra.com/p/184480/Doctolib/pricing/ , https://www.selecthub.com/p/patient-scheduling-software/doctolib-pro/ `[S]` |
| Zocdoc provider portal (US) | Inbox of "New booking" items; open one to see the appointment card with patient details and contact; confirm within 24 hours; cancel/reschedule from Inbox or calendar; rules: minimum lead time, cap on daily new-patient slots, buffer time, accepted plans; notification settings page exists; blog advises tracking no-shows / scheduled, split by booking channel | https://www.zocdoc.com/provider-help/en/articles/8695490-how-to-use-inbox , https://www.zocdoc.com/provider-help/en/articles/8699793-how-to-be-notified-of-new-appointments `[S]` |
| athenaOne (US) | "Today's Appointments" worklist sortable by time or provider; schedule summary of appointment counts and open time; online check-in status with colour codes (intake done / ready for provider / visit under way); Insights Dashboards define no-show rate = cancelled and marked no-show / scheduled; Workflow Dashboard for follow-ups needs a permission | https://help.athenahealth.com/Ohelp/Content/Todays_Appointments_PH.htm , https://help.athenahealth.com/Ohelp/Content/InsightsDashboards/InsDbds_Operational_Efficiency_PH.htm `[S]` |

### 2.1 Findings for the doctor/clinic side

1. **The "Today" view is the home screen** in every serious product: today's list by time, with status (arrived, ready, in progress). athenaOne adds colour-coded "intake done, ready for provider". For Rohini: Today list showing, per case, only "brief ready / not opened / opened" is the equivalent and already exists as the secondary tool (positioning.md item 9).
2. **Walk-ins matter in India.** Healthray's own advice is that a schedule-only product does not fit an Indian OPD `[V]`. Rohini is not an OPD system and must not try to become one; it should simply not assume every patient has a slot (a brief can arrive with no appointment, via the Doctor Share Link).
3. **Availability settings are small**: lead time, daily cap for new patients, buffer, visit reasons (Zocdoc, Doctolib). Rohini's "open hours and limits" matches; keep it to hours, a daily cap and a closed-days list.
4. **Approval vs auto-accept**: Zocdoc books instantly then asks the practice to confirm readiness within 24 hours; Eka sample says doctor confirms instantly. For a second-opinion case, which may be complex, request-and-approve with a visible "pending" state fits better than instant book (see section 6).
5. **Analytics that the vendors show**: share booked online, new patients, no-shows, appointments per day, revenue (revenue is out of scope for us). The no-show rate definition is simple: no-shows / scheduled. Rohini's partner evidence rule (aggregates only, no patient identity) should stay.
6. **Roles**: no source describes roles in detail. Minimum for a clinic: doctor, and a front-desk member who can see the inbox and Today list but not edit settings `[U]` (design inference; Rohini already has clinic members).
7. **Mobile vs desktop**: Eka and Practo have separate doctor apps (Practo Pro, Eka Doc) and web [S]; clinic staff use desktop at the desk, the doctor uses the phone between patients `[U]`. The approval action must work fully on a phone.
8. **Onboarding**: vendors claim same-day set-up (DocPulse "up and running in one day" `[V]`, unverified). Rohini target: a clinic gets from sign-up to receiving a first brief in one sitting; QR code on the desk is the lowest-friction entry (Drlogy, Rohini both use QR).
9. **Reports/exports**: appear only as generic "reports". Do not build exports at launch; a monthly aggregate count is enough.

## 3. Part C. What a doctor needs in a pre-visit brief

### 3.1 Referral and handover standards
- Specialists' preferred referral content: a Delphi-style review found 15 preferred data elements and recommended a **one-page structured report**; the most valued were management plan, clinical formulation, physical and test findings; history was least preferred [S] https://pmc.ncbi.nlm.nih.gov/articles/PMC5975156 (search summary named this and mcmaster.ca; confirm which study).
- A referral should state why the patient is referred, what has been investigated, what outcome is sought [S] https://www1.racgp.org.au/newsgp/clinical/how-to-write-effective-referral-letters-three-us
- GPNotebook's content list: presenting problem, history of it, examination findings, current drugs, allergies, previous treatment and outcomes, past medical history; not all items matter for every specialty [S] https://gpnotebook.com/pages/general-practice/referrals-specialist-letter-content
- SBAR (Situation, Background, Assessment, Recommendation) is suggested by Medical Protection for structuring a referral letter [S] https://www.medicalprotection.org/ireland/booklets/avoiding-problems-managing-the-risks-in-hospital-practice/recording-essential-information . No source tested SBAR against specialist preference or time saved.
- SOAP (Subjective, Objective, Assessment, Plan) is a clinician-authored note format; I found no source in this pass on SOAP for patient-authored briefs. `[U]`.
- IPS (International Patient Summary): mandatory sections are Allergies and Intolerances, Medication Summary, and Problems (with explicit "none known" / "not known" statements); Immunizations, Procedures and Medical Devices recommended; other sections omitted when empty [S] https://hl7.org/fhir/uv/ips/ipsStructure.html , https://hl7.org/fhir/uv/ips/StructureDefinition-IPSSectionsLM-definitions.html
- ABDM: records move as FHIR documents under the ABDM FHIR Implementation Guide; the consent request names purpose, time period and record types; the list of health-information types was not confirmed (search gave prescriptions and structured records only) [S] https://nrces.in/ndhm/fhir/r4/ , https://abdm.gov.in:8081/uploads/HIP_HIU_Guidelines_f85df336ec.pdf . Confirm the type list in the NRCES guide before mapping.

### 3.2 Does a pre-visit brief save consultation time? (honest answer: weak evidence)
- 1997 RCT of a pre-visit questionnaire: 30% more diagnoses discussed per visit, satisfaction tended lower; authors framed it as a trade-off, not a time saver [S] https://link.springer.com/article/10.1046/j.1525-1497.1997.07119.x
- 2022 single-case study of a tablet pre-consultation questionnaire for first-visit diabetes patients: may change how time is allocated; numbers not retrieved [S] https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9759614/
- AAFP practice commentary: experience says pre-visit planning reduces time, few studies measure it [S] https://www.aafp.org/pubs/fpm/issues/2015/1100/p34.html
- **Consequence:** we must not claim "saves consultation time" (positioning rule: no claim until measured). Claim only "the doctor can see the records, understood, before the visit". Possible honest pilot measure: doctor's own tap on whether the brief was useful.

### 3.3 What the brief should contain (recommendation, built on the sources above, to be validated with 3 to 5 doctors)
Keep to one screen or one page. Order (matches IPS-mandatory plus referral practice):
1. Why the patient wants a second opinion, in the patient's own words, one or two lines (the referral "reason"); and the question(s) they want answered (Rohini's personalised questions, top 3).
2. Current medicines as written in the records (name, dose, date of the record).
3. Allergies as the records state them; if none stated, say "none stated in the records" (IPS explicit-absence principle).
4. Conditions the records state (not inferred).
5. Results that need attention, with value and printed range, date.
6. Conflicts and gaps between records (dates, medicine lists), as a short list (this is Rohini's USP).
7. Records available (list of dates/types), one tap to open the originals.
Matches the repo's Confirmed Case File v0 (facts as the records state them, doctor taps Confirmed / Corrected / Not sure) company/engineering/confirmed-case-file.md. 

**Keep out:** any AI diagnosis, "possible conditions", ranked conditions, treatment or medicine advice, statements that a doctor was wrong, source links/chips (rule in positioning.md), long narrative, confidence scores, the number of AI perspectives. Cap lengths (the repo caps facts at 40 and results at 8).

### 3.4 Privacy and consent when a patient shares records with a chosen doctor (counsel to confirm everything here)
- DPDP Act 2023 principles listed by firm summaries: consent, purpose limitation (use only for the purpose consented), data minimisation (only necessary data), storage limitation [S] https://www.jsalaw.com/wp-content/uploads/2025/11/JSA-Prism-InfoTech-November-2025-DPDP-Rules.Final_.pdf , https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/
- DPDP Rules 2025 were notified in November 2025 (13 or 14 Nov per differing sources); consent-manager provisions effective immediately; main fiduciary duties phase in over 18 months, to about 13 May 2027 [S] same sources. One report mentions exemptions for health and education sectors; **I could not confirm what they cover** (counsel).
- Design consequences (our proposal, not legal advice): (a) the share screen shows exactly what is sent (brief, and which records), to whom (named doctor or clinic), for what (a second-opinion review before a visit); (b) the patient chooses the records, nothing is pre-ticked beyond the brief; (c) expiry and revoke (already built: up to 60 days, revocable); (d) the doctor/clinic gets nothing else (no contact list, no family profiles); (e) consent is recorded with timestamp and wording version; (f) no use of the shared case for the clinic's marketing; (g) delete-my-data stays.
- Telemedicine guidelines (2020): consent is implied when the patient initiates the consultation, explicit when a doctor or health worker initiates it; identity and age verification; minors need an accompanying adult; the practitioner gives a receipt for fees [S] https://www.psalegal.com/?p=9969 , https://pmc.ncbi.nlm.nih.gov/articles/PMC7736743 . Rohini is not a teleconsultation service; counsel should confirm that a case-sharing and appointment-request flow stays outside it.

## 4. Part D. Click-budget benchmarks

Honest status: **no source gave a measured tap count for any healthcare app.** Published statements are qualitative ("count the clicks from homepage to confirmed appointment", every screen is an exit point) [V][S] https://www.zocdoc.com/resources/blog/article/high-converting-healthcare-booking-experience-looks-like/ . Estimates from the described flows (all `[U]`):

| Product | Patient: result to confirmed (est.) | Basis | Doctor: notification to approved (est.) |
| --- | --- | --- | --- |
| 1mg symptom consult | about 1 step plus payment | "select a symptom to book in 1 step" [V][S] | n/a (chat) |
| Zocdoc | about 3 to 4 taps (pick time, sign in or continue, confirm) plus insurance step | instant book | already booked; open Inbox item, confirm within 24 h: about 2 taps `[U]` |
| Doctolib | about 3 to 5 taps (time, reason, sign in, confirm) | `[U]` | not required (agenda is live) |
| Practo / Apollo | slot, then pay, then confirm: about 4 to 6 taps incl. payment | Apollo's FAQ: doctor, slot, pay [S] | clinic side not described |
| NHS App GP | search slots, pick, confirm: about 3 to 4 `[U]` | | |
Treat these as a hypothesis table. A real benchmark needs a hands-on walkthrough with a screen recording of each (not done).

## 5. Part E. Indian context

- **Language.** Hindi and Hinglish already in Rohini. Eka publishes Hindi pages (eka.care/hi/...) [S]; whether Practo/Apollo support Hindi in the app: not verified. Consent text, error text, reminder text must exist in Hindi; Hindi SMS is Unicode and costs about double per message (repo note, engineering/reminder-channel.md).
- **Low connectivity.** One feasibility study in rural Maharashtra: 36 of 400 patients had network problems and were consulted by phone/WhatsApp instead [S] https://pmc.ncbi.nlm.nih.gov/articles/PMC12034945 (search summary; confirm which paper). Design: small screens, no video, upload of pictures in the background with retry, request saved locally and sent when online `[U]`.
- **WhatsApp habit.** Indian clinics and patients commonly share reports and prescriptions by WhatsApp (Eka, Drlogy, Docplanner all advertise WhatsApp channels `[V]`); I found no measurement of how often. We do not use WhatsApp: the doctor-facing replacement is the no-login Doctor Share Link and in-app/SMS notice. Risk to note: a doctor may ask the patient to "send it on WhatsApp"; the brief must be easy to forward as a link, which is already the share link.
- **UPI and payments.** Rohini takes no consultation fee, so no UPI flow. Competitors tie confirmation to payment and refunds, the top complaint class (section 1). Do not add a payment or deposit step.
- **NMC and fee-splitting.** The 2023 NMC conduct regulations, as reported, ban fee splitting/commissions and use of online forums or agents to procure patients; they were put in abeyance on 23 Aug 2023 with the 2002 regulations applied meanwhile; current status not checked [S] https://medicaldialogues.in/news/health/doctors/nmc-orders-crackdown-on-referral-fee-commissions-and-online-procurement-of-patients-94297 , https://medicaldialogues.in/health-news/nmc/attn-doctors-using-online-forums-agents-to-procure-patients-can-lead-to-3-months-suspension-115744 . Counsel to confirm. This supports our flat-fee, no-commission, no-per-booking rule; Zocdoc's per-new-patient booking fee and Practo's paid-visibility models are the shape to avoid.
- **ABDM scan-and-share / ABHA token flow.** The patient scans the hospital's QR code with an ABDM-compliant app (or picks one from a list after scanning), shares the ABHA profile, gets a token, and collects the OP slip against it; the hospital receives basic demographics (name, age, gender, ABHA number) into its HMIS; ministry says queue time fell from 30-40 to 5-10 minutes (ministry figure, not independent); over 4 crore registrations; hospitals enrol via the ABDM facility portal [S] https://abdm.gov.in/strapicms/uploads/ABDM_STANDEE_24aabea939.pdf , https://abdm.gov.in/strapicms/uploads/ABDM_Scan_and_Share_Onboarding_Manual_18_01_2023_1_0600fe7747.pdf , https://mohfw.gov.in/press-info/7476
  - What it is: a **registration/token** flow at a facility that is ABDM-enrolled, not a general appointment-booking standard. It shares demographics, not records; record sharing is a separate consent-artefact flow (HIU requests; patient approves; purpose, period, record types) [S] https://kiranma72.github.io/abdm-docs/3-milestone2/understanding-consents .
  - What it would involve for Rohini: becoming an ABDM-integrated app (HIU/PHR role), sandbox testing, certification, and counsel review. High effort; **not recommended for the first build**. Meanwhile: a clinic's existing scan-and-share QR is separate from ours; do not duplicate it. Possible later: accept an ABHA number as an optional identifier. `[U]` on effort and timeline.

## 6. Part F. Comparison and recommended Rohini flow

### 6.1 Comparison table

| | Practo | Eka Care | Apollo 24\|7 | Zocdoc | Doctolib | NHS App | Rohini (recommended) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Model | instant, prepaid or cashless | instant (sample page) | prepaid instant | instant, practice checks after | instant, agenda live | slots released by surgery | **request, doctor approves, pending state** |
| Money in flow | yes (fee, no-show fee, refunds) | unverified | yes | per-booking fee paid by practice | monthly subscription | none | **none** |
| Consent shown | unverified | unverified | terms | not found | not found | NHS app terms | **one line at send: what, to whom, for what, expiry** |
| Reminders | yes | unverified | text follow-up | from 1 week before, SMS confirm | 48 h / day before | add to calendar | **one evening-before notice, in app or SMS, no WhatsApp** |
| Reschedule | by availability | unverified | up to 3 free | self-service | unverified | cancel and rebook | **doctor proposes another time; patient taps accept** |
| Waitlist | not found | not found | not found | practice-side | on some slots | e-Referral list | **none at launch** |
| No-show handling | fee, refund check | unverified | unverified | fee/policy text | clinic rules | surgery blocks late cancel | **none: no fee, no penalty; patient can cancel in one tap** |
| Top complaint themes | doctor unavailable, refunds | n/a | late doctor, refunds | unverified | scarce slots | unverified | to avoid: broken promise, refund |

### 6.2 Recommended Rohini flow (design targets; tap counts are counted by design, not measured in use)

**Patient: from a doctor's card to a sent request = 3 taps.**
1. On the result (doctor/clinic card from "doctors and hospitals near you" or the clinic's QR page), tap **Ask for a visit**.
2. Bottom sheet: choose a preferred day part from 3 chips (for example "Today / Tomorrow / This week" and "Morning / Evening"), or accept the pre-selected earliest the clinic allows. The sheet shows, in two lines, what will be sent ("Your Rohini report brief and the records you tick") and who sees it ("Only this clinic, for 30 days. You can stop it any time."). Tap a chip (**tap 2**; zero if the default is kept).
3. Tap **Send request** (**tap 3**). Consent is the sentence above the button, in English or Hindi; the button label names the action; no checkbox wall, no sign-in step for an existing user.
After send: a "Waiting for the clinic" state (pending); one tap **Cancel request**; when approved: date and time, address, "Add to calendar" (NHS pattern), the evening-before notice. Patient fields beyond the existing profile: none (name, phone already known; reason line pre-filled from the report). No payment. If the clinic proposes another time, a card with **Accept** / **Decline** (1 tap).
Minimum if the case is sent without choosing a time: 2 taps (Ask for a visit, Send).

**Doctor/clinic: from notification to approved = 2 taps.**
1. Tap the notification (in-app push; optional SMS) which opens the request card directly: patient first name and age, requested time, the one-screen brief (section 3.3), and the three Confirmed / Corrected / Not sure facts action already built.
2. Tap **Approve** (the pre-filled requested time is used; **tap 2**). Optional: **Suggest another time** (2 more taps: pick a time chip, send) or **Decline** with no reason required.
Front desk members see the same card and may approve. Today list updates. Reminder goes out the evening before.

**Counts to hold ourselves to:** patient 3 taps (2 minimum); doctor 2 taps (1 if the clinic turns on auto-accept within its own limits, an optional setting; the brief still waits for the doctor).

### 6.3 Must-have, nice-to-have, avoid

**Must-have**
- Request with a clear pending state and a one-tap cancel (NHS pending pattern).
- One-line consent at send: what, to whom, what for, how long; recorded; revocable (already built for share link).
- Brief limited to facts the records state; no AI diagnosis; no source links.
- Doctor approve in 2 taps on a phone; propose-another-time; decline without reason.
- Today list with brief-ready status; clinic open hours, daily cap and closed days.
- One evening-before reminder, in app by default, SMS optional; Hindi and English wording.
- Aggregates only for partner dashboards (no patient identity).
- "Add to calendar" on approval.

**Nice-to-have**
- Walk-in / no-appointment brief flow (share link) shown alongside the Today list.
- Doctor-set visit reasons (2 to 3 types, for example "second opinion on a report").
- A second front-desk role with inbox-only rights.
- Auto-accept inside the clinic's own caps.
- Saved retry for flaky connections.
- Doctor "was this brief useful" one-tap, to measure value honestly.
- Optional ABHA number field (later, with counsel).

**Avoid**
- Payments, deposits, no-show fees, refunds, UPI collect.
- Paid ranking, "sponsored" slots, per-booking fees, lead fees, referral commissions.
- WhatsApp as a channel.
- Waitlist and auto-reallocation at launch.
- Long intake forms (Zocdoc-style insurance cards and multi-screen intake).
- Ratings and review scores on doctors (invites the "paid visibility" problem and NMC solicitation concerns; counsel).
- Any claim of saved time, accuracy or lower no-shows until measured.

### 6.4 Features that look attractive but conflict with our rules
| Feature seen in market | Why it conflicts |
| --- | --- |
| New-patient or per-booking fee (Zocdoc) | per-booking fee; commission-like; NMC fee-splitting concern |
| Paid listing boost, featured doctors | paid ranking; our hospital-tier ranking is a bundled perk, counsel to confirm wording even so |
| Prepay to confirm, no-show fee (Practo, Apollo) | takes consultation money; refund complaints; telemedicine/fee-splitting cautions |
| WhatsApp reminders and bookings (Eka, Drlogy, Docplanner) | founder decision: out of scope |
| "Instant confirm" of a slot we do not control | broken-promise complaints; the doctor decides |
| AI symptom triage or "likely condition" at booking (symptom-driven consults like 1mg) | AI doctor / diagnosis; forbidden |
| Doctor reviews and star ratings | solicitation, defamation and paid-review risks; counsel |
| Marketing campaigns to patients from clinic data (Docplanner "campaigns") | purpose limitation; DPDP |
| Sharing patient contact lists to clinics for outreach | minimisation; purpose limitation |
| Auto-sharing records to ABDM without per-share consent | consent artefact rules |
| "Reduces no-shows by X%" or "saves Y minutes" copy | unmeasured claims |

## 7. Top 10 findings
1. No competitor source gives a measured tap count; benchmarks in section 4 are estimates. A hands-on walkthrough is needed before we cite any.
2. The biggest Indian complaint class is the broken promise plus money: doctor unavailable, late, or not joining, then slow refunds (Practo, Apollo, Lybrate) `[R]`. A no-payment request flow avoids the refund half entirely.
3. Rohini's model should be request-and-approve with a visible pending state, not instant confirm.
4. Zocdoc books instantly then lets the practice check within 24 hours; it also charges per new-patient booking: useful workflow idea, forbidden fee model.
5. athenaOne's "intake done, ready for provider" status is the model for Rohini's Today list: show "brief ready".
6. Specialists want a one-page structured referral: reason, investigations done, outcome sought, medicines, allergies, results; IPS makes allergies, medications and problems mandatory with explicit "none known".
7. Evidence that pre-visit information saves consultation time is weak and mixed (a 1997 RCT found more topics discussed, not less time). We must not claim time savings.
8. Reminders work (about 25% relative fewer no-shows in a 26-study meta-analysis), wording matters more than timing; one evening-before message is enough.
9. ABDM scan-and-share is a facility registration/token flow sharing demographics; integrating as an ABDM app is heavy and not needed now.
10. DPDP purpose limitation and minimisation fit a short share screen (what, to whom, why, how long); the Rules phase in to about May 2027; the health-data exemption detail is unconfirmed (counsel).

## 8. Open questions for founder and counsel
- Is "ask for a visit" a booking service that triggers NMC or telemedicine concerns? Counsel.
- Does a subscription-ranked "hospital tier first in nearby care" survive the paid-ranking rule? Counsel (already flagged in positioning.md item 7).
- Which three clinics/doctors will walk through the 3-tap and 2-tap flows before we build further?
- Is SMS in scope for the clinic-side notice or in-app only? (engineering/reminder-channel.md holds the SMS decision.)

## 9. Sources I could not open or that returned nothing
- WebFetch failed for www.zocdoc.com and www.practo.com (host not allowed in this session). Not opened directly: every URL in this file, including zocdoc.com help pages, practo.com/company/payment-faq and pns-policy, apollo247.com/faq, nhs.uk help pages, hl7.org IPS pages, abdm.gov.in PDFs, pib.gov.in, jsalaw.com, scconline.com, medicaldialogues.in, nmc.org.in (search said the NMC page returned only navigation text). All claims rest on search summaries.
- No official source found for: Mfine; Cure.fit/Tata Health booking steps; Eka Care in-app booking steps and consent; Practo/Doctolib/Docplanner patient screen flows, consent text and tap counts; Doctolib cancellation and ID verification rules; Doctolib, Practo Ray and Healthray staff-role permissions; Hindi support in Practo/Apollo apps; how often Indian patients share records on WhatsApp; ABDM list of health-information types (current); content of the DPDP health-data exemption; whether NMC 2023 regulations were reinstated; Calendly (no source retrieved); Baymard benchmarks; any measured tap count.
- Next step to close the gaps: allow zocdoc.com, practo.com, doctolib.* , nhs.uk, abdm.gov.in in the session network settings, then fetch and verify the key quotes; and run a recorded hands-on walkthrough of Practo, Eka Care, Apollo 24|7 and Zocdoc.
