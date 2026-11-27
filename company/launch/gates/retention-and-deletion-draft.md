# Retention schedule and deletion rules: PROPOSALS for counsel (gate `retention_deletion_backup`)

Prepared by the compliance-trust bot, 2026-11-27. **Every period below is a proposal by an engineer-bot, not a legal
requirement and not advice. Counsel to confirm each one, including whether any statute, tax rule or health-records rule forces a
longer or shorter period.** Nothing here is approved, applied or tested. The gate needs: approved schedule + a working,
tested deletion + backups with a restore test. None of those three exists yet.

## 1. What the repository does today (facts, checked 2026-11-27)

| Item | Today | Source |
| --- | --- | --- |
| Account data | Kept while the account exists. No inactivity rule, no time-based purge of anything except stale uploads. | `docs/account-deletion-plan.md`, migrations |
| Case delete | Implemented: files first, then rows, audited. Backups and provider logs outlive it. | `docs/production-readiness/15` |
| Account delete | Written (`POST /me/account-deletion`, type DELETE): removes storage files, copies paid orders to `account_erasure_orders` without the owner id, deletes the auth user (cascade removes profile, family, cases, documents, runs, reports, chat, question notes, usage rows, orders, ledger, push devices), writes one audit row (no actor, hashed target). **The SQL and cascade have never been run on a database. The unit tests use fakes.** | `docs/account-deletion-plan.md:3-15,59-61` |
| Audit log | Append-only, no foreign keys; older rows keep an actor id and codes, no content. | `docs/account-deletion-plan.md:21` |
| Share links | Owner-chosen expiry up to 60 days (table check); default 14 days in the generic function; clinic shares created with 60 days; optional view cap; revocable. Rows (and doctor fact-checks) stay after expiry; they go only with the case/run/account (cascade). Expired rows are NOT purged by time. | `20261112000001_case_share_links.sql:31,62`; `confirmed-case-file.md` section 5 item 3 |
| Stale uploads | A sweep function removes document rows older than a given interval (min 15 minutes) that never completed. The configured interval is not recorded here. | `20261111000001_stale_upload_sweep.sql` |
| Push tokens | Raw token plus hash in `push_devices`; max 10 per account (oldest dropped); dropped when Firebase reports it invalid; moved on sign-in elsewhere; deleted on account delete. No time-based expiry. | `20261110000001_push_devices.sql` |
| Chat | Append-only, owner-only; removed with the case. | `docs/family-and-chat.md:50` |
| Backups | **Supabase Free plan: no scheduled project backups.** Existing backups are manual: (a) an **age-encrypted** logical dump of schemas public, auth and storage uploaded as a GitHub Actions artifact kept 30 days; (b) the owner's own copy of that file (the private key is held by the owner as a passphrase-wrapped file; no expiry is set anywhere); (c) a manual download of Storage files to the owner's computer (12 files, fictional, at 2026-10-11); (d) the local `scripts/backup_restore_drill.sh` runs only on a CI database. **No restore of a production backup has been recorded.** | `docs/backup-and-restore.md` |
| Provider (OpenAI) | `store: false` is sent. Abuse-monitoring logs up to 30 days by default per a search summary [UNVERIFIED]; ZDR not evidenced. | `16-openai-zdr-evidence-record.md`, `02` |
| n8n / Render logs | Execution-data and log retention: not verified. | `02-data-providers-and-zdr.md:10-14` |

**Consequence for any public statement:** "Backups are kept about 30 days" (`docs/legal/privacy-policy.md:66`,
`account-deletion.md:25`) is not supported. The only fact is that the encrypted GitHub artifact expires at 30 days; the owner's
copy does not. A deletion request therefore does not reach the owner's offline copies unless the schedule below says how.

## 2. Proposed schedule (counsel to confirm every row)

Legend: "On delete" = what happens when the person deletes the case or account. "Clock" = when the proposed period starts.

| # | Data type | Proposed period | Clock | On delete | Why proposed / what counsel must decide |
| --- | --- | --- | --- | --- | --- |
| 1 | Uploaded documents and photos (Storage objects) | While the case exists. If the person does nothing: [INACTIVITY PERIOD, for example 24 months from last sign-in; counsel to confirm whether to auto-delete at all, and the warning notice] | last account activity | Removed from Storage at case/account delete (files first, then rows; retry-safe) | Smallest necessary period; the user, not us, decides what to keep. Auto-delete of dormant accounts needs a notice and a job that does not exist (BUILD). |
| 2 | Extracted text and facts (unredacted text and facts in Postgres) | Same as the document | same | Cascade with the case | The unredacted text is stored by us; only the AI request copy is de-identified. Counsel: does that need a shorter period or a separate consent? |
| 3 | Reports and run artifacts (case_report, specialist outputs, verification) | Same as the case | same | Cascade | Includes AI text. |
| 4 | Chat messages | Same as the case | same | Cascade (table is append-only; deletion works only by cascade) | Counsel: whether a person can delete single messages (BUILD: no such function). |
| 5 | Question lists, notes | Same as the case | same | Cascade | |
| 6 | Profile and family people (name, relation, age, sex, pregnancy, consent basis, version, time) | While the account exists | account | Cascade on account delete. Removing a person today keeps their earlier reports (`family.manage.removeSure`): decision needed on whether "remove" should delete their records | Child records: counsel to say whether any must be erased on a parent's request or at 18. |
| 7 | Share links and what they carry (hash of token, expiry, view count, note, consent time) | Link works at most 60 days (existing cap). Proposal: purge the row [30] days after expiry or revoke, unless the case is still open and the patient wants the history | expiry or revoke | Revoke = stop access immediately; cascade on case/account delete | Today rows are never purged by time; the patient keeps seeing a doctor's review (the "Confirmed Case File" line) after revoke. Counsel: acceptable, or purge? |
| 8 | Doctor answers on a shared case (Confirmed Case File: fact label, state, typed correction up to 200 chars) | Same as its link | same | Cascade with the link | The doctor is anonymous, so cannot be given a deletion route (counsel item 3 in `confirmed-case-file.md`). Feature is OFF. |
| 9 | Booking details (clinic appointments: clinic, slot, status, reply note up to 200 chars, `consent_at`) | [24 months after the appointment date, or on account delete, whichever first] | appointment date | Cascade on patient account delete; the clinic may hold its own copy | Counsel: who is the fiduciary for booking data; the clinic's own retention; free-text note may hold health detail. |
| 10 | In-app notices (inbox) and notice history | [90 days after read or after the event] | creation | Cascade | The inbox table is part of the visit-flow branch and not on this branch (`visit-flow-v2-plan.md`); confirm it exists before relying on this. |
| 11 | Push tokens (Firebase registration tokens) | Until sign-out, until Firebase says invalid, or [180 days without use] | `last_seen_at` | Deleted on account delete and on turning notices off; a job to drop stale tokens is BUILD | Token is stored raw as well as hashed. A token is a device identifier. |
| 12 | Reminder SMS number and consent (if ever turned on) | Erased on opt-out, STOP, or account delete (already designed) | opt-out | Erased | Counsel: how long to keep proof of consent after opt-out (`reminder-channel.md` section 8 Q2). Flag OFF today. |
| 13 | Credit ledger and usage rows (credits, model usage, cost) | While the account exists | account | Cascade (ledger removed); `model_usage` is cost data with the run | The budget ledger is partly company-level cost data: confirm what in it identifies a person. |
| 14 | Paid order records (amount, quantity, provider order and payment ids, dates) | [8 years, or as counsel and the accountant say] | payment date | On account delete a copy without the owner id is kept in `account_erasure_orders` | The reason is accounting and refunds; the period and basis are blank until counsel states them. "Anonymised" must not be used: provider order ids still link to a payer at the provider. No payment is live. |
| 15 | Audit log (action, scope, status, hashed IP, actor id, no content) | [12 months for ordinary rows; counsel to decide the period for the deletion record] | event | Older rows keep an actor id (the table is append-only, no FKs). Proposal: a new forward migration pseudonymises the actor id on account delete (a BUILD; needs approval to apply) | Audit integrity versus erasure; Brief Q32. One content-free `data.deletion` row is written with no actor. |
| 16 | Privacy-request log (requests for access, correction, deletion, complaint, withdrawal) | [period counsel sets, for example 3 years after closure] | closure | Not deleted with the account (it is the proof the request was handled) | Table does not exist (BUILD). |
| 17 | Consent records (version, text id, time) | While the account exists, then [period counsel sets] | account | The profile row goes with the account; counsel to say whether a minimal proof must remain | `consent_version` lives on the profile row today, so it goes at deletion. |
| 18 | Application logs on Render (codes and counts, by design) | [PERIOD: read Render's plan setting; propose 30 days max] | log time | Not individually deletable | Gate `sensitive_log_review_hosting` must show no health data or tokens in logs; share tokens appear in request paths (known). |
| 19 | AI provider copies | Per the provider's terms, once evidenced. Proposal: only a provider whose written terms state zero retention (or a stated maximum) may receive real data | provider | We cannot delete it ourselves | Unverified. See `zdr-request-pack.md`. |
| 20 | Backups | See section 3 | | | |
| 21 | Doctor brief or PDF the patient downloads | Held by the patient; out of our control | | | Say so in the notice. |

## 3. Backups: proposal

Facts first (section 1): there is no scheduled backup on the Free plan, the only backups are manual, and no restore of a production
backup has been recorded. Proposals, all for the founder and counsel:

1. **Before any real data:** move Supabase to a paid plan with scheduled daily backups and point-in-time recovery if offered
   [UNVERIFIED: read the exact retention and region on the plan page; founder spends money].
2. **Stated period:** the notice may say only what the plan actually keeps. Proposal: [N] days (the plan's window), not "about 30".
3. **After a deletion request:** backups are not edited; the deleted data ages out when the backup does. A "restore-then-delete"
   rule: any restore into any environment must first re-run the list of deletions made since the backup was taken
   (a `deletions_since_backup` list is a BUILD; the audit log's `data.deletion` rows are the source). Counsel: is a backup lag
   acceptable after an erasure request (Brief Q33)?
4. **Owner-held copies** (the encrypted dump file on the owner's disk, the passphrase-wrapped key, the manual Storage download):
   propose that real data is **never** downloaded to a personal computer; the encrypted dump stays in the vendor-managed
   backup. If a manual copy is ever made, it carries a written destroy-by date (proposal: 30 days) and is logged.
5. **Restore test:** record a rehearsal on a copy of production-like data: restore into a new project, compare row counts to the
   manifest, then delete the copy. The reference procedure and the CI drill exist (`docs/backup-and-restore.md`,
   `scripts/backup_restore_drill.sh`); the rehearsal on a real backup has not been done. This is gate row 11 evidence.
6. **GitHub artifacts:** encrypted dumps expire at 30 days; nothing else of the person is stored in GitHub.

## 4. Deletion rules (proposals)

1. **Case delete** (exists): remove Storage objects, then rows by cascade; one content-free audit row; show the person the line
   "Copies may remain in backups until [PERIOD]". Counsel to approve that line.
2. **Account delete** (written, untested): as in section 1. Before publishing `docs/legal/account-deletion.md`: apply the
   migration to a test project, run the dry-run SQL on a test account, delete a test account from the app on a real phone, and
   record the result (`docs/account-deletion-plan.md:53-57`). Founder approves applying the migration (red).
3. **Request by email** (for people who cannot open the app): identity checked from the registered email; handled by the
   grievance officer; logged in a privacy-request log (BUILD); reply and completion periods [COUNSEL TO SET]. The old "7 days" is
   removed from the draft as unconfirmed.
4. **Order of operations on erasure:** Storage files, shares revoked, push tokens removed, provider call quiesced, DB rows,
   Auth user, audit row. If a step fails, the person sees "try again" and nothing is half-hidden (already designed).
5. **Clinics:** after stop-sharing, the clinic's access ends; a clinic may keep a copy it already made; our notice says so.
   Counsel to say whether the clinic agreement must oblige the clinic to delete on request (Brief Q35).
6. **Consent withdrawal:** the effect is undefined today. Option A: stop new analyses and show "paused"; data stays until deleted.
   Option B: withdrawal triggers account deletion. Option C: per-purpose (stop notices / stop sharing / stop AI processing).
   Counsel and founder to choose; engineering builds after.
7. **Children:** proposal: a parent's deletion request removes the child's records; whether the child may require deletion at 18 is for counsel.
8. **Dormant accounts:** counsel to say whether we may auto-delete after [INACTIVITY PERIOD] with warning notices, or must keep.
9. **Deletion evidence for the gate:** a recorded test (date, account id hash, steps, result) filed outside git; this is
   `data_rights_workflows` and `retention_deletion_backup` evidence.

## 5. Build items this schedule would need (for the CEO; nothing started)

* a scheduled job: purge expired share links and stale push tokens; optional dormant-account notice
* `privacy_requests` table and audit actions (`docs/production-readiness/15`, migration needs approval)
* pseudonymise the actor id on account delete (new forward migration)
* list of deletions since the last backup, applied after any restore
* export of a person's data; correction; consent withdrawal and re-consent
* a test that the account-deletion function actually removes every table that holds the person (the dry-run query 1 in `docs/account-deletion-plan.md` returns no rows)

## 6. Questions for counsel specific to this schedule

1. What retention does the law require or allow for health-related records held by an app that is not a clinical establishment? (Brief Q1, Q3.)
2. Payment and audit records after erasure: period, basis, and whether the audit actor id must be pseudonymised (Brief Q31, Q32).
3. Backup lag after erasure; how to describe backups in the notice (Brief Q33).
4. Auto-deletion of dormant accounts: permitted, required, or inadvisable.
5. Child records: parental erasure request, and at majority.
6. Who is responsible for deleting a case copy held by a clinic (Brief Q35).
7. Retention of consent and privacy-request records after the person leaves.
8. Whether the doctor's anonymous answers (Confirmed Case File) need a retention period or a deletion route.
