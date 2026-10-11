# Provider integration (the only work left once the code is merged)

Everything that does not need a model provider is built: the pipeline, the stores, the verification, the safety gates,
the n8n wiring, the reports, the evaluation harness and the cost controls all run today against the deterministic
**fake provider** (`ADVISORAI_AI_PROVIDER=fake`, the default; no key, no network, no cost). Turning on a real model is
configuration plus verification, not new code. This page is the checklist. **No real provider is enabled in this
repository, and nothing here may be enabled until every gate in section 5 holds.**

## GPT-6 Luna: synthetic-data testing only

* **Intended primary provider/model:** OpenAI **GPT-6 Luna**, model id `gpt-6-luna`, over the **Responses API**
  (`POST /responses`, JSON-Schema structured output, `store: false`). It is routed for all three tiers in
  `registry/models.yaml`, so one model serves every task until a real benchmark says otherwise.
* **Status: SYNTHETIC-DATA TESTING ONLY; Gemini stays the default.** The registry records `openai` as
  `synthetic_test_only` (never `verified`: Zero Data Retention is not held), and `gpt-6-luna` is `enabled: true`,
  `priced: true`. Luna can be called only when ALL hold: `ADVISORAI_AI_PROVIDER=openai`,
  `ADVISORAI_DATA_MODE=synthetic_only` and `ADVISORAI_OPENAI_SYNTHETIC_ONLY=true`. Anything else is refused at
  startup, in the factory and in the gateway (`privacy_policy_blocked`), and real-data mode is refused whatever the
  flags say. `render.yaml` still selects Gemini; nothing here switches a deployment.
* **Prices (Standard tier, USD per 1M tokens), supplied by the project owner who checked
  <https://developers.openai.com/api/docs/models/gpt-6-luna> and <https://developers.openai.com/api/docs/pricing>
  on 2026-10-10** (the build environment cannot reach that host, so they were not read by the code's author):
  up to 272,000 input tokens: input 0.10, cached input 0.01, cache write 0.125, output 0.50; above 272,000 input
  tokens the WHOLE request (input, cached, cache write, output) is charged input 0.20, cached 0.02, cache write
  0.25, output 0.75. "272K" is read as 272,000. Batch, flex and priority service tiers are not priced here. They
  are the `long_context` block and cache fields of the model in `registry/models.yaml`.
* **Key scope and API mode:** a key limited to model requests supports Chat Completions only (the Responses API
  and model listing returned scope errors with such a key), so set `ADVISORAI_OPENAI_API=chat` for it. Luna rejects
  `reasoning_effort=minimal` (HTTP 400); `none`, `low` work, and `none` is what the recorded synthetic runs used.
  The pipeline uses strict JSON-schema structured output and images, both verified with Luna in Chat mode; it uses
  no function calling. **No live smoke test of the deployed configuration has been run.**
* **Adapter:** `backend/app/ai/providers/openai.py` (`OpenAIProvider`) is the Luna adapter; it was extended, not
  duplicated. The `Provider` protocol stays generic, so another provider can still be plugged in. It supports
  structured output, the configured reasoning effort (`reasoning: {effort}`), per-call timeout, bounded retries
  (only for failures that certainly were not processed), usage taken from the provider's own `usage`, latency and
  cost recorded by the gateway, and error normalisation to fixed codes (`provider_auth_failed`, `provider_timeout`,
  `provider_rate_limited`, ...). A response body or exception text never leaves the adapter.
* **API key:** read **only** from the backend environment variable `OPENAI_API_KEY` (a Render backend variable,
  `sync: false`). It is a `SecretStr`: never in the frontend, n8n, the database, logs, GitHub or an error response.
  The old `ADVISORAI_OPENAI_API_KEY` name is no longer read.
* **Privacy path is unchanged:** local Tesseract OCR -> structured, de-identified case context -> evidence retrieval
  -> AI Gateway. Raw uploaded PDFs and images are never sent to OpenAI; only the gateway's de-identified text segments
  are.
* **Tests:** `backend/tests/unit/test_luna_provider.py` runs the real adapter and gateway against a fake Luna
  (`backend/tests/luna_support.py`, an `httpx.MockTransport` that answers in Responses API format). They prove the
  adapter is ready; they do not prove the live API accepts the request, which is the smoke test below.
* **Enabling later (not now):** (1) ZDR approved and the written evidence held, then fill every field of the
  `openai` verification record in `registry/models.yaml`; (2) enter the official Luna prices with their source and
  date and set `priced: true`, `enabled: true`; (3) set `OPENAI_API_KEY` in Render only; (4) run
  `uv run python -m app.ai.status`, then the synthetic smoke test; (5) only then set `ADVISORAI_AI_PROVIDER=openai`.

## Gemini: a temporary candidate for synthetic-data testing (explicit opt-in, synthetic data only)

* **What exists.** `backend/app/ai/providers/gemini.py` (`GeminiProvider`) is a second provider behind the same
  `Provider` protocol and the same gateway: retries and timeouts, schema validation with bounded re-asks, usage and
  cost recording, the budget guard and the fixed error codes are all the gateway's, unchanged. It speaks the Gemini API
  `generateContent` format over HTTPS with `httpx` (no SDK), asks for JSON through `responseJsonSchema`, keeps the key
  in the `x-goog-api-key` header only (never the URL), counts thinking tokens as output, and treats a filtered prompt, a
  safety stop and a truncated answer as refusals that are never returned as output. The same eight task routes
  (extraction, routing, specialists, verification, review, report, questions, second opinion) resolve to it.
* **Configuration (backend environment only).** `GEMINI_API_KEY` and `GEMINI_MODEL` (plus `ADVISORAI_AI_PROVIDER=gemini`).
  No key is in the repository, the frontend, n8n or any test. The model is **not chosen in
  the environment**: the registry routes it (`registry/models.yaml`, `routes.gemini`, every tier to **`gemini-3.1-flash-lite`**)
  and `GEMINI_MODEL` must equal that id **exactly**. A different value fails at startup ("GEMINI_MODEL must equal the model
  registry/models.yaml routes for gemini"), and the adapter independently sends nothing on a mismatch
  (`provider_model_mismatch`). So set `GEMINI_MODEL=gemini-3.1-flash-lite`.
* **Fake provider stays the default; the Luna adapter is untouched.** `ADVISORAI_AI_PROVIDER` defaults to `fake`.
* **Gemini is for synthetic testing ONLY, and it is blocked unless you opt in.** Gemini is not zero retention (its
  unpaid quota may be used by Google to improve its products, and its paid quota is logged for a limited time), so it
  can never be "verified" and can never carry real or patient data. The registry records it as
  `synthetic_test_only`, a narrow state that is **not** verification. It may be called only when **all three** hold:
  1. `ADVISORAI_AI_PROVIDER=gemini`;
  2. `ADVISORAI_DATA_MODE=synthetic_only`;
  3. `ADVISORAI_GEMINI_SYNTHETIC_ONLY=true` (off by default).
  If the data mode is anything else, or the flag is absent or false, startup fails with "gemini is available only for
  synthetic testing...", the factory raises `provider_synthetic_testing_only`, and the gateway refuses the call
  (`privacy_policy_blocked`) before anything is sent. In real-data mode Gemini counts as unverified and is a blocker in
  the privacy gate, with or without the flag. Every other unverified provider (including GPT-6 Luna) is still refused in
  every data mode: only this one registry state has the exception, and the privacy gate itself is unchanged.
* **Model and price.** `gemini-3.1-flash-lite`, enabled **only** because the Gemini provider is recorded
  `synthetic_test_only` (flip that state and the registry refuses to load). Sources, checked on 2026-10-07:
  model <https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite>; pricing
  <https://ai.google.dev/gemini-api/docs/pricing>. Standard pricing per 1M tokens (text): **$0.25 in / $1.50 out**; the
  free tier is $0 (15 RPM, 500 RPD in AI Studio on that date). The registry records the **paid** Standard price for cost
  accounting. The prototype test uses the **free tier**, so real spend is $0, but the free tier is a testing allowance and
  not a production price, so the ledger and budget guard never assume free usage. Free-tier content may be used by
  Google to improve its products, so **synthetic data only** stays mandatory. It replaced `gemini-3.6-flash`, whose free
  quota (5 RPM / 20 RPD) was exhausted. Re-check the price when Google changes it: the registry holds a single price.
* **Still needed before the first live synthetic call:** `GEMINI_API_KEY` in the backend environment (done on Render by
  the owner), `GEMINI_MODEL=gemini-3.1-flash-lite`, `ADVISORAI_AI_PROVIDER=gemini`, `ADVISORAI_DATA_MODE=synthetic_only` and
  `ADVISORAI_GEMINI_SYNTHETIC_ONLY=true`, then `uv run python -m app.ai.status` and one smoke call on synthetic text.
  Never real data. Check the free-tier daily request limit on the pricing page before a benchmark run.
* **Status.** `uv run python -m app.ai.status` shows the line `Gemini: Synthetic testing only` with whether it is
  blocked or allowed in this configuration, the Gemini key and model, and the routed model; it prints no key.
* **Tests** (`backend/tests/unit/test_gemini_provider.py`, `backend/tests/gemini_support.py`) run the real adapter and
  gateway against a mock transport: request shape, structured output for every task, timeout, retries, malformed
  responses, error normalisation, model-id checks, missing key, token and cost accounting, secret redaction, and that
  the shipped registry never verifies Gemini. `test_gemini_registry.py` pins the exact model id, the official sources and
  date, the paid price, the exact `GEMINI_MODEL` match and the blocked real-data mode. No Gemini call is made in any test.
* **Daily quota.** A 429 whose body names a per-day quota is not retried: the adapter raises
  `provider_daily_quota_exhausted` at once (retrying cannot succeed until the quota resets and would only burn the run's
  time budget). A per-minute 429 keeps the bounded retry. Either way the specialist is shown as unavailable in the
  report, never hidden.
* **Medication answers are checked against the record.** Every purpose, dose, frequency and duration the medication
  specialist writes must match the structured record (or say "not documented" / "unclear" where the record does); a
  contradiction triggers the bounded correction re-ask (`medication_conflicts_record`), then "unavailable".
* **Logs carry no record text.** Unhandled errors and stage failures are logged as the exception type plus the last
  frames (`exception_summary`), never the message, because a validation error quotes the data that failed.
* **OpenRouter.** An earlier validation-only OpenRouter adapter was removed before merge; it is not needed for
  production. `docs/openrouter-free-model-research.md` is kept as research only.

## 1. Environment variables

Backend (Render). Names only; never commit values.

| Variable | Purpose | Today |
| --- | --- | --- |
| `ADVISORAI_AI_PROVIDER` | `fake`, `openai` or `gemini` | `fake` |
| `OPENAI_API_KEY` | the provider key: the unprefixed name, backend/Render environment only (read in settings only, `SecretStr`, never logged) | unset |
| `ADVISORAI_AI_REASONING_EFFORT` | the MAIN reasoning effort for every call; default and minimum `medium` (a lower value such as `none` or `low` is raised to `medium` at startup with a warning). Critical clinical calls are at least `medium`; Interim Doctor reconciliation is `high` (`app/ai/reasoning.py`). `minimal` is rejected by the API; a startup log line `reasoning effort: main=…` shows the effective value |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini key and model id (backend only; see the Gemini section) | unset |
| `ADVISORAI_GEMINI_SYNTHETIC_ONLY` | explicit opt-in to run Gemini, for synthetic data only (needs `ADVISORAI_DATA_MODE=synthetic_only`) | `false` (Gemini blocked) |
| `ADVISORAI_OPENAI_SYNTHETIC_ONLY` | explicit opt-in to run OpenAI (GPT-6 Luna), for synthetic data only. Needs `ADVISORAI_DATA_MODE=synthetic_only`, `ADVISORAI_AI_PROVIDER=openai`, AND a registry that records openai as `synthetic_test_only` with an enabled, officially priced model. Today's registry has neither, so OpenAI stays refused | `false` (OpenAI blocked) |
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

1. The `openai` routes already point at `gpt-6-luna` (see "GPT-6 Luna" below); set `enabled: true` on that model
   only after the provider is verified.
2. For each, `priced: true`, `input_per_mtok_usd` / `output_per_mtok_usd` > 0, and
   `pricing: {currency: USD, pricing_source: <official https url>, verified_at: <date>}`. An unpriced model is
   refused by the budget guard (unknown cost is never treated as free).
   Optional prompt-cache prices go beside them on the model: `cached_input_per_mtok_usd` and
   `cache_write_per_mtok_usd` (absent or null = the model has none, every input token is plain input). Each is
   entered only from the provider's official page, must be > 0, and an unpriced model may carry neither.
   `Usage.input_tokens` is ALL prompt tokens; `cached_input_tokens` and `cache_write_tokens` are parts of it. Cost =
   (input - cached - cache-write) at the input price + cached at the cached price + cache-write at the cache-write
   price + output at the output price; a part with no price is charged the input price. Estimates made before a call
   (reservations, per-call caps, ambiguous calls) price the whole prompt at the dearest input-side rate. A provider
   breakdown that is negative, non-integer or larger than the prompt makes the call ambiguous
   (`provider_usage_inconsistent`), never a guess. Cached-token counts are not stored in the usage ledger (cost is).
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
