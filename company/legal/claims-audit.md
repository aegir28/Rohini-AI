# Claims audit of public-facing text (2026-11-23)

Audited against `company/playbooks/marketing-guardrails.md`. Draft wording below is a suggestion for the founder and counsel
("counsel to confirm"); it is not legal advice and nothing has been changed in the files audited. Fixes to app text are code
changes on a feature branch and merging is red.

**Guardrail rules used:** G1 never call it a doctor, never say it diagnoses/prescribes/treats; G2 no "safe / accurate / validated"
until independently measured and published; G3 no user count, savings or accuracy number not measured; G4 no doctor, hospital or
association endorsement without written consent and counsel; G5 "synthetic-data test version" until the gates close; G6 not-a-doctor
disclaimer on health-adjacent posts, English and Hindi saying the same; G7 no fake engagement or health advice posts. Plus the
registry rules: any statement of legal or regulatory status needs counsel (G8, added by this audit); any statement about privacy
or security must be true and provable (G9).

Severity: **HIGH** fix before any public use, **MED** fix before public launch, **LOW** tidy.

## A. Summary

| # | Sev | Surface | Claim | Rule |
| --- | --- | --- | --- | --- |
| 1 | HIGH | In-app landing page | "51 specialist doctors review your case. One senior doctor brings it all together." | G1, G4, G9 |
| 2 | HIGH | Play listing | Invites users to add their own lab reports and prescriptions while real data is barred | G5 |
| 3 | HIGH | Play listing and policy | "only you can open your cases" and "private storage" vs clinic sharing and operator access | G9 |
| 4 | HIGH | Privacy policy | Omits clinic sharing, push (Firebase), payments, and the name/address conflict | G9 |
| 5 | HIGH | In-app report | "AI Interim Doctor" label | G1 |
| 6 | MED | Role text | "get a second opinion" | G1 |
| 7 | MED | Play declarations | "not a medical device" asserted to Google | G8 |
| 8 | MED | In-app pages | "not approved as a medical device" | G8 |
| 9 | MED | In-app, many | "safe" used for data and payments | G2, G9 |
| 10 | MED | Clinic text | "patients are only sent to real clinics" | G4, G9 |
| 11 | MED | Playbook script | "your patients' data stays in the app"; "fewer patients miss visits" | G3, G9 |
| 12 | MED | Play listing | "Faster reports" | G3 |
| 13 | MED | Deletion page and listing | "delete your data at any time", "reply within 7 days" | G9 |
| 14 | MED | In-app Terms | "dollars" but plans are rupees only; draft status | G9 |
| 15 | MED | Privacy policy | "names and contact details are removed" | G9 |
| 16 | LOW | README | "decision-support" and status paragraph | G8 |
| 17 | LOW | Urgent screen | Internal note shown to users | G9 |
| 18 | LOW | X bio and Instagram bio | Not in the repo: cannot audit | G1-G7 |

## B. Detail

### 1. Landing page: "51 specialist doctors review your case" (HIGH)
* `frontend/src/i18n/en.ts:921`; Hindi `frontend/src/i18n/hi.ts:924`; shown at `frontend/src/app/(landing)/page.tsx:73`;
  pinned by a test `frontend/src/__tests__/ui/landing.test.tsx:13`.
* Risk: describes AI processes as human doctors ("doctors", "one senior doctor"). Breaks G1 and G4, may be a misleading
  advertisement (consumer law and ASCI, counsel to confirm), and conflicts with `public-pages.ts:41` ("not reviewed by a registered
  medical practitioner unless a page says so").
* Safer: "51 AI specialist perspectives read your records. A separate AI step brings them together. No doctor has reviewed your
  report." Hindi: "51 AI विशेषज्ञ दृष्टिकोण आपके रिकॉर्ड पढ़ते हैं। एक अलग AI चरण उन्हें जोड़ता है। किसी डॉक्टर ने आपकी रिपोर्ट नहीं देखी है।"
  (the number 51 is a fact of the architecture, `docs/ai-architecture.md`; counsel to say whether to use it).

### 2. Play listing invites real records (HIGH)
* `docs/launch/play-store-listing.md:14-17` ("Add your lab reports, prescriptions and discharge papers as PDFs or photos"), `:28`
  ("Your first report is included"), `:35-37`. The privacy policy says the service is tested with fictional data only
  (`docs/legal/privacy-policy.md:56-60`) and `registry/release_gates.yaml` forbids real data.
* Risk: public text encourages the exact thing the gates forbid. G5.
* Safer first lines (English): "Test version. This version is for testing with sample, fictional records only. Please do not add
  real medical records." Hindi: "यह परीक्षण संस्करण है। कृपया केवल नमूना, काल्पनिक रिकॉर्ड जोड़ें; असली मेडिकल रिकॉर्ड न डालें।" Then describe what the
  app does in the conditional ("will help you...") until the gates close.

### 3. "only you can open your cases" and "private storage" (HIGH)
* `docs/launch/play-store-listing.md:36` and Hindi `:73`; policy `docs/legal/privacy-policy.md:43-44,70-71`; in-app
  `frontend/src/content/public-pages.ts:118`.
* Risk: a patient can send a case to a clinic (`docs/adr/0005-database-user-context.md:98`, `docs/hardening-and-progress.md:178`);
  the operator and the service role can technically reach data (`docs/production-readiness/02-data-providers-and-zdr.md` lists
  "operator access"); text goes to an AI provider. "Only you" is absolute and cannot be proven. G9.
* Safer: "Your records are kept in private storage and are not shown to other users. You choose whether to send a case to a clinic.
  Our service providers process your data as described in the Privacy Policy."

### 4. Privacy policy omissions and conflicts (HIGH)
* `docs/legal/privacy-policy.md:9,96`: address "Whitefield, Bengaluru" vs Udyam registration in Madhya Pradesh (founder in Indore).
* `:24-29`: says the app has no analytics or crash tool; push uses Firebase (`docs/push-notifications.md`, `docs/launch/play-data-safety.md:14-24`).
  Push token is not listed as collected.
* No mention of: sending a case to a clinic, clinic appointments and reminders, purchases (Razorpay, Google Play Billing, order
  records), the clinic's own application data (registration number, phone), family members' data and consent, the
  chat. n8n and AI provider country are `[TO CONFIRM]`.
* `docs/launch/play-data-safety.md:46` says no Financial info, "purchases are on the website", while billing code exists; the
  sheet's own note says to change when billing ships.
* Fix with counsel; every statement must match the code before publishing.

### 5. "AI Interim Doctor" (HIGH)
* `frontend/src/i18n/en.ts:633` ("Raised by the AI Interim Doctor ... It is not a diagnosis"), `:998` ("Interim Doctor compared with {n}
  specialist findings"); Hindi `hi.ts:636` ("AI अंतरिम डॉक्टर"), `:1001`; the report's `by` field "Interim Doctor (AI)" in
  `backend/app/orchestration/journey_perspectives.py:275,363,379`; internal prompts call it the Interim Doctor.
* Risk: the product name for an AI includes "Doctor". Even with "AI" and "not a diagnosis" beside it, it presents the software as a
  doctor. G1.
* Safer: "AI summary reviewer" / "AI synthesis step"; Hindi "AI सारांश समीक्षक". Internal prompt name can stay; user-facing label should change.

### 6. "get a second opinion" (MED)
* `frontend/src/i18n/role-text.ts:9` ("Understand reports, get a second opinion, find care near me."); labels `chat-text.ts:48`,
  `en.ts:35,381,736`; listing `docs/launch/play-store-listing.md:41` ("Second opinion buttons").
* Risk: "get a second opinion" implies the app gives one (a medical opinion). The feature compares a doctor's second opinion the
  user already has with the first. G1, and a telemedicine/device question (counsel).
* Safer: "Prepare for a second opinion" or "Compare what two doctors told you". Keep `en.ts:242` ("Saw another doctor? Add what they said")
  which is accurate.

### 7. "not a medical device" to Google (MED)
* `docs/launch/play-content-rating.md:26-29` ("it is not a medical device ... or monitor"; "[OWNER + counsel to confirm]"),
  `docs/app-release-checklist.md:27`.
* Risk: a legal status statement made to a platform and in the store disclaimer before counsel has opined (CDSCO guidance of
  21 Jul 2026 says intended use decides). G8. Play policy text requires a disclaimer for apps not regulated as devices; the wording
  should come from counsel.
* Safer: do not tick or submit the declaration until counsel confirms; propose disclaimer "Rohini AI is a preparation tool. It does
  not diagnose, treat, cure or prevent any medical condition."

### 8. "not approved as a medical device" (MED)
* `frontend/src/content/public-pages.ts:99`.
* Risk: sounds as if approval is expected or pending; also a status statement. Counsel to confirm. Safer: "This service has not been
  clinically validated. Rohini AI is a preparation tool, not a medical service."

### 9. "safe" used for data and money (MED)
* `frontend/src/i18n/app-text.ts:146` ("Your case is safe" / Hindi "सुरक्षित है"), `frontend/src/i18n/en.ts:12` ("Your information is safe"),
  `:307` ("Your case is safe"), `frontend/src/i18n/credits-play-text.ts:16` ("Your payment is safe").
* Risk: G2 uses "safe" for medical claims; these mean "not lost", but they read as a security guarantee for health data with no
  independent security test (`independent_security_test` NOT_TESTED). G9.
* Safer: "Your case is saved." "Your information is saved and we will be here when you are back." "Your payment is being confirmed."

### 10. "patients are only sent to real clinics" (MED)
* `frontend/src/i18n/appointments-text.ts:144-146` ("We check every application by phone before anything is listed, so patients are only sent
  to real clinics").
* Risk: a verification assurance and a referral claim; the check is a phone call and a registration-number lookup done by one person
  (`docs/launch/clinic-onboarding.md`). G4, G9, NMC advertising questions.
* Safer: "We check each application by phone and against the clinic's registration number before it is listed. This is not an endorsement
  or a guarantee of care." Counsel to confirm.

### 11. Outreach script (MED)
* `company/playbooks/clinic-outreach.md:14-16`: "fewer patients miss visits" (an outcome claim, unmeasured, G3); "your patients' data
  stays in the app" (not provable: data goes to hosts and an AI provider; G9).
* Safer: "It gives your clinic a simple daily schedule with appointment reminders. We are testing it with fictional data for now." Drop the
  data line until counsel approves wording.
* Also `company/doctor-validation/outreach-draft.md:8-9`: "the doctor always decides" is fine; lines 12-13 "we will not use your name publicly without
  your separate written consent" is the right promise; keep it.

### 12. "Faster reports" (MED)
* `docs/launch/play-store-listing.md:41` and Hindi `:78`. Comparative performance claim with no published measurement. G3.
* Safer: "Performance improvements and bug fixes." (If speed is measured later, state method and sample.)

### 13. Deletion promises (MED)
* Listing `docs/launch/play-store-listing.md:26`, Hindi `:63`: "Delete your account and your data from Settings at any time".
  Deletion page `docs/legal/account-deletion.md:14-18` vs `:20-25` (kept orders, audit rows, backups about 30 days, unverified).
  `:29-30`: "We will reply within 7 days" (policy period unconfirmed, counsel to confirm). The deletion SQL has not been run
  against a database (`docs/account-deletion-plan.md:59`). G9.
* Safer for the listing: "Delete your account and your records from Settings. Some limited records may be kept as described in the Privacy Policy."
  Do not publish the page until the migration is applied and tested.

### 14. In-app Terms (MED)
* `frontend/src/content/public-pages.ts:155` says plans are bought "in rupees or dollars"; `docs/credits.md:10` says rupees only and the
  website does not exist. `:142` says terms are an unreviewed draft. `:151` "A way to add more is coming soon" is fine.
* Safer: remove "or dollars"; replace the whole terms page with counsel's text before launch.

### 15. De-identification claim (MED)
* `docs/legal/privacy-policy.md:48-49`; `frontend/src/content/public-pages.ts:119`: "names and contact details are removed" before AI.
* Risk: automatic removal cannot be guaranteed; free-text notes and OCR errors can leave names. G9.
* Safer: "We try to remove names and contact details before text is sent. This may not catch everything, so please do not type
  names or phone numbers into notes."

### 16. README (LOW)
* `README.md:5-6` "decision-support and second-opinion preparation platform ... every important claim is checked against evidence";
  `README.md:13-18` still says there is no AI. The repo is private (`repository_private` PASS), so exposure is low, but "decision-support"
  is a regulator trigger word (counsel). Safer: "preparation platform"; update status.

### 17. Internal note shown in the app (LOW)
* `frontend/src/i18n/en.ts:151` (shown by `frontend/src/components/case/urgent-care-screen.tsx:43`): "this emergency wording must be reviewed by a
  clinician before any real-user launch." Honest, but a developer note on a safety screen. Move to an internal comment; show only the
  emergency instruction.

### 18. X bio, pinned posts, Instagram bio (not auditable)
* No text for the X bio (`@therohiniai`), Instagram bio (`@ai.rohinicorp`) or posts exists in the repo; `company/content-calendar.md` has not
  been delivered. Founder: paste the live bio text here and the audit will be completed. Meanwhile, bios must not use: "AI doctor", "diagnose",
  "accurate", "trusted by", any user number, "doctor-approved", or health tips.
* **Draft bio for founder approval (not published):** "Prepare questions for your doctor from your own reports. Not a doctor;
  no diagnosis or treatment advice. Test version, sample data only." (about 135 characters by a rough count; X's bio limit is 160,
  not verified here.)
* Same facts in Hindi, saying the same thing (G6).

## C. Statements that pass (keep)
* "Know what to ask before your second opinion", "Prepares your questions for your doctor" (guardrail "may say").
* `frontend/src/i18n/app-text.ts:109`, `en.ts:8-9`, `credits-text.ts:55`, listing `:30-33` disclaimers, emergency lines (112/108, local number).
  Keep the Hindi emergency wording consistent with English (`docs/launch/disclaimer-check.md` gap list).
* `frontend/src/content/public-pages.ts:40-41,82,99` ("not a doctor", "reviewed by AI, not a registered medical practitioner") with the change in 8.
* Credits copy: no accuracy, speed or diagnosis promise (`docs/credits.md:52-53`).

## D. Process to adopt
1. Guardrail G8 and G9 added to the checklist above; founder to confirm adding them to `marketing-guardrails.md`.
2. Add a test that fails if user-facing strings contain "doctors review", "Interim Doctor", "accurate", "safe" (health context).
3. Re-audit after each text change; counsel signs off wording before any publication.
