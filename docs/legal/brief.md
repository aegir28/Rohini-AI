# Rohini AI: brief for our lawyer

`reviewed: false` - drafted from the code and docs only; no legal conclusions. Items marked **Q:** are open questions for you. Source files are named so you can check each fact. Older, shorter list: `docs/legal/lawyer-brief.md`.

**Product.** Android app (`ai.rohini.app`) plus web. A person uploads their own medical records; AI prepares a plain-language summary, possible conditions to discuss, warning signs and questions for a doctor. Family profiles are allowed (owner plus up to four, `ADVISORAI_MAX_FAMILY_MEMBERS`). **Today the service runs in synthetic-data-only mode** (`ADVISORAI_DATA_MODE=synthetic_only`, `ADVISORAI_OPENAI_SYNTHETIC_ONLY=true` in `render.yaml`); real patient data is refused by the backend. Owner: Akshat Gupta, Bengaluru.

## 1. DPDP Act: data, consent, retention, deletion

**Data collected** (`docs/legal/privacy-policy.md`, `docs/launch/play-data-safety.md`): email, name; uploaded documents and photos; typed notes and profile details (age, sex, pregnancy answer) for the person and family members; AI-made summaries, reports and chat; credit records; technical counters and codes (service logs are designed to hold codes, not medical content). No location, contacts or microphone; no analytics or crash SDK found. Push notifications (Firebase) only if the build includes `google-services.json` (it does not today). Optional clinic sharing sends health info and an optional name to a clinic when the person acts.

**Consent mechanism** (`docs/v2/api-contract.md` section 1; `backend/app/core/config.py`; `render.yaml`):
- One versioned consent per account, not per case. Settings: `ADVISORAI_CONSENT_VERSION=2026-12-v1`, `ADVISORAI_CONSENT_POLICY_VERSION=2026-12-v1`, `ADVISORAI_CONSENT_REQUIRED=true`. The server holds the current version; the client never decides it.
- Case creation (`POST /cases`) is refused with `CONSENT_REQUIRED` until the account has accepted the current version and policy version. A stale version gets `409 CONSENT_VERSION_MISMATCH`. Each acceptance stores version, policy version, scope and time; repeats store one record. A material version bump re-asks.
- Consent can be withdrawn in Settings > Privacy (`consent_withdraw_all`); this makes the status "not accepted" again. Consent history is included in data export.
- Screen (`frontend/src/v2/screens/onboarding.tsx`, "Before we begin"): a short "What Rohini is" and "What happens to your information" text, links to Terms and Privacy, a "full text" sheet, and two tick-boxes: (a) "I have read and agree to the Terms of Use and Privacy Policy"; (b) "I understand Rohini gives AI-assisted information, not medical advice or a diagnosis." Buttons: Agree and continue / Decline and sign out. The full-text sheet currently says it is **a placeholder until counsel has reviewed it**.
- **Q:** Is one account-level consent, with two tick-boxes and a short notice, enough for health data under DPDP? Must the notice list purposes, data items, rights and grievance contact on the screen itself, and in which languages (we have English and Hindi text elsewhere)?
- **Q:** Records of family members and children are added by the account holder (the policy says "add them only if you are allowed to"). Is guardian consent handled correctly? Play Console answer is 18+.
- **Q:** Does withdrawal need to trigger deletion, and how fast?

**Retention** (`privacy-policy.md`, `account-deletion.md`): data is kept while the account exists; a single case can be deleted in the app. Database backups age out on the database service's schedule, written as "about 30 days" (**unconfirmed with Supabase**). Anonymised paid credit orders and one audit entry are kept after account deletion (see below). No fixed retention period is set for anonymous credit/audit records (the policy marks this TO CONFIRM).

**Deletion** (`docs/account-deletion-plan.md`): Settings > Delete my account (type `DELETE`) calls `POST /api/v1/me/account-deletion`. Order: remove all stored files; copy paid credit orders only to an anonymous table (owner id not copied); delete the sign-in account, and database cascades remove profile, family members, cases, documents, reports, chat, notes, usage, credit ledger; write one audit entry (action `data.deletion`, no actor, hashed target, file count). Kept: paid credit orders (amount, currency, provider and payment ids, dates); earlier audit rows (actor id and codes, no content; append-only table); backups until they age out. **Account deletion is designed and dry-run only; it is not yet proven end to end on a throwaway project.** The reply time for emailed deletion requests is undecided (the older brief says 7 days).
- **Q:** Is keeping anonymised payment records and audit rows lawful, for how long, and how should it be worded? Are the audit rows (actor id) personal data we must erase?
- **Q:** What reply periods, grievance officer and Data Protection Board wording are required? Is a Data Fiduciary / significant-fiduciary assessment relevant at our scale?
- **Q:** What must the public wording say while we are synthetic-only, and what conditions must be met before real records are allowed?

## 2. Google Play health apps declaration

Facts (`docs/launch/play-content-rating.md`, `play-data-safety.md`, `play-console-checklist.md`, `play-store-listing.md`, `disclaimer-check.md`):
- Our planned answer: the app provides health/medical **information**; it does not diagnose, treat, prescribe or monitor. Category closest to "medical reference / records". Proposed store disclaimer: "Rohini AI is a preparation tool. It does not diagnose, treat, cure or prevent any medical condition." The listing must not say "diagnose", "detect", "cure", "accurate", "clinically proven".
- Data safety: Health info collected (required, app functionality); encrypted in transit (HTTPS); deletion offered in-app (not proven end to end; no public deletion-page URL yet); no ads SDK; Play Billing used for report credits ("Purchase history").
- Open in our own docs: whether to answer "Shared: Yes" for health info (a) because text from documents goes to the AI provider (we are not zero-retention today) and (b) for clinic sharing the person starts in-app. Financial-features answer is unverified. The medical-device question on the Play form is **deliberately unanswered pending counsel**.
- **Q:** Which Health apps declaration category and answers are accurate for us? Does the declaration require any regulatory statement or licence evidence?
- **Q:** Is the AI provider a processor so health info counts as "not shared"? What would change if it keeps data?
- **Q:** Is the in-app/Play wording (English and Hindi) acceptable; one Hindi line says "local emergency number" while the app says 112 (the checklist asks the owner to choose).

## 3. Medical-device status (CDSCO) and diagnosis wording

What the app does (facts): it (a) shows an **emergency banner / "See a doctor urgently"** when warning signs or critical lab values are found, from fixed rules (`registry/red_flags.yaml`, `registry/must_not_miss.yaml`, `backend/app/casemodel/guard.py`); (b) lists **possible conditions "to be ruled out urgently"** for a doctor, shown only when a warning sign or critical lab is also present, at most two per case, each as "<plain words> (<medical name>) needs to be ruled out urgently" with a suggested check; (c) lists "tests to discuss" as questions ("Ask your doctor whether ... is needed"); (d) deterministic medicine-safety findings (duplicate ingredients, kidney, age 65+, interactions) worded for the treating doctor. The must-not-miss, test and medicine rules are drafts awaiting doctor review. The app says it is **not clinically validated and not approved as a medical device** (public pages, per `disclaimer-check.md`). Nothing is submitted to CDSCO.

Wording controls:
- Consent tick-box and every screen: "not a doctor, does not diagnose, prescribe or treat", "not an emergency service"; report cards say possible conditions are "possibilities to discuss with your doctor, not a diagnosis".
- Output lint (`backend/app/safety/output_lint.py`) blocks, before anything is stored or shown: medication directives (stop/start/change/skip/double), dosing instructions, "you have / you are suffering from" for anything not a documented fact, unsupported certainty ("definitely", "100%"), a doctor being called wrong, ranking doctors, unregistered citations.
- Rohini never orders a test; tests are phrased as questions for the doctor.
- **Q:** Does flagging emergencies and listing possible conditions make the app software as a medical device under the Medical Devices Rules, 2017 and CDSCO notifications (intended-purpose and risk-class analysis)? Does the answer depend on the wording, on showing conditions at all, or on use by a patient versus a clinician?
- **Q:** If it could be a device, what is the route (registration, exemption, "wellness" position), and does the clinic-facing feature change it?
- **Q:** Is our wording ("possible conditions to discuss", "needs to be ruled out urgently") safe, or should the condition list be removed or reworded? Are the emergency banner and the "call 112" line themselves a regulated function?
- **Q:** Are the Telemedicine Practice Guidelines, the Consumer Protection Act (advertising claims) or ICMR AI guidance relevant?

## 4. AI provider and where data is processed

Facts (`render.yaml`, `backend/app/core/config.py`, `docs/launch/luna-launch.md`, `privacy-policy.md`):
- **AI provider: OpenAI** (the only provider; `ADVISORAI_AI_PROVIDER=openai`, Chat Completions via `api.openai.com`; no fallback to another provider; the app refuses to start without the key, which is held only in the Render secret store). Reasoning effort default "medium".
- **OpenAI is not zero-retention for our account** (`render.yaml`; registry status `synthetic_test_only`; no release gate passed in `registry/release_gates.yaml`). This is why real data is refused. Enabling real data is documented as depending on OpenAI Zero Data Retention approval plus a registry change.
- What is sent: text extracted from the person's documents and their typed notes. A server-side step tries to remove names and contact details first; it is not a guarantee. In this test version, **photos of documents may also be sent as images** (per `play-data-safety.md`), although the privacy policy says only extracted text is sent: **the two documents disagree and need to be reconciled**.
- Other processors: Supabase (database and private file storage, region Tokyo, Japan); Render (backend, region Singapore, free tier); n8n Cloud (workflow coordination, said not to hold documents or provider keys; what passes through it and its region are unconfirmed); Firebase/Google (push, only if enabled); Razorpay (payments, currently off) and Google Play Billing.
- OpenAI's processing country, its retention/training terms for our account and a data-processing agreement are **not documented in the repo** (the policy marks them TO CONFIRM).
- **Q:** Is transfer to Japan, Singapore and the AI provider's country allowed under DPDP and the Rules (permitted countries, notice, contract terms)? What must the policy say?
- **Q:** What agreement with OpenAI (and Supabase, Render, n8n) is needed before real data: processor terms, no-training, deletion, breach notice, sub-processors?
- **Q:** Does stripping names before sending count as adequate for health data, and what must we tell users about residual identifiers?
- **Q:** What must be true (zero retention? India-region processing?) before the synthetic-only restriction can be lifted?

## Other items for you
Advertising line "we do not sell your data and do not use it for advertising" (acceptable?); GST/invoicing and refund wording for paid credits; Terms of Use text (in-app Terms/Privacy are drafts); whether a clinic-facing feature makes the clinic a joint fiduciary.
