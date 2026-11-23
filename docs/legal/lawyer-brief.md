# Rohini AI: questions for the lawyer

App: Rohini AI (Android, `ai.rohini.app`). Owner: Akshat Gupta, Whitefield, Bengaluru, Karnataka. Contact: ai.rohinicorp@gmail.com.
What it does: a person uploads their own medical records; AI prepares a plain-language summary and questions to ask a doctor.
It does not diagnose, prescribe or treat. Currently tested with fictional data only.

Files to review: `docs/legal/privacy-policy.md`, `docs/legal/terms-of-use.md`, `docs/legal/account-deletion.md` (final text dated 23 Nov 2026, published by the owner; this is a review of text already in use, not a draft).

Data: email, name, uploaded documents and photos, notes, AI reports, chat, credit records.
Hosting: database and files in Supabase (Tokyo, Japan); server on Render (Singapore). AI provider: see policy (to confirm).

## Please advise on

1. **Cross-border transfer.** Data is stored and processed in Japan and Singapore. Is this acceptable under the Digital
   Personal Data Protection Act, 2023 and its Rules, and what must the policy say?
2. **Rights and grievance process.** Correct wording for access, correction, erasure and complaints, and the legally
   required reply times. We currently promise a reply to deletion requests within 7 days.
3. **Consent and notice.** Is the in-app notice and consent flow enough for health data? Records of family members and
   children may be added by a parent or guardian.
4. **Real patient data.** What must the public wording say while the app is synthetic-data-only, and what conditions must be
   met before real records are allowed (AI provider zero-retention, etc.)?
5. **Children / audience.** We answer "18+" in Play Console. Is the wording about guardians adding a child's records right?
6. **Retention of anonymous records.** We keep anonymised credit/payment records and an audit entry after account deletion.
   Is this lawful, for how long, and how should it be worded? Also GST/invoicing and refund wording for paid report plans.
7. **Health-app status.** Does the app need any medical-device or health-regulator status in India? Is our
   "not a doctor, no diagnosis" wording and the store-listing wording sufficient?
8. **Advertising line.** Is "we do not sell your data and do not use it for advertising" acceptable as written?
