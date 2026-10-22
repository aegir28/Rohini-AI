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
A new workflow cannot be started by hand until it exists on the default branch, so (until PR #63 is merged) Claude starts it by
pushing a throwaway branch with a `[skip netlify]` commit: `ops/db-backup-dry-run` (checks the key, the pooler connection,
the server version and six row counts; writes no dump) or `ops/db-backup-run` (the real, encrypted backup; pushing that
branch is the confirmation). No other branch can run it, and none of this builds or publishes the application. Once the file
is on the default branch it can also be run by hand (*Actions -> supabase-db-backup -> Run workflow*).

1. Dry run first, with the owner's go-ahead.
2. Then the real run inside the write-pause window (so the counts in the manifest match what is restored). The owner downloads the
   artifact `sevoai-db-backup-encrypted` (encrypted file, `manifest.json`, `SHA256SUMS`) to a private location.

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

### The drill (automatic)
`scripts/backup_restore_drill.sh` dumps a database, restores the dump into a freshly created scratch database and fails
unless the copy matches: same tables, same row count per table, same number of constraints, indexes and functions, and the
same per-table content checksum. CI runs it (workflow `backup-restore-drill`) on every change to `supabase/migrations`,
weekly, and on demand, against a database built from the migrations and the seed. By hand:
```
SOURCE_URL=postgresql://... SCRATCH_URL=postgresql://.../postgres scripts/backup_restore_drill.sh
```
It only reads the source and drops the scratch database on exit. It does not exercise the age encryption (that is
covered by `backend/tests/unit/test_db_backup.py`) and it runs against a CI database, not production data.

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

## 3. Key custody and recovery

**What was done (11 Oct 2026).** The age key pair was generated once, in the cloud, by a temporary workflow. The private
key was encrypted with the owner's passphrase (GnuPG AES-256) and downloaded as `sevoai-backup-private-key.gpg`; the age
public key (`age1wm4qt0sn...`) is the repository variable `BACKUP_AGE_PUBLIC_KEY`. The private key was never printed,
committed or stored as a GitHub secret. The temporary passphrase secret and the artifact were deleted and the workflow
was removed (it is in the git history). The generator ran on a push to a throwaway branch because a new workflow cannot be
started by hand until it is on the default branch.

**Keep it safe.** The `.gpg` file lives in at least two places the owner controls; the passphrase lives only in the
password manager. The file alone is useless without the passphrase, and the passphrase alone is useless without the file.

**Recover / use it later.** To open a backup you need both the `.gpg` file and the passphrase. A restore-verification
workflow (added when needed, with the owner's approval) takes the `.gpg` file as a workflow input and the passphrase as a
temporary environment secret; it unwraps the key in memory, decrypts the backup, restores into a throwaway database and
reports the comparison, then the temporary secret is deleted. **If both copies of the file or the passphrase are lost, the
backups cannot be opened; there is no recovery path.** To rotate the key, repeat the one-time generation (a new key pair),
update `BACKUP_AGE_PUBLIC_KEY`, and take a new backup; old backups still need the old key.
