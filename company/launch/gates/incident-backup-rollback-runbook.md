# Incident, backup and rollback runbook (gate `incident_backup_rollback_rehearsed`)

Prepared by the engineering bot, 2026-11-27. Status: **DRAFT. The gate is NOT closed.** It closes only when a person
runs the rehearsal on the real services, fills in section 9 and a reviewer signs it. Everything below that touches a live
service (Supabase dashboard, Render, GitHub Actions, provider consoles) is a **founder action**: bots do not do it.
Sections marked PROPOSAL FOR COUNSEL are drafts, not legal advice. Synthetic data only; never put real patient data in a rehearsal.

Related: `docs/backup-and-restore.md` (the encrypted dump workflow and key custody), `docs/deployment.md`,
`scripts/backup_restore_drill.sh`, `.github/workflows/{supabase-db-backup,backup-restore-drill,supabase-cloud-deploy}.yml`,
`company/launch/gates/security-scan-report.md`, evidence logs in `company/launch/gates/evidence/`.

## 0. What was actually run on a machine (2026-11-27, local throwaway PostgreSQL 16.x with pgvector 0.6.0, not production)

| Rehearsal | Script | Result | Evidence |
|---|---|---|---|
| Apply stub + all 61 migrations + seed | `scripts/rehearsal/migrate_rollback_rehearsal.sh` | passed | `evidence/migrate-rollback-run3-pass.log` |
| Run every rollback file in reverse order (37 files) | same | **run 1 found a real defect**: `20261027000001...down.sql` failed (it revoked a column privilege after dropping the column); fixed by reordering. Also **no rollback file existed for `20261026000001_patient_profile`**; one was added. Run 3: 37 of 37 pass | `evidence/migrate-rollback-run1-found-defect.log`, `run3-pass.log` |
| Compare schema after full rollback with a database built from only the 24 migrations that have no rollback | same (step 2b) | identical (tables 20, columns 226, policies 45, indexes 87, constraints 142) | run3 |
| Re-apply the 37 migrations, compare with the original | same | identical (57 tables, 570 columns, 132 functions, 56 policies, 183 indexes, 424 constraints) | run3 |
| Dump, restore into a new database, row counts, RLS flags and policies, role behaviour, owner isolation | `scripts/rehearsal/restore_and_verify_rls.sh` | passed: 60 tables 0 mismatches, RLS on 58 tables identical, 57 policies identical, anon denied, authenticated sees 0 rows with no user, owner sees 3 seeded cases, stranger 0 | `evidence/restore-verify-rls-pass.log` |
| Kill switch (offline: tests only) | `scripts/rehearsal/killswitch_drill.sh` | 34 tests passed | `evidence/killswitch-offline.log` |

What this does NOT prove: that Supabase's own restore, Render's rollback, or the encrypted-dump workflow works on the real
project; that the stub (`supabase/native/stub_supabase.sql`) equals a real Supabase stack (it does not: auth, storage, roles,
extensions are substitutes); that data survives a rollback (rollbacks drop columns and tables with their data by design).

## 1. Roles and first 15 minutes (any incident)
* Incident lead: the founder until a deputy is named (fill in section 9). Engineering bot prepares, the founder executes anything red.
* Stop the bleeding first: pause new work (section 5), then preserve evidence (do not delete logs, rows or deploys), then fix.
* Write down times as you go (UTC and IST). Open a private incident note; do not paste patient content or secrets into chat tools.
* Severity: S1 personal data exposed or possibly exposed, or wrong health content shown at scale; S2 service down or data loss; S3 degraded.
* S1 always starts with: kill switch ON, rotate the suspected secret (section 6), then the breach decision tree (section 8).

## 2. Backups (what exists, what to do)
| Layer | What | How | Notes |
|---|---|---|---|
| Logical dump, encrypted | schemas `public`, `auth`, `storage` metadata | workflow `supabase-db-backup` (pooler, `pg_dump` custom format, age encryption), artifact kept 30 days | Private key custody in `docs/backup-and-restore.md` section 3. **Dry run first.** |
| Supabase platform backups / point-in-time recovery (PITR) | whole database | Supabase dashboard, Project settings -> Database -> Backups. **Free plan has no scheduled backups**; daily backups and PITR are paid features. The retention window and PITR availability depend on the plan: verify on the dashboard and record the date (gate 10 needs a paid plan decision) | A PITR restore creates/overwrites per Supabase's UI: do it on a **new project or a copy first**, never as the first test on production |
| Storage objects | bucket `case-documents` | manual download steps in `docs/backup-and-restore.md` section 2 | Not in the database dump |
| Code and config | repo, `render.yaml` | git | Secrets are NOT in git; keep an offline list of which secrets exist and where (names only) |

Take a manual logical dump before every production migration and before any rollback (workflow with the confirmation described in the doc).

### 2.1 Logical dump and restore into a scratch Postgres (non-destructive, on a copy)
1. Obtain the encrypted artifact, decrypt locally with the age private key (`age -d -i key -o d.dump file.age`), verify sha256 against `manifest.json`.
2. Start a scratch server: `scripts/rehearsal/scratch_pg.sh up` (local Postgres 16 cluster, deleted by `down`), or a throwaway container `postgres:16` with pgvector.
3. Create the roles the dump expects (`anon`, `authenticated`, `service_role`, `app_backend`, `app_system`) - the stub file `supabase/native/stub_supabase.sql` shows the shapes; real Supabase role attributes differ.
4. Restore: `pg_restore --no-owner --dbname=<scratch url> d.dump`. A single error `schema "public" already exists` is expected.
5. Verify: `SOURCE_URL=<db you can read> ADMIN_URL=<scratch admin> scripts/rehearsal/restore_and_verify_rls.sh` (counts, RLS flags, policies, anon/authenticated/owner behaviour), compare row counts with `manifest.json`.
6. Delete the scratch database and every decrypted file. Never restore over production; restore into a new Supabase project and switch the backend's `ADVISORAI_*_DATABASE_URL`/Supabase URL variables only after verification.

### 2.2 Point-in-time restore (Supabase, paid plan) - founder
1. Note the incident time T. Dashboard -> Database -> Backups -> Point in time (or restore to a daily backup).
2. Restore to a **new project** if the plan allows it; otherwise restore in place only after a fresh logical dump and with the app paused (kill switch).
3. After restore: run the verification queries (row counts of `cases`, `documents`, `workflow_runs`, `model_usage`, RLS flags) and the app smoke check; keep the pause on until they pass.
4. Record the restore duration and data-loss window (RPO/RTO measured) in section 9. Do not quote an RPO/RTO number elsewhere until measured.

## 3. Rolling back a Render deploy
`render.yaml` has `autoDeploy: false`, so every deploy is a manual action. Founder steps:
1. Render dashboard -> service `advisorai-backend` -> Events/Deploys -> find the last good deploy (matching a known git commit) -> **Rollback** (redeploys that image/commit without a rebuild).
2. Watch `GET /api/v1/health` (public, no data) return 200; check the first requests in the log for errors (do not copy tokens or paths with tokens).
3. If the bad deploy included a migration, a code rollback alone may break the app: see section 4 (the code must still match the schema).
4. Env var change gone wrong: revert the variable in the dashboard (Render keeps no history: keep a names-only list); the service restarts.
5. Frontend (Netlify) rollback: Netlify -> Deploys -> publish a previous deploy. Mobile: a Play release cannot be pulled back instantly; halt the staged rollout and ship a fixed build; the server kill switch is the immediate lever.
Rehearsal: on a **non-production Render service** (gate 5 asks for one), deploy a harmless change, roll back, and time it.

## 4. Rolling back a migration
Principles: prefer a **forward fix** (new migration). `supabase/rollback/<migration>.down.sql` exists for 37 migrations (all after `20261017000001`); each is destructive (drops the tables, columns and the data in them; `audit_logs` rows are append-only and stay). Rollbacks run **newest first**.
1. Pause new work (section 5). Take a fresh logical dump (section 2) and confirm it is readable. Stop if you cannot.
2. Run the rollback on a **copy first** (section 2.1 restore, then the script), check the app against it.
3. On production (founder, Supabase SQL editor or `psql` through the pooler): for each file from newest to the target, `begin; <file>; commit;`. Never skip a file in the middle. The migration workflow (`supabase-cloud-deploy`) only applies forward; it has no rollback mode by design.
4. Also delete the corresponding row in `supabase_migrations.schema_migrations` if you must re-apply later (otherwise the CLI thinks it is applied). Not rehearsed here (the stub has no such table): rehearse on the staging project.
5. Deploy matching code (section 3) **before** or together with the schema change when the schema change is destructive.
Rehearsed on a local database: `ADMIN_URL=postgresql://postgres@127.0.0.1:54329/postgres scripts/rehearsal/migrate_rollback_rehearsal.sh` (refuses URLs containing `supabase.co`, `pooler` or `render.com`).
Gaps found and fixed by this rehearsal: one failing rollback, one missing rollback (see section 0). Remaining caveat: migrations before `20261018000001` have no rollback (they are the base schema; recovery = restore).
Another caveat: `20261026000001_patient_profile.sql` is not re-runnable on a database where it was already applied (`add constraint` without a guard); never re-apply it without rolling it back first.

## 5. Kill switch and pause drill (`ADVISORAI_NEW_CASES_ENABLED`)
What it does (code: `backend/app/api/launch_gate.py`): `false` makes new cases, uploads and chat messages answer **423** with the message "New cases and uploads are temporarily paused. Your saved records are still available." and `Retry-After: 3600`; reading stays open. `ADVISORAI_INVITE_ONLY=true` plus the allowlists limits new work to named users. Both are read from the environment: change in the host, the service restarts, no code deploy.
Offline drill (done, section 0): `scripts/rehearsal/killswitch_drill.sh`.
Live drill (founder, on the test service; 10 minutes):
1. Render -> Environment -> set `ADVISORAI_NEW_CASES_ENABLED=false` -> save (restart). Note the time.
2. In the app with a test account: start a new case or send a chat message: expect the paused message, not an error page; open an old report: still works.
3. Set it back to `true`; confirm a new case works. Note total time pause-to-effect and resume-to-effect in section 9.
4. Other levers to know: Razorpay buying off = `ADVISORAI_PAYMENTS_ENABLED=false`; AI off = unset the provider key (the app refuses real-data mode regardless).
Gap to note: the switch is per-service-environment, not per-user, and the status screen in the app does not show it.

## 6. Secret rotation (founder; do one at a time; test after each; never paste a secret into chat, git or logs)
| Secret | Where it lives | Rotation steps | After |
|---|---|---|---|
| Supabase JWT signing key / anon + service-role keys | Supabase dashboard (API / JWT settings); service role in Render `ADVISORAI_SUPABASE_SERVICE_ROLE_KEY`; anon key in the frontend build env | Rotate in Supabase (a JWT secret rotation signs everyone out; with asymmetric keys add the new key, wait, revoke the old); update Render var; rebuild frontend with the new anon key | Sign-in works; old keys revoked; backend JWKS URL still valid |
| Database logins `app_backend`, `app_system`, `postgres` | Supabase (role passwords), Render `ADVISORAI_DATABASE_URL`, `ADVISORAI_SYSTEM_DATABASE_URL`; GitHub secret `SUPABASE_DB_PASSWORD` | `alter role ... password` in SQL editor (use a generated value), update the Render URLs and the GitHub secret, restart | `/api/v1/health` and one authed call; old password fails |
| Supabase access token (CI) | GitHub secret `SUPABASE_ACCESS_TOKEN` | Revoke in Supabase account, create new, update secret | Dry-run of the migration workflow |
| AI provider key (OpenAI) | Render `OPENAI_API_KEY` | Create a new key in the provider console, set in Render, restart, delete the old key | A synthetic test case runs; usage dashboard shows only the new key |
| Razorpay API secret and webhook secret | Render `ADVISORAI_RAZORPAY_KEY_SECRET`, `ADVISORAI_RAZORPAY_WEBHOOK_SECRET`; Razorpay dashboard | Regenerate in the dashboard (the webhook secret is set on the webhook config); update Render; pause purchases (`ADVISORAI_PAYMENTS_ENABLED=false`) during the change | Test-mode payment and a webhook delivery succeed; reconcile payments made in the gap |
| Google Play RTDN token | Render (billing setting) and the push subscription URL query | Generate a new token, update both sides | Test notification accepted |
| n8n HMAC secret | Render `ADVISORAI_N8N_HMAC_SECRET` and the n8n variable (same value) | New 32+ char random value, update both, restart | A case workflow runs |
| Reminder webhook secret | Render (`reminder_webhook_secret`) and the message provider | rotate both sides together | a delivery-status callback is accepted |
| Audit IP HMAC secret | Render `ADVISORAI_AUDIT_IP_HMAC_SECRET` | New value (32+ chars). Note: old and new IP hashes no longer match, audit trails split at that date (record the date) | none |
| Backup age key pair | repo variable `BACKUP_AGE_PUBLIC_KEY`; private key `.gpg` held by founder | See `docs/backup-and-restore.md` section 3; old backups still need the old key | a new backup decrypts |
| Google OAuth client secret | Supabase Auth provider settings | Rotate in Google Cloud console, paste into Supabase | Google sign-in works |
| Share links | database | if links may be exposed: revoke them from the app / set `revoked` through the admin path; links are 256-bit random, one-time shown | the link answers "no longer available" |
Rotation order after a suspected leak of the service-role key or DB password: pause (section 5) -> rotate -> review audit and provider usage for the exposure window -> decision tree (section 8).

## 7. User-notification templates (PROPOSALS FOR COUNSEL; not approved; not to be sent without the founder and counsel)
Rules for any message: say what happened, which kinds of information, when, what we did, what the person can do, how to reach us. Never say Rohini AI diagnosed, treated or advised on treatment. No promise that data is "safe" before it is verified. Send nothing to outside parties without founder approval (red).

**A. Service interruption (no data exposed)**
> Subject: Rohini AI is paused for a short while
> New cases and uploads are paused while we fix a problem. Your saved records are still available. We will tell you when it is back. Questions: [support address].

**B. Incident with possible exposure of personal data (draft)**
> Subject: A security incident affecting your Rohini AI account
> On [date, time zone] we found that [plain description] may have let [who] see [which categories: e.g. your name, email, the documents you uploaded]. It did not include [only what is verified]. We [stopped it / rotated keys] on [date]. We recommend [change your password; be careful with messages that mention your health records]. We have reported this to [authority, only if counsel decided so]. Contact [grievance officer name and address]. We will update you by [date].

**C. Data correction/deletion delay** and **D. Provider outage** can reuse A with the cause named.
Channel: in-app banner first (no new data collected), email second. Languages: English and Hindi at least (translation by a human).

## 8. Personal data breach decision tree (PROPOSAL FOR COUNSEL; DPDP Act 2023 and its Rules, counsel to confirm every duty and deadline)
1. **Is personal data involved?** (names, emails, phones, case content, uploaded documents, images, share-link content, payment identifiers, device tokens, IP hashes). No -> service incident, template A, log in decision-log. Unsure -> treat as yes.
2. **Is it a "personal data breach"?** Unauthorised processing, disclosure, access, loss or alteration, or loss of availability/confidentiality of personal data. A kill-switch pause alone is not. No -> record why, with evidence.
3. **Contain** (section 1 and 5, rotate secrets, revoke links, preserve logs and a dump copy for forensics).
4. **Scope** within 24 hours if possible: which tables/buckets, which users, which time window (use `audit_logs`, provider usage logs, Supabase logs; do not copy data into chat).
5. **Likely harm?** Health-related and identity data: assume yes unless counsel says otherwise. Children's data or family members' data: escalate.
6. **Counsel call, same day** (red: founder contacts counsel). Counsel decides: notification to the Data Protection Board of India and to each affected Data Principal (under the DPDP Rules the intimation is expected "without delay", with a fuller report within a period the Rules set; **verify the current Rules text and deadline with counsel**), and whether CERT-In reporting applies (CERT-In directions have their own short reporting window for certain incident types; **counsel to confirm**).
7. **Notify** with template B approved by counsel; log who, when, what.
8. **Recover and learn**: root cause, fix, regression test, update this runbook, rehearsal repeated; decision-log entry.
Processors: check the sub-processor terms (gate 4) for their duty to notify us and the timelines; keep the contact path in the founder queue.
Grievance officer: not yet appointed (gate 8); the template needs the name.

## 9. Rehearsal record (founder fills in; one copy per rehearsal; keep outside git if it contains anything sensitive)
| Field | Entry |
|---|---|
| Date (UTC) and place | |
| Who ran it / who observed | |
| Environment (non-production project/service names; confirm "no real data") | |
| Plan and PITR status on the dashboard (plan name, backups on/off, retention) | |
| 1. Fresh logical dump taken (time, size, sha256 prefix) | |
| 2. Decrypted and restored into a scratch DB (duration) | |
| 3. `restore_and_verify_rls.sh` result (pass/fail, mismatches) | |
| 4. Supabase PITR/backup restore into a new project (duration, data-loss window, pass/fail) | |
| 5. Migration rollback on a copy: target migration, number of files run, pass/fail | |
| 6. Render rollback: bad deploy, rollback time to healthy `/health` | |
| 7. Kill switch: time to effect when paused, when resumed, paused message seen in the app | |
| 8. Secret rotated in the drill (which, test-mode only) and result | |
| 9. Notification template A tested in-app (not sent externally) | |
| 10. Decision-tree tabletop: scenario, decisions, gaps found | |
| Problems found, fixes assigned (owner, date) | |
| Outcome: PASS / PASS WITH ACTIONS / FAIL | |
| Founder signature (name, date) | |
| Reviewer signature (name, date) | |
Repeat after any major infrastructure change and at least every quarter (suggestion).
