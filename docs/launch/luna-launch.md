# GPT-6 Luna: switch-on, preflight, launch check, and what changes for real patient data

## 1. What you add

The app is already set up for Luna on **synthetic data** (`render.yaml`: `ADVISORAI_AI_PROVIDER=openai`,
`ADVISORAI_OPENAI_SYNTHETIC_ONLY=true`, `ADVISORAI_DATA_MODE=synthetic_only`, all five `LLM_MODEL_*` set to `gpt-6-luna`).
The only new thing is the key:

| Where | Name | Value |
|---|---|---|
| Render, backend service (secret) | `OPENAI_API_KEY` | your OpenAI key |

Everything else listed by name below must already be set (the preflight tells you which are missing, yes/no, never the value):
`ADVISORAI_DATABASE_URL`, `ADVISORAI_SYSTEM_DATABASE_URL`, `ADVISORAI_SUPABASE_URL`, `ADVISORAI_SUPABASE_JWKS_URL`,
`ADVISORAI_SUPABASE_JWT_ISSUER`, `ADVISORAI_SUPABASE_SERVICE_ROLE_KEY`, `ADVISORAI_AUDIT_IP_HMAC_SECRET`, `ADVISORAI_CORS_ORIGINS`.
The app **refuses to start** with the openai provider and no `OPENAI_API_KEY`, and never falls back to another provider.

## 2. Preflight (pass or fail only)

```
cd backend
uv run python scripts/preflight.py
```

Run it where the backend variables are set. It checks: variable names present; the switches (provider, synthetic mode,
synthetic opt-in, docs off, production); CORS (explicit https origins, no wildcard, no trailing slash); that every file in
`supabase/migrations` is recorded as applied; and makes **one tiny synthetic call** ("ping") to prove the key works.

* Optional: `ROHINI_API_BASE_URL` also sends a real CORS preflight request per origin.
* Optional: `ROHINI_PREFLIGHT_DATABASE_URL` (a postgres URL that can read `supabase_migrations.schema_migrations`) turns the
  migration check from SKIP into PASS/FAIL. A SKIP is printed as SKIP, never as PASS.
* It never prints a key or any value. A failed model call prints the HTTP status only.

## 3. Launch check (accuracy, completeness, time, real cost)

```
cd backend
PYTHONPATH=. uv run python scripts/launch_check.py --cases 6
```

Needs `ROHINI_API_BASE_URL` and `ROHINI_TEST_USER_JWT` (a normal test user with enough reports; each case uses one).
`ROHINI_TEST_ADMIN_JWT` (optional) lets it read the backend's own usage ledger for the **real cost per report in rupees**; without
it the cost is printed as "not measured" (never estimated). The rupee rate is `ADVISORAI_AI_INR_PER_USD` (default 95) and is printed.

It uploads the synthetic gold documents as PDFs, runs the real analysis, reads the case report and scores it with the same scorer
as the release gate. Gates: accuracy >= 98 %, completeness >= 95 %, no hallucination. These are **pipeline scores on synthetic
documents, not medical accuracy**.

## 4. What flips when you hold OpenAI's Zero Data Retention approval (do NOT do this without it)

Nothing below has been changed, and no approval reference exists in the repository. Real patient data needs **all** of these,
in a reviewed change:

1. `registry/models.yaml`, `providers.openai.data_handling` becomes (each from OpenAI's own documents/approval, not from memory):
   * `zero_retention: verified`
   * `privacy_status: verified`
   * `retention_status: zero_retention_verified`
   * `training_status: no_training_verified`
   * `zdr_status: approved`
   * `verification_source:` the official https page or document
   * `verified_at:` the date you verified it
   * `approval_reference:` the reference OpenAI gave you for the approval
   The file refuses to load if any of these is missing or inconsistent.
2. `registry/release_gates.yaml`: `openai_zdr_approved` and `provider_endpoints_eligible` set to `PASS_WITH_EVIDENCE` with a real
   `evidence` reference, **and every other gate** the same way (counsel, clinical lead, security review, ...), then
   `owner_approval` with `approved: true`, a named `approver` and a `date`.
3. Environment on Render: `ADVISORAI_DATA_MODE=real_data`, and remove `ADVISORAI_OPENAI_SYNTHETIC_ONLY`.
4. The privacy gate (`app/ai/privacy_gate.py`) then also requires: every task's models priced, a positive
   `ADVISORAI_AI_TOTAL_BUDGET_INR`, and the system database configured.

The app refuses to start in `real_data` mode while any of that is missing. Until then it is a synthetic-data service: the
Play Store and privacy texts must say what is true (see `docs/launch/`).
