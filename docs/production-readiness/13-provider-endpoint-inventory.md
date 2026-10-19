# 13. Data-bearing provider endpoints (from code and registry; verified 2026-10-10)

"Patient data allowed today" is **No** on every row: `data_mode` is `synthetic_only` and no provider is `verified`.
The official OpenAI guide (`developers.openai.com/api/docs/guides/your-data`) could not be fetched from the sandbox;
statements about it come from search-result summaries and are **UNVERIFIED** until an owner reads the live page.

| Provider / endpoint | Used for | Model / input | Request settings | App-state persistence | ZDR / retention status | Evidence |
|---|---|---|---|---|---|---|
| OpenAI `POST /v1/responses` (`providers/openai.py`) | all 51 specialists, Interim Doctor, extraction, questions, report, image analysis | registry-chosen model; text, structured JSON, inline images | `store: false`; no conversation id; no files/vector-store/batch/background | none requested by the code | abuse-monitoring logs up to 30 days by default (guide summary); ZDR / Modified Abuse Monitoring need OpenAI approval, **not held**; registry: `synthetic_test_only`, `retention_status: unverified`, `zdr_status: requestable` | code; `registry/models.yaml` |
| OpenAI `POST /v1/chat/completions` (alternate adapter) | same, selectable by `ADVISORAI_OPENAI_API` | text, structured JSON | `store: false` | none requested | as above; guide summary lists it as eligible "with limitations" | code |
| Google Gemini `generateContent` | synthetic-test fallback only; off unless `ADVISORAI_GEMINI_SYNTHETIC_ONLY` | text, inline images | — | none | unpaid quota may be used by Google to improve products; paid: logged for a limited time; ZDR not held | registry notes |
| OpenRouter adapter | research/testing code path | text | — | unknown | **unverified**; never for patient data | `docs/openrouter-free-model-research.md` |
| Local Tesseract OCR | scanned pages | none leaves the server | — | temp files in the Render container | n/a (own infrastructure) | code |
| Embeddings / vector retrieval | reference library only (synthetic) | no patient text embedded | — | pgvector in the same Supabase DB | n/a | `evidence_retrieval` |

Not used by the code: OpenAI Files, Vector Stores, Conversations, Batch, Assistants, background mode, fine-tuning
(grep of `app/`). If any is added, it needs its own row and an eligibility check first.

## Distinctions
- **No-training policy** (provider says API data is not used for training) ≠ **abuse-monitoring retention** (logs up to 30
  days) ≠ **application-state retention** (stored responses/conversations) ≠ **formal ZDR approval** (an agreement for the
  organisation/project). `store: false` addresses only part of the third.
- **Agent Jenny's own storage** (Supabase Postgres/Storage, Render logs, n8n execution data, backups) is separate from the
  provider's and is governed by those providers' terms, **not yet reviewed**.

## Only the account owner can verify
1. OpenAI organisation and project: Data controls page, ZDR or Modified Abuse Monitoring status and which endpoints/models
   it covers (record the approval reference and date in `registry/models.yaml`; only then may `zero_retention` become
   `verified`).
2. Real rate limits (RPM, concurrent) for the project's tier — `render.yaml` assumes 60 and 4 (unverified).
3. Written data-processing terms, regions and retention: Render (logs), Supabase (database, storage, backups, point-in-time
   restore), Netlify (build/deploy logs, function logs), n8n Cloud (execution data retention and pruning).
4. Whether OpenAI's agreement and the Indian data-transfer position are acceptable to counsel.

## Update 2026-10-10 (owner states ZDR enabled)
See [16-openai-zdr-evidence-record.md](16-openai-zdr-evidence-record.md). The owner's statement is recorded but unevidenced: patient data remains **not allowed** on every path, and the registry stays `synthetic_test_only`.
