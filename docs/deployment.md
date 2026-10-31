# Deployment foundations (free-tier first)

Blueprint, Part 8 (testing & deployment): the Android app (frontend, built from `frontend/` and packed by `mobile/`) · Render free web service (backend) · Supabase free
(database, auth, storage) · GitHub Actions (CI). **Synthetic data only**: real patient data needs paid plans with
backups, agreements and a security review, and a migration + ADR that lifts the synthetic-only constraint.

> **Not verified in the build environment:** the Docker image could not be built there (the registry rate-limited
> the base image pull), and nothing was deployed. The start command was run natively (`uvicorn app.main:app` with
> the locked dependencies, `GET /api/v1/health`), and the Dockerfile is a straightforward `uv sync --locked`.
> Build it once before relying on it.

## Pieces

| Piece | File | Notes |
| --- | --- | --- |
| Backend image | `backend/Dockerfile` | Context = repository root (it carries `workflows/`). Non-root, locked deps, liveness `HEALTHCHECK`, `--proxy-headers`. |
| Render service | `render.yaml` | Free web service, health check `/api/v1/health`, every secret `sync: false`. |
| Android app | `mobile/` + `frontend/` | The app bundles its own screens (`NEXT_PUBLIC_TARGET=app`). There is no hosted website. Public variables only: `AGENT_JENNY_API_URL`, `AGENT_JENNY_SUPABASE_URL`, `AGENT_JENNY_SUPABASE_ANON_KEY` (see `mobile/README.md`). |
| Database | `supabase/migrations/` | Apply with `supabase link` + `supabase db push` (forward-only; no Alembic). |
| CI | `.github/workflows/` | `backend`, `frontend`, `supabase` (local throwaway stack), `guards`, and the manual `supabase-cloud-deploy`. |

## Order of operations (first deployment)

1. **Supabase project** (free). Region of your choice for the synthetic demo. In *Authentication → Providers*: enable
   Google with your own OAuth client; disable email sign-ups and anonymous sign-ins. The app sends no return address (sign-up and password reset use a 6-digit code), so no redirect URL is needed. A reviewer's demo account uses the Email provider: see `docs/demo-account.md` for the
   exact settings and how to create and delete that user (no service-role key is needed).
2. **Migrations:** run the manual **Supabase Cloud deployment** workflow (next section), or by hand `supabase link --project-ref <ref>` then `supabase db push`. The last migration of each phase
   *fails the push* if RLS, grants or roles are not as designed.
3. **Database logins.** The migrations create `app_backend` and `app_system` **without passwords**. Set two
   different strong passwords in the SQL editor:

   ```sql
   alter role app_backend with password '<strong, unique>';
   alter role app_system  with password '<a different strong, unique one>';
   ```

   Use the **pooler** (transaction mode, port 6543) host in both URLs; the backend disables prepared statements for it.
4. **n8n Cloud, part 1 (before Render).** Follow `docs/n8n-cloud.md` to import the five workflows, then:
   - Generate one HMAC secret of at least 32 random characters, by hand, outside the repository
     (`python3 -c "import secrets;print(secrets.token_hex(32))"`). It is entered in exactly two places: n8n and Render.
   - Create the n8n Cloud variable `ADVISORAI_N8N_HMAC_SECRET` (and `ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS` only if you
     want a value other than the 300 s default). Custom variables need an n8n plan that includes them, and storing the
     secret in an n8n variable is an open security decision recorded in `docs/n8n-cloud.md`, not an approved exception.
   - Publish (activate) the workflows in the order 05, 10, 20, 90, then 00, and copy the master's **production**
     webhook URL (`https://<tenant>.app.n8n.cloud/webhook/advisorai-case-analysis`). A test URL does not work here.
5. **Render:** create the service from `render.yaml`; fill every `sync: false` value (see `backend/.env.example`).
   `ADVISORAI_ENVIRONMENT=production` makes the app refuse to start unless every security setting is present and the
   Supabase URLs are `https`. Docs are off in production.
   Set `ADVISORAI_CORS_ORIGINS` to the exact origin(s) the browser sends, comma-separated, with no trailing slash or
   path (for the app: `https://localhost`, plus `http://localhost:3000` if you also develop locally). A set value
   **replaces** the default, and a wildcard is refused. Without it the browser blocks every API call (a CORS error on
   `/api/v1/me`). Redeploy the service after changing it. `render.yaml` sets `ADVISORAI_N8N_ENABLED=true`, so the app
   also **refuses to start** until `ADVISORAI_N8N_WEBHOOK_URL` (the production URL from step 4, `https`) and
   `ADVISORAI_N8N_HMAC_SECRET` (the same value as in n8n, at least 32 characters) are set. The clock skew (300 s) and
   request timeout (10 s) keep their defaults from `app/core/config.py`. Keep `ADVISORAI_AI_PROVIDER=fake`,
   `ADVISORAI_DATA_MODE=synthetic_only` and leave `OPENAI_API_KEY` unset.
6. **Backend public HTTPS URL.** Render shows it after the service is created (`https://<name>.onrender.com`). It is the
   value n8n needs as `ADVISORAI_API_BASE_URL` (origin only, no path).
7. **n8n Cloud, part 2.** Create the n8n variable `ADVISORAI_API_BASE_URL` with that origin. The webhook path is part of
   the signature, so nothing between n8n and the backend may rewrite paths.
8. **Android app:** build it from `mobile/` with the three public variables set (see `mobile/README.md` and `mobile/RELEASE.md`). Nothing is hosted.
9. **Synthetic-only / fake-provider verification** (no real data, no provider call):
   1. `GET <backend>/api/v1/health` returns 200, then `/api/v1/health/ready` (database reachable).
   2. `POST <backend>/internal/orchestrator/v1/runs/<any uuid>/begin` without a signature returns **401**: the signed
      internal API is up and refuses unsigned calls.
   3. Sign in with Google, create a case with a **fictional** document, and start an analysis. Confirm in n8n's
      executions that the master ran the stage workflows, and in the database that `model_usage` rows say provider
      `fake`. No `OPENAI_API_KEY` exists anywhere.

> **Render free-tier cold start.** A free service sleeps when idle, and waking it can take about a minute. n8n's first
> signed call after a sleep can wait that long or time out, and a stage retries only as many times as its descriptor
> allows, so a run started against a sleeping backend can fail. Wake the backend (`GET /api/v1/health`) before starting
> a run, or use an always-on instance. Free tier is fine for looking at the canvas and for a short synthetic demo only.

> **Image build not verified here.** The Docker image has still not been built in the build environment (the base-image
> registries rate-limit or block it). The production configuration was validated with the same locked dependencies and
> settings code instead; build the image once (locally or in CI) before relying on it.

## Deploying migrations to Supabase Cloud (manual workflow)

> **Warning: this workflow targets the REAL AdvisorAI Supabase project** (name `advisorai`, ref
> `mutwtdtqohmhsrgrkvwd`). A real run changes that database. The local CI workflow (`supabase.yml`) is unrelated: it
> only uses a throwaway database inside the runner.

The rule for every database change:

```
new forward-only migration -> pull request -> review and merge -> start the workflow by hand -> Supabase Cloud
```

Nothing deploys automatically: not on push, not on pull request, not on a schedule.

**Required GitHub secrets** (repository *Settings -> Secrets and variables -> Actions*; never put them in a file):

| Secret | What it is |
| --- | --- |
| `SUPABASE_ACCESS_TOKEN` | A Supabase personal access token (Account -> Access Tokens) that can see the project. |
| `SUPABASE_DB_PASSWORD` | The project's database password (Dashboard -> Project Settings -> Database). |

Optionally create a GitHub Environment named `supabase-cloud` and add required reviewers: the job uses it, so a
reviewer must then approve each run.

**How to run it:** *Actions -> supabase-cloud-deploy -> Run workflow*.

1. First run with **dry_run = true** (the default). It changes nothing and shows what would be applied. It can run from any branch.
2. Then run from `develop` with **dry_run = false** and type the project ref into **confirm_project_ref**.

**What it does**

- Preflight: both secrets exist (values are never printed), the Supabase CLI is the pinned version, `supabase/migrations/`
  exists and every file is named `<14 digits>_<name>.sql`; it lists the filenames and the count.
- Checks that the token sees project `mutwtdtqohmhsrgrkvwd` and that its name is `advisorai`, then `supabase link`.
- Shows the migration state (`supabase migration list`) and what a push would apply (`supabase db push --dry-run`).
- A real run only: `supabase db push`, which applies only the migrations missing from the remote history. The last
  migration of each phase *fails the push* if RLS, grants or roles are not as designed; do not work around that.
- A real run only: verifies read-only that every local migration is in the remote history and that a second push would have nothing left.
- One deployment at a time (a second run waits; nothing is cancelled mid-push). The run summary shows project ref,
  migration count, status, commit SHA and run URL, never a secret.

**What it intentionally does not do:** reset, drop, truncate or recreate anything; run any SQL of its own; use
`--include-all`, `--include-roles`, `--include-seed` or any force flag; edit or repair migration history; set the
`app_backend` / `app_system` passwords (step 3 above, by hand); run on develop pushes or pull requests; or touch the
frontend, backend or any AI setting. `scripts/repo_guards.py` (rule `cloud-deploy`) fails CI if the workflow stops being
manual-only, gains one of those commands, points at another project, or reads a credential other than from `secrets.*`.

**Rollback philosophy:** never edit or delete a migration that has been applied. To undo or fix something, write a
**new forward migration** and ship it through the same pull request and workflow. An applied migration is history.

## Secrets: where each one lives

| Secret | Lives in | Never in |
| --- | --- | --- |
| `app_backend` / `app_system` passwords | Render env (inside the two DB URLs) | repository, frontend |
| Supabase service-role key | Render env | frontend, `NEXT_PUBLIC_*`, logs |
| `ADVISORAI_AUDIT_IP_HMAC_SECRET` | Render env | the database (only the HMAC is stored) |
| `SUPABASE_ACCESS_TOKEN`, `SUPABASE_DB_PASSWORD` | GitHub Actions secrets (cloud deployment workflow only) | repository files, logs |
| `ADVISORAI_N8N_HMAC_SECRET` | Render env **and** n8n Cloud variable (same value; see the open decision in `docs/n8n-cloud.md`) | the repository, the frontend, the database, logs |
| `ADVISORAI_N8N_WEBHOOK_URL` | Render env | the frontend |
| `OPENAI_API_KEY` | Render env (backend only; unset while `ADVISORAI_AI_PROVIDER=fake`) | nowhere: never logged, stored or sent to the frontend |
| Google OAuth client secret | Supabase Auth settings | backend, frontend, repository |
| Supabase anon key, project URL | Build-time variables of the app (public by design) | n/a: it grants nothing alone |

`scripts/repo_guards.py` (CI) fails the build if a private key, a service-role/secret key, a provider key or a
committed `.env` appears in the repository.

## Free-tier limits that matter (verify on the vendors' pages before relying on them)

Render free sleeps when idle (slow first request); Supabase free pauses a project after a week idle and has small
database/storage/egress limits; None of this is suitable for real
users, which is why the data is synthetic.

## Not done here

No production deployment, custom domain, backups, error tracker or uptime monitor. The blueprint's error tracker
("free-tier tool configured to scrub request bodies") is deferred: when added it must scrub request bodies, because
request bodies here can hold personal health information typed by a person.

## Operational metrics and the daily cap

`GET /api/v1/admin/metrics?days=30` returns aggregate counters only (runs by outcome, model calls, tokens, cost,
cost per case, latency average/p50/p95, retries, provider errors, verification claim counts and rates). It never
carries an id or any medical text. It is readable only by the Supabase user ids listed in
`ADVISORAI_ADMIN_USER_IDS` (comma-separated); everyone else gets the 404 of a missing route, and with the variable
unset nobody can read it. A rate with nothing to divide by is omitted, not reported as zero.

Cost controls, all enforced in the AI Gateway before a provider call: a per-run cap (`ADVISORAI_AI_RUN_BUDGET_USD`),
the cumulative hard stop with atomic reservations (`ADVISORAI_AI_TOTAL_BUDGET_INR`), and an optional UTC-day cap
(`ADVISORAI_AI_DAILY_BUDGET_INR`, 0 = off). The daily check reads the ledger and is not atomic across processes;
the cumulative cap is. Retries are bounded by the gateway configuration, never unbounded.
## OCR

Uploaded images are also read by the vision model (see [`image-evidence.md`](image-evidence.md)): apply migration `20261015000001_image_mime_types.sql` before enabling WEBP/HEIC/HEIF uploads, and note that images are only ever sent while the deployment is `synthetic_only`.

Text extraction reads PDF text layers. Every page without one (a scan, a photo, an image upload) goes to an `OcrEngine`
(`app/docintel/ocr.py`); the OCR path is always present, so **an image is never read as an empty success**:

- `ADVISORAI_OCR_ENGINE=tesseract` (the Render setting): the local `tesseract` binary is required. `backend/Dockerfile`
  installs `tesseract-ocr` and `tesseract-ocr-eng`, and the app **refuses to start** if the binary is ever missing.
- `auto` (the default for local development): tesseract if it is installed, otherwise images are reported as unreadable.
- `none`: images are never read; they are reported as unreadable.

OCR text is used only when its confidence is at least `ADVISORAI_OCR_MIN_CONFIDENCE` (0.6); lower-confidence text is
discarded. A document that could not be read is shown on the document itself: its status becomes `needs_attention`
with a fixed note (`ocr_unavailable`, `ocr_low_confidence`, `ocr_empty`, `ocr_failed` or `unreadable`) and the measured
confidence, through `mark_document_unreadable` (migration `20261014000001`, active run and own case only). If no document
of a run can be read the run fails with `no_readable_documents`; if some can, the rest continue and the unreadable ones
stay visible as missing information. A page keeps its provenance: `ocr_status`, `ocr_confidence` and the extractor name
(`...+tesseract`) are stored with the text, and extracted facts are still verified against that page text.

The image build could not be exercised in the development sandbox (Docker base images were unreachable); the same
`tesseract` 5.3 package was installed and run natively, and the OCR tests read a synthetic PNG with it. Confirm the first
Render build prints the `tesseract --version` line.

## Reference evidence (pgvector)

Migration `20261013000001_reference_chunks.sql` enables the `vector` extension (Supabase: `create extension vector`
is already allowed) and creates `reference_chunks`, a table nobody can read directly (RLS forced, no grants): the
backend's system path searches it through the SECURITY DEFINER `search_reference_chunks` and loads it through
`upsert_reference_chunk`. It holds only the curated **synthetic** library in `registry/evidence_library.yaml`
(`synthetic` is a database check constraint) embedded by the local deterministic `HashingEmbedder` (256 dimensions,
lexical, no model, no provider). No patient text or id is ever stored there; a search sends only a query vector.

`ADVISORAI_EVIDENCE_RETRIEVAL=pgvector` loads the library at startup (idempotent) and turns the
`evidence_retrieval` stage on: the retrieved passages are stored as the run's `reference_evidence` artifact and the
verifier accepts only those source ids as external citations. The default `off` skips the stage and says so. This
library is background text for questions, not guidelines; nothing may call it "guidelines consulted". A real corpus
replaces the YAML (same shape) after its licence and provenance are verified, and a provider embedder is a new
`Embedder` behind the AI Gateway plus a migration for its dimension.

## Backend setting for the app

The app's screens run inside the Android WebView, whose web address (origin) is `https://localhost`. The backend only
answers browsers whose origin is on its list, so on Render set:

`ADVISORAI_CORS_ORIGINS=https://localhost` (add `,http://localhost:3000` only if you also develop on a computer)

No trailing slash, no path, no wildcard. Redeploy the backend after changing it.
