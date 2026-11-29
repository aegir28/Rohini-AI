# 07 — One-page brief for a lawyer (draft, not legal advice)

**Product:** Rohini AI, an Android app for individuals in India. A person uploads their own medical documents
(reports, prescriptions, scans). The app extracts facts, builds a timeline, shows conflicts and missing information,
asks a few questions, and prepares questions to ask a qualified doctor. It states it is not a doctor, gives no
diagnosis, prescribes nothing and never tells anyone to start, stop or change a medicine. Languages: English, Hindi,
Hinglish. AI model: OpenAI API (US-hosted unless a region is chosen). Backend: Supabase and a Python service.
Status: test build on synthetic data only. No real user, no payments, no clinic or doctor features.

**Questions we need answered before any real user:**
1. **CDSCO / Medical Devices Rules 2017.** Under the CDSCO guidance on medical device software dated 21 July 2026
   (CDSCO/MD/GD/MDSW/01/2026; we have only read secondary summaries): is this app medical device software?
   Consider each feature separately: (a) extracting and organising records, (b) showing conflicts and gaps,
   (c) suggesting questions for a doctor, (d) "possibilities to discuss" (differential-style suggestions), (e) urgent-sign
   alerts. Which, if any, need a licence, and what class? Does the intended-purpose wording change the answer?
2. **Google Play.** Health apps declaration; if regulated as a device, proof of approval is required, otherwise the
   mandatory disclaimer ("not a medical device and does not diagnose, treat, cure, or prevent any medical condition").
   Can we truthfully use that disclaimer with feature (d) or (e)? Is feature (d) safer left off?
3. **DPDP Act 2023 and Rules 2025 (notified 13 Nov 2025, phased).** Consent and notice wording; purpose limitation;
   deletion on request and on withdrawal; breach notification duties and deadlines; children's data (family members'
   reports uploaded by a carer); data of a person other than the user (a parent's reports); cross-border transfer to an
   AI provider; retention periods; data-fiduciary duties; whether a consent manager is needed.
4. **Provider terms.** Does the OpenAI API (standard and "healthcare" configurations) terms allow health data from India?
   Retention, training use, sub-processors, data residency, a data processing agreement.
5. **Claims and wording.** Which marketing and in-app phrases are risky ("second opinion", "AI doctor", "Interim
   Doctor")? We use "Interim Doctor" only as an internal name; users see "preparation for your doctor".
6. **Liability and consumer law.** Terms of use, limits of liability, grievance officer, duty when an urgent sign is
   detected, record keeping.
7. **Doctor involvement.** Does clinician review of the emergency-sign list, urgent message and sample outputs change
   the regulatory position?

**What we have already decided:** "Possibilities to discuss" is OFF for users by default. The first test slice shows
facts, timeline, conflicts, gaps, questions. Urgent-sign messages are fixed approved text, doctor sign-off pending.
Synthetic data only is enforced in code. Delete-my-data is built and tested.

**Documents we can share:** `v2/docs/03-design-spec.md` (data and threat model), `v2/docs/05-api-contract.md`,
the release report (when finished). **Unknown to us:** the answers above; the CDSCO PDF text itself.
