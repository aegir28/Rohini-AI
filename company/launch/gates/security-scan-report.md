# Security scan report: gate `dependency_secret_scans`

Prepared by: engineering bot, 2026-11-27, branch `claude/gate-security-evidence`, base `origin/develop`.
Status: **DRAFT EVIDENCE. This gate is NOT closed.** A security reviewer must read, re-run and sign this report, and a
container scan must be run where a Docker daemon exists. Nothing here edits `registry/release_gates.yaml`.
Data: synthetic only. No secret value is printed in this report (matches are redacted; test fixtures are described, not quoted).

## 1. Summary

| Area | Tool (version) | Before | After this branch | Remains |
|---|---|---|---|---|
| Backend Python (locked, 34 packages incl. transitive) | pip-audit 2.10.1 via uv 0.11.32 | 1 (opentelemetry-api CVE-2026-126360) | **0** | none |
| Frontend npm, production tree | npm audit (npm 10.9.9 and 11) | 8 (1 high, 7 moderate) | **2** (1 high, 1 moderate) | `next` bundles `postcss 8.4.31` (see 2.2) |
| Frontend npm, all deps incl. dev | npm audit | 15 (1 high, 14 moderate) | **2** (same two) | same |
| Mobile npm, production tree | npm audit --omit=dev | 0 | **0** | none |
| Mobile npm, all deps incl. dev | npm audit | 10 (1 critical, 3 high, 6 moderate) | **7** (1 critical, 3 high, 3 moderate) | all inside dev-only `@capacitor/assets` (see 2.3) |
| Secrets, git history (all refs, 634 commits with diffs; repo has 809 commits incl. merges; unshallowed first) | gitleaks 8.28.0 | n/a | 19 matches | **0 real** (19 false positives, see 3) |
| Secrets, working tree | gitleaks 8.28.0 dir mode | n/a | 17 matches | **0 real** |
| Secrets, working tree, second tool | detect-secrets 1.5.0 | n/a | 66 matches | **0 real** (test strings, i18n text, config `env(...)` references, prompt hashes) |
| Secrets, regex over the full patch history (24 MB) | own patterns, see 3.3 | n/a | 8 pattern hits | **0 real** |
| Licences, production deps | pip-licenses, license-checker-rseidelsohn | n/a | no AGPL; **2 items for counsel** | see 4 |
| Dockerfile review (manual, no daemon, no scanner) | manual | n/a | 0 secrets, non-root OK | 2 recommendations (5) |
| Container image scan (trivy/grype) | not run | | | **not done** (no Docker daemon; a scanner download was refused by the sandbox). Do it in CI or on a machine with Docker. |

Severity counts come from each tool's own rating (npm: critical/high/moderate; pip-audit gives no severity).

## 2. Dependency findings and triage

### 2.1 Backend (pip-audit)
Commands:
```
cd backend
uv export --locked --no-hashes --no-emit-project -o req.txt      # the same input the CI job uses
uvx pip-audit -r req.txt --disable-pip --no-deps
```
| Package | Finding | Triage | Action |
|---|---|---|---|
| opentelemetry-api 1.45.1 | CVE-2026-126360, fixed in 1.45.2 | real (transitive of fastapi), patch release | **fixed**: `uv lock --upgrade-package opentelemetry-api` -> 1.45.2 (only `backend/uv.lock` changed); pip-audit now "No known vulnerabilities found". |

Tests after the bump: `tests/unit` full run, result in section 7. Note `--no-deps` means pip-audit trusts the lockfile; the
lockfile has no hashes in this export (CI uses the same form). Recommendation: export with hashes in CI.

### 2.2 Frontend (npm audit, lockfile `frontend/package-lock.json`)
Commands: `npm audit --json`, `npm audit --omit=dev --json` (before and after). `npm audit fix` crashed in npm 10.9.9
(`Cannot read properties of null (reading 'edgesOut')`, an arborist bug triggered by peer sets of the new vitest); the
install was therefore done with `npx npm@11 install`. The lockfile diff is larger than the version bumps because npm 11
rewrote some metadata; tests, typecheck and lint were re-run (section 7).

| Package | Finding | Triage | Action |
|---|---|---|---|
| next 15.5.28 | several moderate advisories (e.g. GHSA-7qx7-33qx-rqx2 SVG rejection bypass in image optimisation, GHSA-f3mh-rxg3-f5g2 cookie exposure via internal header) | real, patch release available | **fixed**: pinned `next` 15.5.29 (same minor). The advisory on `next` that remains is the postcss dependency chain below. |
| postcss 8.4.31 (bundled inside next, "<=8.5.22"): stringify XSS, sourceMappingURL file read (GHSA-qx2v-qp2m-jg93, GHSA-6g55-p6wh-862q and two more) | high | **accept with reason, list as to-do**: runs only at build time on our own CSS; attacker-controlled CSS or source maps never reach it; nothing in the shipped app parses CSS. Not fixable without a Next.js major (npm offers `next@16.4.6`, a breaking change). An `overrides` entry for next's own postcss was tried and npm refused it (stale nested lock entry), so it was removed. | Next 16 upgrade: **major, not done**. |
| hono <=4.13.15 and @hono/node-server 2.0.0-2.1.5 (moderate; path-handling and validator advisories) | via `shadcn` -> `@modelcontextprotocol/sdk`; shadcn is a code-generation CLI, its server code never runs in the app | real but unreachable | **fixed** by `npm update` (hono and @hono/node-server to current patch). |
| minimatch 10.x via `@ts-morph/common` and `@typescript-eslint/typescript-estree` (GHSA-g3hv-75wg-m249, DoS by glob amplification) | moderate, build/dev tooling only | **fixed** with scoped `overrides` to `^11.0.9` (two entries in `frontend/package.json`); lint, typecheck, tests, all pass. |
| vitest / @vitest/mocker <=4.1.11 (code injection through manual mock registration, Windows path traversal) | moderate, test runner, never shipped | **fixed**: `vitest ^4.1.12`. |
| shadcn, ts-morph, @ts-morph/common, @typescript-eslint/* (derived from the above) | moderate | cleared by the above | none |

`shadcn` is listed under `dependencies` but only its CLI and `shadcn/tailwind.css` (a CSS import in `globals.css`) are used. Moving
it to `devDependencies` is cosmetic for `npm audit --omit=dev`; not done, because the hosting build must keep it available.

### 2.3 Mobile (npm audit, `mobile/package-lock.json`)
Production dependencies (`@capacitor/android|core|splash-screen|status-bar`): **0 findings**.
`npm audit fix` (non-breaking) took the full tree from 10 to 7. What remains, all under the dev-only icon/splash generator
`@capacitor/assets@3.0.5` (never bundled into the APK/AAB; it runs on a developer machine and reads our own asset files):

| Package | Severity | Triage |
|---|---|---|
| tar <=7.5.20 (via assets -> @capacitor/cli 5.x -> tar 6.2.1): arbitrary file write by crafted archive | **critical** (tool rating) | accept with reason: dev-time only, only processes archives we choose, not our CI release path. Fix = `@capacitor/assets@4.0.0` (**major**), not done; listed to-do. |
| sharp <=0.35.5-rc.1 (libvips/libheif advisories, image parsing) | high | dev-time only, parses our own icons. Same fix. |
| @capacitor/assets, @capacitor/cli (old nested 5.x) | high | same chain. |
| glob, minimatch, rimraf | moderate | same chain. |

Not scanned: Android Gradle dependencies and the Play Console pre-launch report (needs the Android toolchain; reviewer to run
OWASP dependency-check or Play's report).

## 3. Secret scan

### 3.1 Commands
```
git fetch --unshallow origin                         # the clone was shallow; 809 commits after
gitleaks git --redact --no-banner -r gl-history.json .       # v8.28.0, default ruleset, all refs incl. 149 remote branches
gitleaks dir --redact --no-banner -r gl-tree.json .          # working tree
detect-secrets scan --exclude-files 'node_modules|package-lock.json|uv.lock|\.next' .      # v1.5.0
git log --all -p -U0 > allpatch.txt                  # then the regex pass in 3.3
```
Reproduction note: gitleaks binary came from its public release page; the CI workflow `security-scans` already runs gitleaks-action over full history.

### 3.2 Triage of gitleaks (all `generic-api-key`, entropy 3.5 to 5)
| Where (file, count) | What the line is | Verdict |
|---|---|---|
| supabase/tests/database/36_confirmed_case_file.test.sql (6, history) / same file (6, tree) | pgTAP fixtures: fact keys such as `medicine_0123456789`, a literal "not-a-real-token" string | false positive (synthetic test data) |
| frontend/src/__tests__/family/confirmed-case-file.test.tsx (3), frontend/src/mocks/mock-api.ts (3) | mock fact `key:` fields with sample medicine/condition labels | false positive |
| frontend/src/__tests__/family/clinic-billing.test.tsx (1) | mocked purchase token `tok-123456789` | false positive |
| frontend/src/features/settings/preferences.ts, components/help/rate-prompt.tsx, components/nearby/first-run-prompt.tsx (3) | browser localStorage key names (`advisorai.prefs.v1`, ...) | false positive |
| supabase/tests/database/06_orchestration.test.sql (1) | idempotency key literal `other-key-123456` | false positive |
| backend/tests/unit/test_security_middleware.py (1) | `audit_ip_hmac_secret="0123456789abcdef..."` test setting | false positive (obvious test value) |
| backend/tests/unit/test_log_hygiene.py (1, history only, file no longer in the tree) | a random-looking share-token fixture used to prove tokens are redacted from logs | false positive (synthetic) |

Result: **0 real secrets, 0 rotations needed.** 17 of the 19 history matches still exist in the tree; they are fixtures. Suggest a
`.gitleaksignore` with these fingerprints so CI stays quiet (not added: changes scanner behaviour, reviewer's call).

### 3.3 detect-secrets and regex pass
detect-secrets: 66 matches (Secret Keyword, Hex High Entropy String, JSON Web Token, Basic Auth Credentials). Sampled and classified by file:
test files with fake credentials and `hunter2`-style redaction fixtures; i18n sentences containing the word "password";
`supabase/config.toml` lines that are `env(NAME)` references or comments (no values); `registry/prompts.yaml` sha256 content hashes (18);
`scripts/supabase-pooler-url.sh` building a URL from variables; a JWT-shaped string in `test_jwt_verifier.py` that is an invalid-token test ("eyJ..." garbage). **0 real.**

Own regex pass over every added line in the whole history (`sk-`, `AIza`, `rzp_live|test_`, PEM header lines, three-part JWTs, `ghp_`, `AKIA`, `xox*`, age secret keys, `postgres://user:pass@host`):
8 hits, all reviewed: 4 are URL slugs or words inside knowledge-file prose that contain the letters "sk-", 2 are an `sk-or-v1-TEST-...` test placeholder (removed and re-added in a test file), 2 are PEM private-key header lines inside a test string that proves keys are redacted (a header only, no key body); `postgres://app_backend:hunter2@...` appears only in redaction tests.
Tracked files matching `.env`, `*.pem`, `*.key`, keystores: only `*.env.example` (3). `.gitignore` excludes `.env*` except examples; Android signing reads an untracked `keystore.properties`. `scripts/repo_guards.py` secrets guard passes.
Limits: pattern based scans cannot find a secret with no recognisable shape; the age public key and Supabase project ref in docs are public identifiers, not secrets. Secrets pasted in the founder's chats, mail or dashboards are outside git and outside this scan.

## 4. Licence check (production dependencies)
Commands: `pip-licenses` in a venv built from `uv export --no-dev`; `npx license-checker-rseidelsohn --production` in `frontend/`; mobile prod deps are Capacitor (MIT).
* Backend (34 runtime packages): MIT or MIT-style 17, BSD-3 11, Apache-2.0 or dual 4, PSF 2, MPL-2.0 1 (certifi, file-level copyleft, unmodified: fine), MIT-CMU 1 (Pillow). **No AGPL, no GPL, no non-commercial** at the Python package level.
* Frontend production tree (350 packages): MIT 297, ISC 21, Apache-2.0 10, BSD 13 (2-clause and 3-clause), BlueOak 3, 0BSD 2, CC-BY-4.0 1 (caniuse-lite data), UNLICENSED 1 (our own package). No AGPL/GPL.

Flags for counsel (not blockers I can decide):
1. **pillow-heif 1.8.0 binary wheel: bundled `libx265` is GPL-2.0, `libheif` and `libde265` are LGPL-3.0.** The wheel's own `LICENSES_bundled.txt` says "License for pillow-heif binary wheels: GPLv2, due to base library licenses". The Python package is BSD-3, but the Linux wheel installed into the Render image ships GPL code. We run a hosted service and do not distribute the image, which usually does not trigger GPL distribution duties, but the Android/desktop distribution of this backend is not planned either; counsel should confirm. Options if counsel objects: convert HEIC on the device or drop server-side HEIC support (`backend/app/ai/image_convert.py`), or build libheif without x265 from source.
2. **gsap 3.12.5** (frontend, `MIT*`): licence is the vendor's "Standard no-charge licence" (not OSI/MIT) with use restrictions (it forbids use in tools that compete with the vendor's visual animation builders). Our use is page animation; counsel to confirm, or replace with `framer-motion` (already a dependency).
3. `sharp` libvips (LGPL-3.0) via `@img/sharp-libvips-*` (Next image optimisation): dynamic native library, standard LGPL use, note for the third-party notices screen.
Not checked: Android Gradle libraries, fonts, image assets, the knowledge-base sources' own licences (separate content review).

## 5. Dockerfile review (`backend/Dockerfile`, manual; no Docker daemon here)
| Check | Result |
|---|---|
| Secrets baked in | none. No `ENV` secret, no `ARG` secret; secrets arrive at run time (render.yaml has every secret `sync: false`). `.dockerignore` excludes `**/.env`, `**/.env.*`, `.git`, tests, docs, frontend, supabase. Only `backend/app`, `workflows`, `registry`, `knowledge` are copied. |
| Non-root user | **yes**: `useradd --system --uid 10001 --no-create-home advisorai`, `USER advisorai` before `CMD`. CI job `backend-image` also asserts `uid != 0`. |
| Multi-stage, no build tools in final image | yes (uv only in the build stage). |
| Base image pinned | **partly**: `python:3.12-slim` and `ghcr.io/astral-sh/uv:0.12.22` are pinned by tag, not by digest. **Recommendation:** pin both by `@sha256:` digest and let Dependabot/renovate bump them; tags can be re-pointed. |
| Lockfile install | `uv sync --locked --no-dev` (reproducible). |
| Healthcheck | present, liveness only. |
| `--forwarded-allow-ips` | defaults to 127.0.0.1; render.yaml sets `10.0.0.0/8`. Never `*`. Reviewer to confirm Render's proxy range. |
| Writable FS / read-only root | not set (host feature); recommendation only. |
| Package updates | the slim base ships OS packages as of build date; no `apt-get upgrade`. A scanner run (trivy/grype) is needed to know the OS-package CVE count: **not done**. |
Other supply-chain notes: GitHub Actions in `.github/workflows` are pinned by major tag (`@v4`), not by commit SHA.

## 6. What remains (for the reviewer and founder)
1. Reviewer signs this report; re-runs the commands in a clean environment; decides on the accepted items.
2. Container scan on the built image (CI with Docker): trivy or grype, OS and Python layers.
3. Next.js 16 major upgrade (clears `postcss` high) and `@capacitor/assets` 4 (clears mobile dev-only critical/high): both are **major**, listed, not done.
4. Counsel: pillow-heif GPL-2 bundle and gsap licence (section 4).
5. Android dependency scan; hash-pinned export for pip-audit; SHA-pin Actions; digest-pin base images; optional `.gitleaksignore`.
6. CI note: `.github/workflows/security-scans.yml` passes `--audit-level=critical` for npm; the reviewer may want `high` once Next 16 lands.
7. `docs/security-scans.md` still says pip-audit and gitleaks could not be run; it should be updated after review (not edited here to keep the evidence in one place).

## 7. Tests run after the dependency changes
* Frontend: `npm run typecheck` clean; `npm run lint` clean; `npm test`: 126 files, 1208 tests passed.
* Mobile: `npm run check` passed.
* Backend `tests/unit` (full, after the opentelemetry bump): 4193 passed, 2 failed in 20 min. The two failures: the pre-existing one below, and `test_repo_guards.py::test_the_real_repository_is_clean`, which was caused by this report quoting a PEM header line; reworded, guard now passes (`scripts/repo_guards.py` ok). Backend integration tests need a configured database and were not run here.
* `python3 scripts/repo_guards.py`: ok (naming, secrets, ai-boundary, cloud-deploy, db-backup, n8n).
* Pre-existing failure, not caused by this branch: `tests/unit/test_evaluation_gates_and_new_metrics.py::test_the_current_pipeline_passes_its_own_gates` fails identically on the untouched `develop` lockfile (report reading-level gate, `section_1_above_limit`). Reported, not fixed here.
