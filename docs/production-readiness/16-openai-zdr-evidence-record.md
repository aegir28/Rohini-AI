# 16. OpenAI Zero Data Retention: what is verified, and the exact missing evidence (2026-10-10)

**Owner statement:** ZDR has been enabled for OpenAI (stated in chat on 2026-10-10). That is recorded here as an owner statement.
It is **not** evidence the project can check, so `openai_zdr_approved` is `EXTERNAL_REVIEW_REQUIRED`, not `PASS_WITH_EVIDENCE`,
and `registry/models.yaml` still says `synthetic_test_only`. Nothing below asks anyone to configure ZDR again.

## What I could verify (code and repository)
| Check | Result |
|---|---|
| Endpoints the code can call on OpenAI | exactly two: `POST /v1/responses` (default) and `POST /v1/chat/completions` (alternate adapter) |
| `store` | `false` in both adapters |
| Request keys | only `model`, `input`/`messages`, `max_output_tokens`/`max_completion_tokens`, `store`, optional `reasoning`/`reasoning_effort`, optional JSON-schema output format. Pinned by `tests/unit/test_openai_zdr_payload.py` (10 tests) which also fails if conversations, stored responses, files, vector stores, background jobs, prompt-cache controls, tools, `metadata` or `user` are added |
| Images | inline base64 data URLs; no Files API |
| Embeddings | local (no OpenAI embeddings call) |
| Logging of provider bodies | none in the OpenAI adapters |
| Which models | registry routes every tier to `gpt-6-luna` (disabled and unpriced until verified) |

## What I could NOT verify, and why
1. **That ZDR applies to this organisation and this project, and to the key Agent Jenny uses.** I have no OpenAI account access, I must
   not read the Render secret, and a call would use the key. ZDR can be organisation-wide with per-project settings, so it must be
   shown for the project that owns the production key.
2. **OpenAI's current official wording.** `developers.openai.com` is not reachable from this sandbox (DNS). Search summaries say
   `/v1/responses` and `/v1/chat/completions` are ZDR-eligible "with limitations" and that Conversations, Files and Vector Stores
   store objects. The limitations were not visible, so these rows are open: (a) **Structured Outputs** (the code sends a JSON
   schema; whether the schema is retained or cached under ZDR), (b) **image inputs**, (c) **reasoning** parameters with
   `store: false`, (d) any **model-specific** exclusion for `gpt-6-luna`.
3. **Rate and concurrency limits** for that project and model (the repo assumes 60 requests/min and 4 concurrent).

## The evidence record to complete (read-only for the owner; nothing to configure)
Fill these in; I will then set the gates and the registry entry. Do not paste keys.
1. OpenAI **organisation id** and **project id** shown on Settings -> Organization / Project.
2. **Data controls** page of that project: the screenshot or text showing the ZDR (or Modified Abuse Monitoring) setting, its
   effective date, and any approval email/reference id from OpenAI.
3. Proof that Render's `OPENAI_API_KEY` belongs to that project. A free, non-billing check: run
   `curl -sI https://api.openai.com/v1/models -H "Authorization: Bearer $KEY" | grep -i '^openai-'` and compare the
   `openai-organization` and `openai-project` header values with items 1 (do not share the key or full output).
4. The live **"Data controls" endpoint table** (https://developers.openai.com/api/docs/guides/your-data) read on a stated date,
   with the rows for `/v1/responses` and `/v1/chat/completions` and their limitations (structured outputs, images, reasoning).
5. **Limits** page for the project: requests/min, tokens/min and any concurrency cap for `gpt-6-luna`.

## What I will change once items 1-5 are supplied
- `registry/models.yaml` openai block: `zero_retention: verified`, `privacy_status: verified`,
  `retention_status: zero_retention_verified`, `training_status: no_training_verified`, `zdr_status: approved`, an official https
  `verification_source`, `verified_at`, `approval_reference` (the file refuses to load unless all are present).
- `registry/release_gates.yaml`: `openai_zdr_approved`, `provider_endpoints_eligible`, `provider_limits_verified`.
- `render.yaml` limits only if item 5 differs from 60/4.
Even then, real-patient processing stays blocked by the other 17 gates; ZDR covers the provider only, not Render, Supabase,
Netlify, n8n or backups.
