# 15. Patient-rights and clinician workflows: what exists, what needs a decision (2026-10-10)

Nothing here was built in this pass **on purpose**: each missing piece needs a change to the shared database schema (which needs
your approval to apply) and a business, legal or clinical decision that must not be invented. No fake controls were added.

| Capability | Exists today | Gap | Needs before building |
|---|---|---|---|
| Consent capture | sign-up stores `consented_at` and `consent_version` (`/me`); wording is a draft | no re-consent on notice change; no purpose-specific consent; no withdrawal | counsel-approved notice text and versioning rule |
| Withdrawal of consent | none | no switch that stops processing | defined effect (stop new runs? delete?) and retention exceptions |
| Access / export | the person can open their own cases, documents, reports and PDF | no single "download my data" | decision on format and scope; audit action `data_export` (the audit table restricts action names, so a migration) |
| Correction | none | no way to flag a wrong extracted fact | which records may be corrected; amendment history |
| Case deletion | implemented: files first, then rows, audited | backups and provider logs outlive it | stated backup expiry from the hosting plans |
| Account deletion | none | needs Supabase Auth admin deletion plus cascade and audit | decision on retention exceptions; service-role usage review |
| Complaint / grievance | contact page placeholder | no route, no ticket | the grievance officer's name and address (owner) |
| Privacy-request log | none | requests are not recorded or tracked | a `privacy_requests` table (id, user, type, status, due date) and an audit action |
| Clinician access to assigned cases | none | there is no clinician role in the data model | `clinician` role, case assignment table, RLS policies, credential-verification process (owner/clinical lead) |
| AI output vs clinician-approved report | every report is AI output and is labelled so | no approved/amended state, no amendment history | report status model (draft -> reviewed -> approved/amended), reviewer identity, immutable history |
| Least-privilege roles and sensitive-action audit | patient + admin-metrics ids; audit log exists for key actions | clinician and support roles; support access to a case | role design; "break-glass" rule for support access |

Suggested order once decisions exist: (1) audit-action and privacy-request tables, (2) export, (3) account deletion,
(4) clinician role + assignment + report-approval states, each in its own reviewed migration that is shown to you before it is applied.
Until then the Privacy, Terms and Contact pages stay labelled drafts and the release gates `consent_and_notice`,
`data_rights_workflows` and `registered_clinician_oversight` stay `NOT_TESTED`.
