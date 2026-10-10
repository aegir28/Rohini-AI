# 14. Security and workflow status (2026-10-10, commit under review)

| Item | Status | Evidence / gap |
|---|---|---|
| Repository visibility | PASS_WITH_EVIDENCE | `aegir28/sevoai` private; sole collaborator is the owner (admin) |
| Git-history secret scan | partial | regex scan over all history (6 key/URL/PEM patterns + JWTs): 8 hits, all synthetic test literals (e.g. redaction tests, `hunter2`); 0 JWT-shaped strings. Not an entropy scanner; no dedicated tool (gitleaks/trufflehog) ran. |
| Backend dependency scan | PASS_WITH_EVIDENCE | `pip-audit` on the locked dev+runtime set: no known vulnerabilities |
| Frontend dependency scan | open | `npm audit --omit=dev`: 9 (8 high, 1 moderate), all in build-time tooling (`shadcn` CLI chain: braces, micromatch, fast-glob, ts-morph; PostCSS bundled in `next`). Not shipped to the browser. Fix = upgrade `next`/`shadcn`; not done in this pass (lockfile change needs CI) |
| Container scan | NOT_TESTED | no scanner available here (backend-image CI only builds) |
| CSP | PASS_WITH_EVIDENCE (with a stated residual) | `next.config.ts`; `script-src` keeps `'unsafe-inline'` (prerendered Next pages), no `unsafe-eval`; 0 violations on 5 pages in mock mode; not exercised in http/Supabase mode |
| Direct-request bypass of the gate | server-side | startup validators + DB `is_synthetic` constraints + per-call gateway refusal; **but** the shared backend/Supabase accept direct requests from anyone with an account (synthetic only) |
| Supabase advisors (security) | 2 notices | `reference_chunks` RLS enabled with no policy (intended: no app access); leaked-password protection is **disabled** (owner setting; recommend enabling) |
| n8n | inspected read-only | 5 active AdvisorAI workflows (updated 2026-10-07) plus an inactive "HMAC Debug Scratch" (recommend deleting after review). The master workflow is data-driven (stage list comes from the backend, no hard-coded stage ids), verifies an HMAC signature, so it is compatible with the 16-stage graph. 24 smoke tests need a local n8n binary and a test DB: **not run** |
| Hosting-log review | NOT_TESTED | no log access beyond service metadata |
| Backup/restore, rollback drill | NOT_TESTED | not allowed against the shared project; no staging |
| Independent penetration test | EXTERNAL_REVIEW_REQUIRED | scope: auth + RLS isolation (IDOR across cases/documents/reports/PDF), signed-URL storage access, HMAC endpoints, upload parsing (PDF/image), prompt-injection through documents, rate limiting, CSP, secrets in bundles |
| Consent capture | partial | consent timestamp stored at sign-up (`/me`); draft wording only |
| Case deletion | implemented | deletes files then rows, audited |
| Data export / correction / account deletion / withdrawal / complaint workflow | NOT built | needs design with counsel; no fake controls added |
| Clinician workflow | NOT built | needs roles, credential verification process, schema, audit, amendment history; owner/clinical decisions first |
