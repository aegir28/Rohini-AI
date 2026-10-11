# Backup and restore (one-time, before the migration)

Scope: a one-time **encrypted** logical backup of the production Postgres database, and a separate manual download of
the Supabase Storage files. The Free plan has no scheduled project backups. Nothing here applies a migration.

## 1. Database backup (workflow `supabase-db-backup`)

**What it does.** Connects through the IPv4 Session Pooler (port 5432, the `SUPABASE_POOLER_HOST` variable; never the
IPv6-only direct host), runs `pg_dump` (PostgreSQL 17 client) for the schemas `public`, `auth` and `storage` in custom
format, checks it, encrypts it to an **age public key** and uploads only the encrypted file, `manifest.json` and
`SHA256SUMS` as a private workflow artifact (30 days). It only reads (`pg_dump`, `select count(*)`).

**What stays out of GitHub.** The age *private* key is created and kept by you and never enters GitHub, so nobody who can
read the artifact (or the logs) can read the data. The plaintext dump exists only in the runner's RAM (`/dev/shm`) while
it is checked, is deleted on exit, and is never written to the workspace or uploaded. The connection string and password
are masked and never echoed. The guard `db-backup` in `scripts/repo_guards.py` fails CI if the workflow gains another
trigger, uploads anything else, decrypts, calls out over the network, or loses the masking.

**Integrity checks done by the script** (before encryption): the file is a custom-format dump (`PGDMP`); `pg_restore --list`
reads it and lists a plausible number of entries and the data of `cases`, `documents`, `workflow_runs` and `model_usage`;
sha256 and size of the plaintext are recorded; row counts of six key tables are recorded; after encryption the output
must be an `age` file (not `PGDMP`), non-empty, and its sha256 is written to `SHA256SUMS` and re-checked.

### What is required (owner)
| Needed | Where | Notes |
|---|---|---|
| Secret `SUPABASE_DB_PASSWORD` | already set (used by the migration workflow) | the `postgres` role password; read access is enough |
| Repository variable `SUPABASE_POOLER_HOST` | already set | exact Session Pooler host from the Connect panel |
| Repository variable `BACKUP_AGE_PUBLIC_KEY` | **new** | an age **public** key, `age1...` (not secret) |
| Nothing new on the Supabase token | - | the backup does not call the Management API |

The key pair is created **in the cloud, once**, by the `backup-key-setup` workflow (see "Key custody and recovery" below); you
do not need any tool on your computer. If the private key is lost the backups cannot be opened.

### Run it
1. *Actions -> supabase-db-backup -> Run workflow*, `dry_run = true` (default): checks the key, the pooler connection,
   the server version and six row counts. It writes no dump.
2. Then `dry_run = false` and type the project ref `mutwtdtqohmhsrgrkvwd` into `confirm_project_ref`. Download the
   artifact `sevoai-db-backup-encrypted` (file, `manifest.json`, `SHA256SUMS`) to a private location and delete nothing
   else. Do this inside the write-pause window (so the counts in the manifest match what is restored).

### Verify the backup (and prove it restores)
The commands below are the reference procedure (they need PostgreSQL 17 client tools and `age`). Because the project has no
local setup, the restore proof is done in the cloud: after the first real backup, a one-off restore-verification workflow
is added (with your approval) that takes the encrypted backup and your wrapped key, restores into a throwaway database on
the runner and compares the row counts with `manifest.json`. The same steps are exercised on every CI run by
`backend/tests/unit/test_db_backup.py`.
```
sha256sum --check SHA256SUMS                                   # the encrypted file is intact
age -d -i sevoai-backup.key -o restored.dump sevoai-db-*.dump.age
sha256sum restored.dump                                         # must equal "plaintext_sha256" in manifest.json
pg_restore --list restored.dump | head                          # readable table of contents
```
Restore into a **throwaway** database (never into production), for example a local container:
```
docker run -d --name restore-check -e POSTGRES_PASSWORD=x -p 55432:5432 postgres:17
createdb -h 127.0.0.1 -p 55432 -U postgres restored
pg_restore --no-owner --clean --if-exists -h 127.0.0.1 -p 55432 -U postgres -d restored restored.dump
psql -h 127.0.0.1 -p 55432 -U postgres restored -At -c "select count(*) from public.cases"   # compare with manifest.json row_counts
```
Compare all six counts with `row_counts` in `manifest.json`. Errors about Supabase-specific roles or extensions are
expected on a plain Postgres; the data must still load. Then `docker rm -f restore-check` and delete `restored.dump`.
The same procedure is exercised automatically (against a local test database) by `backend/tests/unit/test_db_backup.py`.

### Rollback and forward-fix plan for migration `20261017000001`
The migration drops and re-adds the `documents_status_check` constraint (adding `partially_read`, `failed`) and replaces
`public.mark_document_unreadable(...)`; it deletes no data and is re-runnable. If it fails, the transaction rolls back by
itself. If it succeeded but behaves wrongly, **write a new forward migration** (the old body of the function and the old
check list are in `docs/production-readiness/12-migration-review-20261017000001.md`); the backup is the safety net for a
data problem, restored into a new project rather than over production.

## 2. Supabase Storage files (download separately, 12 files)

The database backup does **not** contain the files. Production currently has one private bucket, `case-documents`, with
**12 objects (about 7.9 MB, 7,855,804 bytes)**. They are fictional test documents, but treat them as private anyway.

1. Open the Supabase dashboard -> project **advisorai** (`mutwtdtqohmhsrgrkvwd`) -> **Storage** -> bucket **case-documents**.
2. The files sit in folders `<user id>/<case id>/<document id>`. Open each folder; use the list view.
3. Select the files (the checkbox on each row; there is a select-all per folder) and use **Download**. Repeat per folder
   until you have 12 files. Do **not** make the bucket public, create public links or share signed URLs.
4. Save them into one new, empty folder on an encrypted disk (or an encrypted container) on your own computer, keeping the
   `<user id>/<case id>/` folder names so each file can be matched to its case later.
5. Check: 12 files in total, about 7.9 MB together. Record their hashes: `sha256sum **/* > STORAGE-SHA256SUMS`
   (Windows: `Get-FileHash`). Optionally archive and encrypt: `tar c storage-backup | age -r <your age1... public key> -o storage-backup.tar.age`.
6. Do not upload them to GitHub, Netlify, an AI tool or a shared drive. Keep the hashes list next to the backup.

To compare against the database, the document list is `select id, case_id, name from public.documents` (names only).

## 3. Key custody and recovery (one-time key setup)

**Setup (cloud only).** The workflow `backup-key-setup` generates the age key pair inside a GitHub runner, in memory. It
encrypts the private key with **your passphrase** (GnuPG AES-256, strong key derivation), proves that the encrypted file
opens, that the public key matches and that a test encryption round-trips, then deletes the plaintext. It uploads only
`sevoai-backup-private-key.gpg` (the passphrase-encrypted private key) and `PUBLIC_KEY.txt`, as a private artifact kept
**3 days**. It prints the public key in the run summary. It deploys and publishes nothing and has no Netlify, Render or
Supabase access. The private key is never printed, never committed, and **never stored as a GitHub secret**.

**Why it runs on a push to `ops/backup-key-setup`.** A workflow can be started by hand only once it exists on the
repository's default branch, which would need PR #63 merged. The workflow therefore triggers on a push to the throwaway
branch `ops/backup-key-setup` only; merging the file anywhere (including `develop`) cannot run it. The push uses a
`[skip netlify]` commit message, and a non-`develop` branch can never become the production deploy.

**Owner steps in GitHub** (browser only):
1. Choose a long passphrase (24+ characters) in your password manager. Add it as an **environment secret** named
   `BACKUP_KEY_WRAP_PASSPHRASE` in *Settings -> Environments -> supabase-cloud*.
2. Tell Claude. The branch is pushed and the run starts; open the run's **Summary**.
3. Copy the `age1...` public key into *Settings -> Secrets and variables -> Actions -> Variables* as
   `BACKUP_AGE_PUBLIC_KEY`.
4. Download the artifact `sevoai-backup-private-key-encrypted` (zip) from the run page and keep the `.gpg` file safe.
5. Delete the `BACKUP_KEY_WRAP_PASSPHRASE` secret and the artifact, then tell Claude to remove the temporary workflow.

**Keep it safe.** Store the `.gpg` file in at least two places (for example your password manager's attachment and a
private cloud folder you control). Store the passphrase **only** in the password manager. The file alone is useless
without the passphrase, and the passphrase alone is useless without the file.

**Recover / use it later.** To open a backup you need both the `.gpg` file and the passphrase. A restore-verification
workflow (added when needed, with your approval) takes the `.gpg` file as a workflow input and the passphrase as a
temporary environment secret; it unwraps the key in memory, decrypts the backup, restores into a throwaway database and
reports the comparison, then you delete the temporary secret. **If both copies of the file or the passphrase are lost,
the backups cannot be opened; there is no recovery path.** To rotate the key, run the setup again (new key pair), update
`BACKUP_AGE_PUBLIC_KEY`, and take a new backup; old backups still need the old key.
