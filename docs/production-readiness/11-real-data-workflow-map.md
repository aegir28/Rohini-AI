# 11. Which service handles which part of the real-data workflow (existing resources only)

| Step | Service | Notes / gap |
|---|---|---|
| Sign-up / login | Supabase Auth (existing project `advisorai`) via the Netlify front end | Previews now cannot reach it (see below) |
| Upload | Front end → Render backend `sevoai-backend` → Supabase private Storage (signed URLs) | file-type checks in the backend |
| Extraction / OCR | Render backend (Tesseract in the Docker image) | OCR accuracy unvalidated |
| Orchestration | n8n (stage loop) calling signed backend endpoints | live n8n workflows not inspected |
| AI calls | Render backend AI Gateway → OpenAI (synthetic-test-only today) | ZDR unverified: **BLOCKED** |
| Storage of results | Supabase Postgres under RLS | cloud DB is missing migration `20261017000001` |
| Reports / PDF | Render backend | — |
| Logs | Render logs; app logs hold ids, codes, timings | hosting log retention unverified |
| Deletion | `DELETE case`: files, then rows | backups and provider retention unverified |

## Preview isolation (implemented)
Netlify gives previews the same public variables as production (context `all`). `frontend/src/lib/environment.ts`
now forces any non-production build (preview, branch deploy, unknown) to the in-browser sample data and refuses to
build the real API client or Supabase client. Verified: a build with `CONTEXT=deploy-preview` and production-style
variables made no request to the configured hosts. Residual risk: this protects the front end only; anyone who calls
the shared backend or Supabase directly is not affected, and a *production-context* build still talks to the shared
services. The deployed `develop--sevoai` branch deploy is also forced to sample data.

## Gate (implemented)
`registry/release_gates.yaml` + `app/core/release_gate.py`: real data is refused unless every gate is
PASS_WITH_EVIDENCE with evidence and the owner approval is recorded. Currently 20 gates, 4 passed (repository
private; front-end preview guard; server-side gate enforcement; CSP), owner approval absent. This is in addition to the provider privacy gate and the DB lock.
