# Rohini AI: brief for counsel (facts and questions)

**This is a brief of facts and questions. It is NOT legal advice.** It was prepared by the compliance-trust bot from the
repository (as of 2026-11-23). Every statement about law below is a pointer taken from secondary web sources and is to be
treated as "counsel to confirm" against the official text. Where a source could not be opened or sources disagreed, it is
marked **[UNVERIFIED]**. Nothing here has been sent to anyone. Companion files: `documents-to-send-counsel.md`,
`counsel-selection.md`, `claims-audit.md`. Older, shorter list: `docs/legal/lawyer-brief.md` (superseded by this file).

Facts marked **[FOUNDER TO CONFIRM]** are things the repo does not settle.

---

## 1. Who we are

* Brand: Rohini AI (Android app id `ai.rohini.app`). Owner and founder: Akshat Gupta.
* Entity: Udyam-registered, number UDYAM-MP-23-0323710, registered 2026-11-18 (`company/README.md`). The founder is based in Indore,
  Madhya Pradesh. **[FOUNDER TO CONFIRM]** the legal form (sole proprietorship, or other). A Udyam certificate is an MSME
  registration, not itself a company form; counsel to advise on the right vehicle before any contract is signed.
* **Inconsistency to resolve:** the draft privacy policy (`docs/legal/privacy-policy.md:9,96`) gives the address as "Whitefield,
  Bengaluru, Karnataka". The Udyam number and the founder's location are Madhya Pradesh. The policy must name the right
  entity and address.
* Stage: pre-launch, no revenue, no real users. Run by the founder with a team of AI "bots" under a CEO bot; every outward action
  (email, publishing, spending, contacting doctors/lawyers/regulators, signing) needs the founder's approval
  (`company/README.md`).
* Public handles: X `@therohiniai`, Instagram `@ai.rohinicorp` (a new account; the earlier one was permanently disabled by Meta on
  2026-11-18), mailbox `ai.rohinicorp@gmail.com`.
* Legacy names still in code and variables: AdvisorAI, SevoAI, "Agent Jenny" (for example `AGENT_JENNY_API_URL`). Relevant to the
  trademark question.

## 2. What the product does, and explicitly does not do

**Does.** A person uploads their own medical records (PDF or photo: lab reports, prescriptions, scans, discharge papers). The
software extracts text, removes names and contact details, and sends text segments to an AI model provider. 51 AI "specialist
perspectives" plus an AI synthesis step (internally called the "Interim Doctor") produce a plain-language summary, what is
unclear or missing, lists of possible conditions "to discuss with your doctor", warning signs, and about ten questions to ask the
person's doctor. A chat lets the person ask follow-up questions about their own case. Reports can be saved as PDF. Reports and
questions are in English and Hindi. Pipeline: `docs/ai-architecture.md`.

**Does not (the stated position, repeated in the app, listing and policy).** It is not a doctor; it does not diagnose, prescribe,
or tell anyone to start, stop or change a medicine, or say a doctor is right or wrong. It is not an emergency service
(112/108 shown). Code-level guards decline diagnosis and medicine-change requests in chat and lint reports for directive
language (`docs/security.md`, `docs/family-and-chat.md`). **Not proven:** no clinician has validated any output; accuracy has not
been measured on real cases; the guards have been tested only with a fake or synthetic model.

**Tension counsel should see.** The report contains "possible conditions", "tests the AI raised" and "who to see"
(`backend/app/casemodel/conditions.py`, `advice.py`). The founder's position is that this is preparation, not diagnosis. Whether
that holds in law is Question 2.1.

**Other features.**
* **Credits ("reports").** 1 free report per account; one-time plans ₹99 (1), ₹499 (3), ₹1,399 (10), GST-inclusive, rupees only
  (`docs/credits.md`). Website via Razorpay and Android via Google Play Billing are built but **switched off**; the website host
  no longer exists, and release 1 of the Android app shows no prices.
* **Family profiles.** One account holds the owner plus up to 4 other people ("Papa", a child). Adding someone else needs a ticked
  consent ("I have this person's permission", or "I am their parent or guardian"); wording version and time are stored
  (`docs/family-and-chat.md`). Names and relations never reach the AI; the pipeline learns only a yes/no "for someone else".
  Children's records are possible via a guardian although the app is rated 18+.
* **Clinic tool.** A clinic, hospital, lab or doctor applies in the app; the founder phones them and checks a registration number;
  it gets a 30-day free trial, then a placeholder ₹1,999/month flat fee (not decided). A clinic gets a code and QR sign,
  a schedule, "Today" list, appointment reminders, and an inbox. A patient can send a finished case to a clinic through a share
  link only the clinic's inbox can open (`docs/launch/clinic-onboarding.md`, `docs/adr/0005`). Patients see a "Nearby" list of
  clinics the founder has verified. Push notices carry no health detail.
* **Doctor-reviewer program (planned, nothing started).** 3 to 8 registered doctors paid a fixed fee to review reports built from
  fictional cases and approve registry items; no endorsement, no real data. A later paid "Doctor check" (a registered doctor
  reviews a high-risk result) is a product idea only (`company/doctor-validation/`, `docs/strategy/product-direction.md`).
* **Planned marketing.** B2B-first: founder-led Indore clinic outreach (QR signs, flat subscription), X posts in English and
  Hindi, no patient marketing until the gates close; later a Play listing and Hindi explainers. Rules:
  `company/playbooks/marketing-guardrails.md`. Possible later link to ABDM/ABHA is only an idea.

## 3. Data flows

| Data | Where it goes | Provider and region (as the repo states) |
| --- | --- | --- |
| Email, sign-in (Google or email code), chosen display name | Supabase Auth | Supabase, Tokyo, Japan (policy line 44; earlier audit said "regions unknown"). **[FOUNDER TO CONFIRM]** |
| Uploaded PDFs/photos | Supabase Storage, private bucket, short-lived signed links | same |
| Cases, extracted text and facts, reports, chat, question lists, profile (age, sex, pregnancy), family people | Supabase Postgres (row-level security by owner) | same |
| Request processing, transient text, logs (codes and counts only) | Render backend | Render, Singapore (policy line 45) |
| Orchestration of analysis steps | n8n Cloud (signed calls; says it holds no documents or provider key) | **region and what content passes: unverified** |
| Extracted text segments from PDFs and typed text (names and contact details are stripped by a server-side step first; its coverage is unmeasured and it is not a guarantee). **Photos are NOT OCR'd and NOT scrubbed: they are sent to the vision model as images (`extractor=image-no-ocr`), which the code allows only while the deployment is synthetic-only (`images_need_synthetic_data`). CORRECTED 2026-11-26: an earlier version of this brief wrongly said images are OCR'd locally and raw files are not sent.** Originals and unredacted text are also stored in our own database/storage. | AI model provider | OpenAI (GPT-6 Luna, Responses or Chat API, `store:false`) is the intended provider; Google Gemini (free tier) has also been used for synthetic tests. `render.yaml` names OpenAI, `docs/provider-integration.md` says it names Gemini: **which is live is unverified**. Country and retention terms: unverified. Owner says Zero Data Retention (ZDR) is enabled; no evidence is held (`docs/production-readiness/16-openai-zdr-evidence-record.md`). Gemini free tier may be used by Google to improve products, so synthetic only. |
| Push token (Android, opt-in) | Supabase; sent via Firebase Cloud Messaging (Google). Notice text has no health detail. | Not yet mentioned in the draft privacy policy; Data Safety sheet currently says Device IDs not collected (`docs/launch/play-data-safety.md:14-24`) |
| Payments: Razorpay (website) or Google Play Billing (Android) | Razorpay/Google hold card data; we store order ids, amounts, hashed purchase tokens | **Off today.** Not in the draft policy |
| Case sent to a clinic | `case_share_links` row; clinic inbox | Not in the draft policy |
| Android crash data | Google Play Android vitals only; no analytics SDK | per policy |
| Source code, build, CI | GitHub (private repo), Netlify was the old website host (now unused) | n/a |

Retention (`docs/account-deletion-plan.md`): data kept while the account exists; per-case delete and whole-account delete in the
app; on account deletion files, cases, reports, chat, ledger are removed; paid-order rows are kept without the owner id; one
audit entry (no actor, hashed id) is written; older audit rows keep an actor id and codes; backups "about 30 days"
**[UNVERIFIED]**. The account-deletion SQL has **not been run** against a database. No data export, no correction flow, no consent
withdrawal, no grievance workflow, no guardian flow, no privacy-request log (`docs/production-readiness/15`).

## 4. Current status

* **Synthetic data only.** `ADVISORAI_DATA_MODE=synthetic_only`; the server refuses to start in real-data mode unless every gate
  in `registry/release_gates.yaml` is `PASS_WITH_EVIDENCE` and the owner approves. The database has an `is_synthetic` check.
  No real person's record is stored. Android release 1 is not yet public; a closed test with 12+ testers using fictional data is
  the next step.
* **Gates** (`registry/release_gates.yaml`, last reviewed 2026-10-10; owner approval false). Passed with evidence: repository private,
  preview front-end guard, server-side gate enforcement, content-security policy. **Open and needing counsel or a legal-adjacent
  decision:** `legal_regulatory_review` (counsel), `consent_and_notice` (counsel), `hosting_subprocessor_terms` (owner + counsel),
  `retention_deletion_backup` (owner + counsel), `openai_zdr_approved` and `provider_endpoints_eligible` (evidence from the provider),
  `data_rights_workflows` (product, needs counsel's text). **Open, not legal:** `clinical_validation`,
  `registered_clinician_oversight`, `modality_validation`, `independent_security_test`, `dependency_secret_scans`,
  `sensitive_log_review_hosting`, `incident_backup_rollback_rehearsed`, `preview_backend_isolation` (blocked), `provider_limits_verified`
  (blocked).
* Hosting is on free tiers (Render free, Supabase free); real data needs paid plans and agreements.
* Drafts needing review: `docs/legal/privacy-policy.md` and `docs/legal/account-deletion.md` (many `[LAWYER REVIEW]` / `[TO CONFIRM]`
  marks), the in-app Terms ("draft, not reviewed by counsel", `frontend/src/content/public-pages.ts:142`), the Play listing, Data Safety
  and content-rating sheets, and the reviewer agreement draft (`company/doctor-validation/reviewer-agreement-draft.md`).
* Marketing: nothing published beyond handles. A claims audit found text in the app that conflicts with our own guardrails
  (`claims-audit.md`), notably "51 specialist doctors review your case".

## 5. Regulatory pointers gathered (all counsel to confirm)

| Topic | What secondary sources say | Status |
| --- | --- | --- |
| DPDP Act 2023 and DPDP Rules 2025 | Rules notified mid-Nov 2025 (PIB and Deccan Herald say 14 Nov; several firms say 13 Nov). Board provisions immediate; consent-manager registration about Nov 2026; core fiduciary duties, rights, cross-border rule (Rule 15) and breach duties from about 13 or 14 May 2027. Section 43A IT Act and the SPDI Rules 2011 reportedly continue until then. Sec. 9 requires verifiable parental consent for under-18s and bars tracking/targeted ads to children; exemptions for some healthcare classes (Fourth Schedule). Sec. 16 is a "negative list" (transfers allowed unless a country is notified); reported no country restricted as of Aug 2026. | [UNVERIFIED]: official gazette text not opened; dates differ by a day between sources; whether the final Fourth Schedule exemption covers a patient-facing app is unknown. [PIB](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf), [Taxmann on SPDI vs DPDP](https://www.taxmann.com/post/blog/spdi-rules-vs-dpdp-act), [Taxmann on children](https://www.taxmann.com/post/blog/childrens-data-verifiable-parental-consent-dpdp), [Storyboard18 on health exemptions](https://www.storyboard18.com/digital/dpdp-rules-carve-out-key-exemptions-for-healthcare-providers-schools-and-childcare-services-processing-childrens-data-84208.htm), [KSK on cross-border](https://ksandk.com/data-protection-and-data-privacy/indias-new-cross-border-data-transfer-framework/) |
| CDSCO medical device software | Final guidance doc CDSCO/MD/GD/MDSW/01/2026 dated 21 Jul 2026 under the Medical Devices Rules 2017; intended use decides; general-wellness software excluded; commentators disagree on whether it is binding. | [UNVERIFIED]: official PDF not read in full; class rules not checked. [CDSCO PDF](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf), [Nishith Desai](https://www.nishithdesai.com/research-and-articles/hotline/pharma-healthcare-update/from-code-to-compliance-decoding-indias-medical-device-software-guidance-15623) |
| NMC conduct and advertising | 2023 conduct regulations placed in abeyance (Aug 2023); 2002 IMC regulations apply in the interim. Content of the 2002 advertising/endorsement rules not retrieved. | [UNVERIFIED]: no later notification checked on the NMC site. [Legality Simplified](https://legalitysimplified.com/?p=36875) |
| Telemedicine | Telemedicine Practice Guidelines (March 2020) are Appendix 5 to the 2002 regulations and address registered practitioners. AI-specific text not retrieved. | [UNVERIFIED]; a 2022 draft surfaced in earlier research, status unknown. [Guidelines PDF (mirror)](https://covid19dashboard.mohfw.gov.in/pdf/Telemedicine.pdf) |
| Advertising | Consumer Protection Act 2019 with the 2022 misleading-advertisement and endorsement guidelines; ASCI code and its celebrity/endorsement guidelines (doctors are in scope). Drugs and Magic Remedies Act also reported as relevant to health ads. | [UNVERIFIED]: clause numbers not checked. [CMS guide](https://cms.law/en/int/expert-guides/cms-expert-guide-to-advertising-of-medicines-and-medical-devices/india), [ASCI](https://www.ascionline.in/the-asci-code-guidelines/) |
| Google Play | Health apps declaration; non-device health apps must show a disclaimer that the app "is not a medical device and does not diagnose, treat, cure, or prevent" any condition; regulated devices need proof on request. | Policy text is EU-flavoured; India position not found. [Play Console help](https://support.google.com/googleplay/android-developer/answer/13996367) |
| GST / TDS | General GST service threshold reported as ₹20 lakh (₹10 lakh special-category states). TDS on professional fees (Income Tax s.194J, reported 10%, threshold reported ₹50,000 from 1 Apr 2025). | [UNVERIFIED]: Play/Razorpay invoicing roles not found; the Income-tax Act 2025 is reportedly in force from 1 Apr 2026 and section numbers may have changed (not checked). [ClearTax 194J](https://cleartax.in/s/section-194j) |
| Trademark | Software is usually Class 9, SaaS Class 42; health information Class 44 may apply; reported fee ₹4,500 per class e-filing for Udyam holders. | [UNVERIFIED]: commercial blogs only; IP India portal not checked. [Intepat](https://www.intepat.com/blog/trademark-registration-fees-india) |

## 6. Questions for counsel

Each question: **Why it matters** and **Unblocks** (repo gate or file). Please answer in writing where you can, and say where you
need facts we have not supplied.

### 6.1 DPDP Act 2023 and Rules
1. Which regime governs a pilot that starts before the main DPDP duties commence (about May 2027): Section 43A and the SPDI Rules
   2011, the DPDP Act, or both? Is health data under SPDI "sensitive personal data"? *Why:* decides what the privacy policy and
   consent must say now. *Unblocks:* `legal_regulatory_review`, `consent_and_notice`; `docs/legal/privacy-policy.md`.
2. Are we a data fiduciary for patients' records, and Supabase, Render, n8n and the AI provider our processors? Are clinics separate
   fiduciaries for cases a patient sends them, or are we a processor for the clinic when the clinic uses its inbox? *Why:* decides
   contracts, who answers rights requests, and the Play "shared vs processed" answer. *Unblocks:* `hosting_subprocessor_terms`;
   `docs/launch/play-data-safety.md`; clinic agreement.
3. Is the in-app tick-box plus the notice (sign-up consent, family-member permission) enough for health data? What must the notice
   contain, in English and Hindi, and in what form must consent be logged and withdrawn? Do we need a re-consent on notice change?
   *Why:* consent is the largest open build item. *Unblocks:* `consent_and_notice`, `data_rights_workflows`.
4. Which data-principal rights must we offer now and from May 2027 (access, correction, erasure, grievance, nomination), with what
   response times? Is our promised 7-day reply on deletion requests right? Is a Gmail address acceptable as grievance contact, and who
   is the named officer? *Unblocks:* `data_rights_workflows`; deletion page line 30; policy line 10, 77.
5. Breach notification: what must we do, to whom and by when (Board, affected persons, CERT-In)? Do we need a written incident plan
   before launch? *Unblocks:* `incident_backup_rollback_rehearsed`.
6. Are we likely to be a "significant data fiduciary" for health data at scale, and what then (audit, DPO, impact assessment)?
   *Unblocks:* planning only.
7. Is the purpose wording enough ("run your account, prepare your report, prevent misuse")? May we use de-identified or aggregate
   data to improve the product or run clinical validation, and with what consent? *Unblocks:* `consent_and_notice`.
8. Our "names and contact details are removed before text goes to the AI" claim: is it safe to say, given automatic redaction is
   imperfect? What wording? *Unblocks:* policy lines 48-49; `claims-audit.md`.
9. Children and family profiles (this is the core question here). The app is 18+ but a parent or guardian may add a child's
   records, and an adult may add a parent's. Under Sec. 9 and the Rules, what verifiable-consent mechanism is needed for a child's
   record, does the healthcare exemption help us (we are not a clinical establishment), is an adult's "I have their permission" tick
   enough for another adult, and should we remove child profiles until a mechanism exists? What do we say in Play Console
   (target audience, Families policy)? *Unblocks:* `consent_and_notice`; policy lines 85-88; `docs/launch/play-content-rating.md`.

### 6.2 CDSCO and medical-device software
10. Looking at the actual output (summary, "possible conditions", tests raised, warning signs, questions, second-opinion
    comparison), is Rohini AI "medical device software" under the Medical Devices Rules 2017 and the July 2026 guidance, or outside
    them as information/records software? Which features would change the answer (the "possible conditions" list, the "Interim
    Doctor" synthesis, a future "Doctor check")? Should we ask CDSCO for a written view, and who sends it? *Why:* the Play health
    declaration and every public claim depend on it. *Unblocks:* `legal_regulatory_review`; `docs/launch/play-content-rating.md:26-29`.
11. Is the statement "not approved as a medical device" (`public-pages.ts:99`) safe, or should we say nothing about device status
    until you opine? What exact words may go in the Play Health apps declaration and the store disclaimer?
12. If a feature must be dropped or reworded to stay out of scope, tell us which, since engineering can change it cheaply now.

### 6.3 NMC: doctor endorsement and advertising limits
13. What do the NMC rules in force (2002 regulations, status of the 2023 ones) allow doctors to do in relation to a commercial health
    product: reviewing, being named, being quoted, receiving fees? Does a paid review become an endorsement risk for the doctor
    or for us? *Unblocks:* `registered_clinician_oversight`; reviewer agreement clauses 4 and 7; `company/doctor-validation/README.md`.
14. Under what conditions, if any, may we later say a registered doctor reviewed the product or a report (a visible human review
    is the trust plan)? What consent and wording? What must we never say?
15. Doctors listed by clinics inside the app (name, code, QR sign): any limits on how we display or promote them? Any issue in
    sending "patients" to listed clinics (referral, advertising, fee-splitting under the ethics rules)?

### 6.4 Telemedicine guidelines
16. Confirm we are outside the Telemedicine Practice Guidelines because no consultation occurs through us. Does the clinic inbox
    (patient sends a case, doctor reads it) or appointment booking bring the clinic's use into telemedicine, and does that create
    any duty for us as the platform? What about a future paid "Doctor check"? *Unblocks:* `legal_regulatory_review`.
17. Is there any current rule on AI in clinical settings or on AI-generated health content that we have not found?

### 6.5 Consumer protection and advertising claims (ASCI)
18. Please review `claims-audit.md`, especially "51 specialist doctors review your case" (an AI process described as doctors),
    "Interim Doctor", "get a second opinion", "your information is safe", and "patients are only sent to real clinics". What
    wording is acceptable and what substantiation do you want held on file?
19. May we use "AI" and "specialist" for the 51 perspectives? May we mention the number 51?
20. Misleading-advertisement and endorsement rules for the X and Instagram accounts: any disclosure rules, and are founder-written
    "build in public" posts "advertisements"? Anything about influencers or testimonials we should write into policy now?
21. Which accuracy or "minutes saved" claims may we ever publish from our own evaluation, and with what method note?
22. Do the Drugs and Magic Remedies Act or other health-advertising laws touch an app that discusses conditions and medicines?

### 6.6 Payments, credits, refunds and GST
23. Are "reports" (credits) a prepaid instrument or just a service entitlement? Any RBI or payment-aggregator concern, given they
    are not money, not withdrawable, refunded as a returned report on failed analysis, and clawed back after a refund?
24. Wording for terms: refund policy for paid plans, failed analyses, and Play/Razorpay refunds; auto-return of a report;
    expiry (we have none). *Unblocks:* `docs/play-billing-plan.md:59`; Terms page.
25. GST: when must we register, what rate and place-of-supply apply to a digital report sold to individuals via Razorpay or Google
    Play, who issues the invoice for Play sales, and what do we say about "GST included"? Does a Udyam registration change anything?
26. Clinic subscription (₹1,999 placeholder): GST, invoicing, trial terms (once only), and whether any fee linked to patient volume
    would be improper (we have decided never to charge per patient or per referral).
27. Does selling health-related digital content in the Play store need any extra declaration in India?

### 6.7 Cross-border transfer to the AI provider and hosts
28. Data goes to Japan (Supabase) and Singapore (Render), and de-identified text to an AI provider whose country we have not
    confirmed. What does current law require for each hop now, and from May 2027 (Sec. 16 negative list, Rule 15)? What must the
    policy say? Any sectoral localisation rule for health data? *Unblocks:* `hosting_subprocessor_terms`, `openai_zdr_approved`;
    policy lines 53-54.
29. Is OpenAI's Zero Data Retention (ZDR) terms package, plus `store:false`, enough contractually for a processor relationship,
    or must we sign a data processing addendum? What evidence do you want in `evidence` for the gate?
    We will not use any provider that keeps or trains on data (Gemini free tier is synthetic only). Is it OK to name providers in
    the policy by category rather than by name?
30. Same questions for n8n Cloud (region and execution-data retention unverified) and Firebase Cloud Messaging.

### 6.8 Retention and deletion
31. How long must or may we keep paid-order rows after account deletion (we copy amount, ids, dates without the owner id), and under
    what law (tax, accounting)? Is "anonymised" accurate if provider order ids remain? *Unblocks:* `retention_deletion_backup`;
    `docs/account-deletion-plan.md:20`.
32. The append-only audit table keeps an actor id and codes (no content) for earlier actions after deletion. Acceptable, or must
    it be erased/pseudonymised? (`supabase/migrations/20261102000001_account_deletion.sql`.)
33. Backups (provider-managed, "about 30 days", unverified): how must we describe them, and is a backup lag acceptable after an
    erasure request? What inactivity period, if any, triggers deletion of an unused account?
34. Does the claim "Delete your account and your data at any time" in the listing need qualifying words?

### 6.9 Clinic agreement
35. Please draft a clinic agreement: 30-day trial, flat subscription, data roles (who is fiduciary for a shared case), clinic's duty
    to hold a valid registration and to handle inbox cases lawfully, no per-patient or referral fees, our right to hide or remove a
    listing, liability cap, how patient requests reach the clinic. *Unblocks:* `company/doctor-validation/legal-privacy-checklist.md`
    item 10; `company/playbooks/clinic-outreach.md`.
36. Our verification today is a phone call and a registration-number check; the app says clinics are "checked". What can we safely
    say and promise about that verification? Any duty if a listed clinic misbehaves?
37. Is the draft outreach line "your patients' data stays in the app" accurate and safe to send? (`clinic-outreach.md:15`)

### 6.10 Reviewer agreement and fees
38. Please finalise `reviewer-agreement-draft.md` (no real data, no doctor-patient relationship, no endorsement, independence,
    confidentiality, feedback rights, conflicts, DPDP handling of the reviewer's own data).
39. Is paying a registered doctor a fixed fee per review set permissible and tidy? TDS (Sec. 194J, or the new Act's equivalent),
    GST on the doctor's side, PAN and invoice requirements, and whether the doctor needs any permission from an employer or
    hospital. Should it be a contract for services with an individual or with the doctor's practice?
40. Which entity signs (the founder as proprietor, or the entity you advise)? Governing law and forum.
41. The agreement says the reviewer may rate "unsafe" without consequence and fee is not tied to the rating. Anything else needed to
    keep review independent so a later accuracy statement is defensible?

### 6.11 Liability, insurance and terms of use
42. Please draft Terms of Use (and replace the in-app draft) with the disclaimers, the limits on liability, the emergency wording,
    the family-member and guardian warranties, acceptable use, and governing law. What can and cannot be excluded for a health
    information service under Indian consumer law?
43. What insurance should exist before real data (professional indemnity, cyber), and does counsel recommend an entity change
    (for example a company) before real users, to protect the founder personally?
44. Product-liability or negligence exposure if a user relies on a report despite the disclaimers; any difference for reports
    shown to a clinic?
45. Who is responsible if a family member's record is added without permission?

### 6.12 Trademark "Rohini AI"
46. Please run a clearance search for "Rohini AI" (the word "Rohini" is a common name and place name; there are likely existing
    marks) in classes you advise (reported: 9, 42, 44) and tell us the risk of using the name, and of the legacy names.
47. Who should apply (founder or entity), on what basis (proposed-to-be-used), and do we need a domain and handle plan to match?
    We have no website yet and the X handle differs from the Instagram handle.

### 6.13 Process
48. What should we do before the closed test (fictional data, 12+ testers) and what can wait? Which of the items above are
    blocking for real data and which only for a public launch?
49. How would you like to work (fixed fee for a documents package, hourly for questions), and in what order should we ask?

## 7. What we hope to leave the first call with
A ranked list of the blocking items for the synthetic-only closed test and for the first real-data pilot, a fee estimate, and the
names of the documents you will draft first (privacy policy and consent text, terms, clinic agreement, reviewer agreement).
When counsel's written advice arrives it is filed in `company/legal/` and the matching rows in
`registry/release_gates.yaml` can only be changed by the founder with that document as `evidence`.
