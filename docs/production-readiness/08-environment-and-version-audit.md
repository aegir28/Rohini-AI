# 8. Existing-infrastructure audit and version mismatches (read-only, 2026-10-10)

Policy: no new Supabase project, database, Render service, hosting project or duplicate deployment. Existing
resources and their configuration are unchanged. Nothing below was written, deployed or reset.

| Resource | What is there | Evidence |
|---|---|---|
| Netlify site `sevoai` | One site. Five variables, all context `all` (so previews share production values): `NEXT_PUBLIC_API_MODE=http`, `NEXT_PUBLIC_AUTH_MODE=supabase`, `NEXT_PUBLIC_SUPABASE_URL` (project `mutw…`), `NEXT_PUBLIC_SUPABASE_ANON_KEY` (public anon key), `NEXT_PUBLIC_API_BASE_URL` (the Render service). | Netlify variable list; deploy `6aca67d2…` is context `deploy-preview`, commit `8a02314` |
| Render `sevoai-backend` | One service, free plan, Singapore, builds branch `develop`. Last live deploy: commit `e554d4d` (PR #61 merge), 2026-10-10 12:40Z. PR previews off. | Render service + deploy list |
| Supabase project `mutw…` (name `advisorai`) | 23 migrations applied, last `20261016000001_pin_function_search_path`. | `list_migrations` |

## Mismatches (the preview is PR #62 code; the shared back end and database are older)
1. **Database lacks `20261017000001_document_partial_and_failed_status`.** The cloud DB still has the old document
   status check, and the old `mark_document_unreadable`. PR-version backend code would fail when it tries to set
   `partially_read` or `failed`. The migration has passed CI on a clean local Supabase stack only. It replaces a
   check constraint and a function (additive for existing rows, not destructive), but it **has not been applied** and
   needs explicit owner approval before it is.
2. **Deployed backend is `develop` (`e554d4d`), not PR #62.** It has no `interim_assessment` / `interim_comparison`
   stages, no unreadable-prescription report node, no stage-timing log line, and the old question caps. Anything the
   preview shows about these will be absent, not broken.
3. **n8n:** the workflow set deployed in the owner's n8n was not inspected. The master workflow is meant to be
   data-driven from the backend's stage descriptors, but that was not verified against the live instance.
4. **Render service `updatedAt` is 16:58Z today while its last deploy was 12:40Z:** a settings/env change occurred
   after the last deploy. Its environment was not read; its database target and `ADVISORAI_*` values are unverified.
5. Frontend preview vs older backend: the preview's schemas accept a superset of the old document statuses, so old
   data should still parse. This is expected, not tested against the live service.

## Safe next steps (all need approval where they touch shared resources)
- Apply the one new migration to the existing project (owner approval; show the SQL first).
- Redeploy the existing `sevoai-backend` from the PR branch only after merge or explicit approval.
- Until then, test the PR with the scripted/mock suites (done) rather than through the shared services.
