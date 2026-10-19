# 2. Data inventory, processors, retention, OpenAI/ZDR

## Data inventory (synthetic only today)
| Location | Data | Access boundary | Deletion |
|---|---|---|---|
| Browser (Netlify-served Next.js) | session, report views | user | logout; local storage only for UI state |
| Supabase Auth/Postgres | accounts, cases, extracted text/facts, reports, questions, audit | RLS as the verified user; `app_system` role via SECURITY DEFINER functions | case delete removes files, then rows (`services/cases.py`) |
| Supabase Storage (private bucket) | uploaded documents | signed short-lived URLs | removed on case delete; retry-safe |
| Render backend | transient processing, logs | operator access | logs hold codes/counts only |
| n8n | stage orchestration, HMAC-signed calls; holds no provider key | operator | execution data retention is an n8n setting: **not verified** |
| OpenAI / Gemini (synthetic only) | de-identified case text, images | provider | see below |
| Backups (Supabase/Render) | all of the above | provider | expiry schedule **not verified** |

Not verified here: regions of each service, backup expiry, n8n execution-data pruning, Render log retention, any
subprocessor agreement. Cross-border transfer: Render/Supabase/Netlify/OpenAI regions unknown → open legal question.

## OpenAI audit (code facts + external guide)
- `backend/app/ai/providers/openai.py`: Responses (`/responses`) and Chat Completions (`/chat/completions`) calls both set
  `"store": False`. No Conversations, Files, vector-store, batch or background endpoint is called by the code (grep).
- `registry/models.yaml`: OpenAI is `zero_retention: synthetic_test_only`, `retention_status: unverified`,
  `zdr_status: requestable`. `app/ai/privacy_gate.py` refuses any non-synthetic mode unless every task route is
  `strictly_verified`; `synthetic_only` is also enforced in the database.
- External guide (search result summary, **live page could not be fetched from this sandbox**): abuse-monitoring logs are
  kept up to 30 days by default; ZDR/Modified Abuse Monitoring need OpenAI approval and are set at organisation/project
  level; `/v1/responses` and `/v1/chat/completions` are listed ZDR-eligible with limitations; Conversations is not.
  Status: **UNVERIFIED** until an owner confirms in the OpenAI dashboard and keeps the approval reference.
- `store: false` is not ZDR. It does not cover Render/Supabase/n8n/proxy logs or Agent Jenny backups.
- Vision/OCR image inputs: eligibility per endpoint/model **UNVERIFIED**.
- Patient content permitted on any path today: **none**.

## Provider limits
`render.yaml` sets 60 requests/min and 4 concurrent requests. Neither value is verified against the account's actual
tier. Left marked unverified; no load test or paid call was made.

## Owner actions
1. In the OpenAI organisation, confirm project data controls; apply for ZDR if needed; record approval id + date in
   `registry/models.yaml` (`zero_retention: verified` only with that evidence).
2. Confirm account rate-limit tier. 3. Get written terms/regions/retention from Render, Supabase, Netlify, n8n.
