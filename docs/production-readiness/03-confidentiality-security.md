# 3. Repository confidentiality, security, access control

## Repository visibility — updated: now private (history scan outstanding)
_Update 2026-10-10 later: the repository was renamed `aegir28/sevoai` (same id 1401454345) and the GitHub API reports `private: true`. The text below describes the earlier public state; the history secret scan and collaborator review remain open._

### Earlier finding (public)
`aegir28/advisorai` is **public** (GitHub API `visibility: public`, `private: false`, 2026-10-10). Backend code, prompts,
specialist registry, workflows and infrastructure notes are readable by anyone. The confidentiality requirement is
**not met**. Making it private was not done from this session (no tool and an owner decision with CI/Render
integration consequences). Owner steps: Settings → General → Danger Zone → Change visibility → Private; then re-check
that Render and GitHub Actions integrations still authenticate; review collaborators. Existing clones, forks
and caches are not erased. History secret review was not performed in this session: run a full-history secret scan
(repo guard + CI covers the working tree) and rotate anything found, without publishing it.

## What a browser user can see regardless
Frontend code and network calls are inspectable; confidentiality rests on server-side authorisation, not hidden routes.
`next.config` does not enable production source maps (default off). Public env vars are limited to API base URL,
Supabase URL and the public anon key (build variables of the app).

## Implemented controls (evidence in repo)
| Control | Evidence |
|---|---|
| RLS + per-user session; other users' resources return the same 404 | `docs/security.md`; CI database/integration tests |
| Private storage, signed URLs | `docs/security.md` |
| HMAC-signed orchestrator calls | `app/api/internal_orchestrator.py` |
| Security headers (nosniff, HSTS, frame, referrer, permissions) | `app/core/security.py`, `frontend/next.config.ts` (website dev build); the app sets its policy in a meta tag |
| Secrets only in environment; repo guard | `scripts/repo_guards.py` |
| Output lint (no directive medical language) | `docs/security.md` |
| De-identification before provider calls; address rule narrowed (verb "address" no longer redacted; "Address:"/"resident of" still are) | `test_deidentify.py` |
| Stage timing logs: run id, stage, code, ms only | `test_stage_timing.py` |
| Fail-closed real-data gate | `app/ai/privacy_gate.py` |

## Not done / not tested
Content-Security-Policy (risk of breaking Next inline scripts; needs staging test); independent penetration test;
dependency and container scans; IDOR tests beyond those in CI; rate limiting at the edge; session-replay/analytics
review (none found in the repo, hosting not reviewed); incident drills.
