# Incident and breach runbook (DRAFT, proposals only)

Status: **draft by the engineering bot, 2026-11-26. Nothing here has been reviewed by counsel, a clinician or the founder.**
Every item marked *Proposal* is a suggestion for the founder to accept or change. Every legal time limit and duty below
is **[UNVERIFIED, counsel to confirm]**: it comes from general knowledge and from `company/legal/lawyer-brief.md` (question 5,
breach notification), not from the official text. Nothing in this file is legal advice.

Rohini AI is still synthetic-data-only. This runbook is written so it is ready before real data is allowed, and it also
works today for a leaked secret, a wrong-output report or an outage. **Sending any notice to anyone (a person, the Data
Protection Board, CERT-In, Google, a clinic, a regulator or a lawyer) is a red action: the founder approves each time and
nothing in this file is sent by a bot.**

## 1. What counts as an incident (proposal)

| Type | Example | First owner |
| --- | --- | --- |
| Data exposure | A record, a share link, a log line or a backup readable by someone who should not see it; a leaked key or token | Founder + engineering bot |
| Unsafe output | The app told someone to start/stop/change a medicine, named a diagnosis as fact, called a doctor wrong, or missed an urgent warning | Engineering bot + clinical lead (unappointed) |
| Wrong content | A wrong dose, wrong report, or wrong language shown | Engineering bot |
| Outage or abuse | Service down, cost runaway, scripted sign-ups | Engineering bot |
| Complaint or grievance | A person writes in through the support/grievance contact | Founder |

Anything unclear is treated as the more serious type until triaged.

## 2. Triage (first hour) (proposal)

1. **Write down the time you learned of it** (UTC and IST) and who reported it. Start a private incident note outside the repo
   (a private document; no patient content in it).
2. **Contain, using switches that need no deploy** (documented in `company/engineering/launch-safety-fixes.md`):
   * `ADVISORAI_NEW_CASES_ENABLED=false` pauses new cases, uploads and chat messages (reading stays open; an urgent-help
     message is still answered). Restart the service after changing it.
   * `ADVISORAI_INVITE_ONLY=true` with an empty list lets nobody new in.
   * Rotate any exposed secret at its provider (database, storage, AI provider, JWT/Supabase keys, payment/webhook secrets).
   * Revoke a shared link: delete the share row or the case (existing delete flows).
3. **Classify severity** (proposal): S1 real personal data exposed or an unsafe output reached a real person; S2 possible
   exposure not yet confirmed, or an unsafe output seen only in testing with synthetic data; S3 no data or person affected.
4. **Preserve evidence**: request IDs, timestamps, the commit and deploy version, the alert text. Do not copy patient content.
   The logs are designed to hold no free text (`docs/security.md`); do not add any.
5. **Decide who must be told** with the table in section 4. If S1: stop and call counsel the same day.

## 3. Roles (proposal)

| Role | Who today | Does |
| --- | --- | --- |
| Incident lead | Founder | Decides, approves every outside notice |
| Engineering | Engineering bot | Contains, finds cause, fixes on a branch (never deploys without founder approval) |
| Clinical lead | **Not appointed** | Judges clinical harm of an unsafe output |
| Counsel | **Not engaged** | Confirms legal duties and wording before any notice |

## 4. Who might need to be told (all [UNVERIFIED, counsel to confirm])

| Who | Why it might apply | Reported time limit (confirm) |
| --- | --- | --- |
| Affected people | DPDP Act 2023 personal-data-breach duty, expected in force from about May 2027 per the lawyer brief; until then the IT Act s.43A and SPDI Rules 2011 reportedly apply | "Without delay" is the reported wording |
| Data Protection Board of India | DPDP Rules 2025 breach duty (same date caveat) | Reportedly an initial notice without delay and a fuller report within 72 hours |
| CERT-In | Directions of April 2022 reportedly require reporting listed cyber incidents | Reportedly within 6 hours of noticing |
| Google Play | If a Play policy or data-safety statement is affected | Per Play policy; check the Console |
| AI provider, hosting provider | If their system or keys are involved | Per their contract |
| Clinics who received a shared report | If a shared report was wrong or exposed | Per the clinic agreement (none signed yet) |

Counsel to confirm: which of these apply while the product is synthetic-only; the exact deadlines; the required content of
each notice; whether a "no real data involved" incident needs any outside notice at all.

## 5. Draft notification template (affected person) (proposal, do not send without counsel)

> Subject: An important notice about your Rohini AI account
>
> Dear [name],
>
> We are writing to tell you about a security incident that may affect information you gave Rohini AI.
>
> **What happened.** [One or two plain sentences: what went wrong, and the date it happened and the date we found it.]
>
> **What information was involved.** [Only the categories that were involved, for example: account email; names of
> documents; the text of reports. Say "we do not believe X was involved" only if we have checked.]
>
> **What we have done.** [Contained the problem on (date); changed access keys; paused new uploads while we check.]
>
> **What you can do.** [Specific, for example: if you shared a report link, you can remove it in the app. We will never ask
> for your password or an OTP by email or message. Rohini AI does not give medical advice; if you are worried about your
> health, please speak to a qualified doctor, and in an emergency call 112 or go to the nearest hospital.]
>
> **How to reach us.** [Support and grievance contact: the founder's configured address, not yet set. We will answer by (date).]
>
> **Your rights.** [Counsel to supply the rights and complaint route that apply, including how to approach the Data Protection
> Board if they apply.]
>
> [Name and role of the founder]
> Rohini AI

Rules for the wording: plain words; no blame; no guess presented as fact; no accuracy or "safe" claims; never say Rohini AI
is a doctor or gave advice; no personal data of other people.

## 6. Draft notification outline (regulator) (proposal, counsel to fill in)

1. Who we are (legal entity, Udyam number as registered, contact person). Counsel to confirm the exact entity name.
2. Nature of the breach: what, when it happened, when it was found, how it was found.
3. Categories and approximate number of people and records affected (a measured number only; otherwise say "not yet known").
4. Likely consequences, in factual terms.
5. Measures taken and planned.
6. Contact for questions.
7. Date and time of this notice, and whether it is an initial or a final report.

## 7. Unsafe-output incident (a different path from a data breach) (proposal)

1. Capture the request ID, report language, case type and the exact line (from a synthetic reproduction; never copy a real
   person's record into the repo).
2. Pause the relevant switch if people may still be shown it (kill switch above).
3. Reproduce on a branch, add the failing input to the adversarial set (`backend/tests/unit/casemodel/test_translate_safety.py`
   or `evals/regressions/`) **before** the fix, then fix.
4. Clinical lead (when appointed) reviews the cause and the fix. Until then the founder records "no clinical review" in the note.
5. Log it in `company/decision-log.md`, and in `registry/lessons.yaml` if it is a new mistake class (existing practice).

## 8. After the incident (proposal)

* Written post-incident note within 5 working days: timeline, cause, what contained it, what changes, what was not done.
* Add a test or a guard so the same failure cannot recur silently.
* Update this runbook, the hazard log (`company/launch/clinical-safety-case.md` when merged) and `docs/security.md`.
* Tell the founder in the weekly note even if no outside notice was needed.

## 9. Open items (need the founder or counsel)

* [ ] Set the support/grievance contact (`NEXT_PUBLIC_SUPPORT_CONTACT` in the frontend build environment). Empty means hidden. No address is built in.
* [ ] Counsel to confirm sections 4, 5 and 6 (DPDP, SPDI, CERT-In, deadlines, notice content, rights and complaint route).
* [ ] Appoint a clinical lead (or a registered doctor reviewer) to judge unsafe-output incidents.
* [ ] Decide the alert destination and who is on call (`ADVISORAI_ALERT_WEBHOOK_URL`, see `abuse-and-monitoring.md`).
* [ ] Rehearse once (release gate `incident_backup_rollback_rehearsed`): pretend a key leaked; time contain, rotate, notify draft.
