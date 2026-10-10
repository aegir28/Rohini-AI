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

## Update 2026-10-10 (later): closeout checks
- **Secret scan, history:** `detect-secrets` (27 detectors: entropy, keyword, private-key, basic-auth, JWT) over every line ADDED in
  any commit on any branch (120,488 lines): 772 raw findings, 741 of them npm lockfile `integrity` hashes. The other 31 were
  reviewed with values masked: test literals (`hunter2`, `sk-` + repeated characters, a PEM header in a redaction test), the
  well-known local Supabase default login in CI, placeholders and alphabets. **No real credential identified.** Limits: not
  gitleaks/trufflehog (their download is blocked here), no live-credential verification, deleted/unreachable objects not scanned.
  If a real secret is ever found: revoke/rotate first, then remove from history; a private repo does not erase past clones.
- **npm audit (9, build-time only), exact paths:** `shadcn` (CLI, used only for one CSS import) -> `@shadcn/registry`/`ts-morph`
  -> `fast-glob` -> `micromatch` -> `braces@3.0.3`; `eslint-config-next` -> `fast-glob` (same tail); `next@15.5.27` bundles
  `postcss@8.4.31` (XSS in `</style>` stringify; source-map path read). **No safe fix exists today:** `braces` 3.0.3 is the latest
  release and is inside the vulnerable range; the proposed fixes are `shadcn@1.0.0` (a downgrade across majors) and `next@16.4.0`
  (a major upgrade). A `next.postcss` override did not take effect with the current lockfile, and I reverted the attempt
  (`package.json` and lockfile are unchanged). None of this is shipped to the browser. Revisit with a planned Next 16 upgrade.
- **Container scan:** not run. No Docker daemon in this environment and no scanner could be downloaded. Static read of
  `backend/Dockerfile`: slim base, locked dependencies, non-root `USER`, healthcheck. CI builds the image only.
- **CSP in HTTP + Supabase mode (mocked origins):** built with the real production-style variables pointed at local mock servers.
  `connect-src 'self'` plus exactly those two origins; the app's own sign-in POSTed to the configured auth origin; an in-page
  request to an unconfigured origin was blocked and never reached that server. 2 CSP console messages were recorded; they are
  consistent with the deliberate probe (not separated by timing). `unsafe-inline` for scripts remains (see next.config.ts).
- **n8n "HMAC Debug Scratch" (read-only):** inactive, 2 nodes (manual trigger + one Code node), no webhook, not referenced by
  any of the five AdvisorAI workflows. The Code node reads the HMAC secret variable and returns only `defined`, `length` and
  `whitespace` flags, not the value; but a manual run would record the secret's length in execution data. Recommendation: delete
  after your approval (nothing depends on it). Not deleted.
- **Supabase leaked-password protection (owner action):** the organisation is on the **Free** plan. To the best of my
  knowledge (not verified from official docs here) the leaked-password check is a Pro-plan feature, so enabling it likely needs
  an upgrade. Steps if/when approved: Dashboard -> Authentication -> Providers/Attack protection (wording varies by version) ->
  "Prevent use of leaked passwords". Effect: sign-ups and password changes using a password found in the HaveIBeenPwned
  database are rejected; existing users are not forced to change. Not changed.
- **Plan findings that matter for a health pilot (to verify in each dashboard):** Supabase **Free** (no managed backups or
  point-in-time recovery to my knowledge; projects pause after inactivity), Render **free** web service (spins down when idle,
  single instance, no SLA). Neither is suitable for real patient data without paid, contractually covered tiers.
- **Regions seen in metadata:** Supabase `ap-northeast-1` (Tokyo), Render Singapore, Netlify functions `us-east-2`. Cross-border
  transfer is therefore real, not hypothetical: a point for counsel.
- **Hosting logs (sample only):** Render, text search for four clinical terms over the retained window: 1 line, a violation
  *code* (`definitive_diagnosis`), no content. Supabase log sources and counts only (no message bodies read). Not a full review.
