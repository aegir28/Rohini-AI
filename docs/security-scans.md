# Security scans

Two workflows. `security-scans` (every PR into `develop`, every push to `develop`, weekly): `gitleaks` over the full git
history. `dependency-audits` (a PR into `develop` or a push to `develop` that changes `backend/pyproject.toml`,
`backend/uv.lock`, `frontend/package.json` or `frontend/package-lock.json`; weekly; by hand): `pip-audit` on the locked
backend dependencies and `npm audit` on the frontend production dependencies. The audits read only the lockfiles, so they
are skipped when nothing they read changed; the weekly run catches advisories published later. `trivy` on the backend image
is not added yet.

## Known and accepted (as of this change)
`npm audit fix` applied (updated `@modelcontextprotocol/sdk`). Still open, 8 high + 1 moderate, none critical:
- `next` bundles `postcss <= 8.5.22`: fixed only by a Next.js major upgrade (`npm audit fix --force`); build-time CSS
  parsing, not reachable by request data. Revisit at the next Next.js upgrade.
- `braces` / `micromatch` / `fast-glob` through `shadcn` and `@ts-morph`: a code-generation CLI used on a developer
  machine, never shipped. Remove the CLI from `dependencies` into `devDependencies` when convenient.

The CI step prints the high ones and fails only on critical, so a new critical advisory blocks a PR.
`pip-audit` and `gitleaks` could not be run in the build sandbox (no network tooling); their first CI run may report
findings that need triage.
