# Provider integration (the only work left once the code is merged)

Everything that does not need a model provider is built: the pipeline, the stores, the verification, the safety gates,
the n8n wiring, the reports, the evaluation harness and the cost controls all run today against the deterministic
**fake provider** (`ADVISORAI_AI_PROVIDER=fake`, the default; no key, no network, no cost). Turning on a real model is
configuration plus verification, not new code. This page is the checklist. **No real provider is enabled in this
repository, and nothing here may be enabled until every gate in section 5 holds.**

## 1. Environment variables

Backend (Render). Names only; never commit values.

| Variable | Purpose | Today |
| --- | --- | --- |
| `ADVISORAI_AI_PROVIDER` | `fake` or `openai` | `fake` |
| `ADVISORAI_OPENAI_API_KEY` | the provider key (read in settings only, `SecretStr`, never logged) | unset |
| `ADVISORAI_OPENAI_BASE_URL` | provider endpoint (override only for a verified regional/ZDR endpoint) | default |
| `ADVISORAI_AI_MODELS_FILE` | must stay the repository `registry/models.yaml` for a real provider | default |
| `ADVISORAI_AI_TOTAL_BUDGET_INR` | cumulative hard stop, atomic reservations in Postgres (planning figure: 5000) | 5000 |
| `ADVISORAI_AI_DAILY_BUDGET_INR` | optional UTC-day cap on top (0 = off) | 0 |
| `ADVISORAI_AI_RUN_BUDGET_USD` | per-run cap | 0.50 |
| `ADVISORAI_AI_INR_PER_USD` | conversion used by the guards | 95 |
| `ADVISORAI_AI_BUDGET_RESERVE_FRACTION` | share of the budget kept unspent | 0.10 |
| `ADVISORAI_AI_REQUEST_TIMEOUT_SECONDS`, `ADVISORAI_AI_MAX_ATTEMPTS`, `ADVISORAI_AI_SCHEMA_RETRIES` | bounded retries (never infinite) | 60 / 3 / 1 |
| `ADVISORAI_ADMIN_USER_IDS` | Supabase user ids allowed to read `GET /api/v1/admin/metrics` | empty |
| `ADVISORAI_EVIDENCE_RETRIEVAL` | `off` or `pgvector` (synthetic reference library, local embedder) | `off` |
| `ADVISORAI_OCR_ENGINE` | `tesseract` (Render: installed by the Dockerfile, startup fails if missing), `auto`, `none` | `tesseract` on Render |

n8n holds **no provider key and never calls a provider**: it only calls this backend through the signed (HMAC)
endpoints. Its variables are in `docs/n8n.md` / `docs/n8n-cloud.md`.

## 2. Model ids, prices and routing

`registry/models.yaml` (configuration-driven routing; the gateway never guesses a model and never falls back to
another provider silently):

1. Replace `REPLACE_ME_TIER1_MODEL_ID`, `..._TIER2_...`, `..._TIER3_...` (route keys **and** model entries) with real
   model ids; set `enabled: true`.
2. For each, `priced: true`, `input_per_mtok_usd` / `output_per_mtok_usd` > 0, and
   `pricing: {currency: USD, pricing_source: <official https url>, verified_at: <date>}`. An unpriced model is
   refused by the budget guard (unknown cost is never treated as free).
3. Adjust `tasks:` (extraction, routing_assist, specialist, verification, review, report, questions, second_opinion)
   to choose tiers or fallbacks per task. Tier 1 = cheap, tier 2 = reasoning workhorse, tier 3 = escalation only.

## 3. Embedding model

Retrieval over the curated synthetic reference library uses a **local deterministic embedder** (`HashingEmbedder`,
256 dimensions, lexical, no model, no provider; migration `20261013000001_reference_chunks.sql`). Using a provider
embedding model is a separate, reviewed change: implement `Embedder` behind the AI Gateway (so cost, retention and
audit apply), add a migration if its dimension differs from 256, re-load the library, and re-run
`backend/tests/integration/test_reference_evidence_pgvector.py`. Patient text must never be embedded or stored in
`reference_chunks`; only the curated library is.

## 4. Live-provider switch

Setting `ADVISORAI_AI_PROVIDER=openai` is refused at startup unless **all** of: a key is present, the registry loads
with the provider `verified`, every routed model is enabled and priced with an official source, the cumulative budget
is positive, and the data mode is synthetic-only. There is no environment variable that bypasses any of these.

## 5. Gates that must all be closed first (validation)

```bash
cd backend && uv run python -m app.ai.status      # the checklist and the five activation gates
```

1. **Pricing verified**: official source and date for every routed model.
2. **Retention / privacy verified**: the provider's `data_handling` record in `registry/models.yaml` is complete
   (`privacy_status: verified`, `retention_status: zero_retention_verified`, `training_status: no_training_verified`,
   `zdr_status: approved`, an official `verification_source`, `verified_at`, `approval_reference`). Zero data
   retention / modified abuse monitoring must be approved by the provider for this account **before** any call. Do
   not fill these from memory or marketing text (`docs/provider-research.md`).
3. **Provider configuration approved** (approval reference and a routed model per task).
4. **Budget configuration** (cumulative INR ceiling and per-run ceiling; daily cap optional).
5. **Safety and privacy gate** (synthetic-only data mode, capability minimum).

## 6. Smoke test and first run

```bash
cd backend
uv run python -m app.ai.smoke 1      # one tiny call with a fixed fictional sentence; prints provider, model, tokens, cost
```

`FAILED: <code>` names the stage: `provider_auth_failed` (key), `provider_bad_request` (request shape or model id),
`provider_bad_response` (response parsing in `OpenAIProvider._parse`), `model_not_configured` (registry). The OpenAI
adapter has only ever run against a mocked transport; this is where a wrong field would show up.

Then run **one synthetic case** end to end, and check:

- `GET /api/v1/admin/metrics` (cost per case, tokens, latency average / p50 / p95, retries, provider errors,
  verification failure and unsupported-claim rates);
- `model_usage` and the audit log (queries in `docs/observability.md`);
- `cd backend && .venv/bin/python ../evals/run_eval.py --gate` still passes, then re-score on the benchmark before any
  prompt, schema, model or agent change ships. (Engineering validation only: synthetic cases, no clinician-reviewed ground
  truth, not medical accuracy; see `docs/evaluation.md`.)

## 7. What stays off, and why

- Real patient data: the data mode is synthetic-only; `real_data` is refused structurally.
- Any provider that has not passed pricing and retention verification: the adapter stays disabled.
- Capability claims: all specialists remain `structural`; the evaluation report says `clinically_validated: false`.
