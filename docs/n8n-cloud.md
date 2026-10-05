# n8n Cloud: importing the AdvisorAI workflows

> Fake/offline provider only, synthetic data only, no provider key. Nothing here deploys the backend.

## Status and prerequisites

| Prerequisite | State (as reported by the operator after a production smoke test) |
|---|---|
| Cloud custom variables `ADVISORAI_API_BASE_URL`, `ADVISORAI_N8N_HMAC_SECRET` (and optionally `ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS`) | Supplied by hand in the Cloud workspace. Custom variables need an n8n plan that includes them. Storing the HMAC secret in an n8n variable remains a recorded security decision, not an approved exception: the self-hosted design keeps n8n free of secrets (`docs/n8n.md`). |
| A public HTTPS backend for `ADVISORAI_API_BASE_URL` | Deployed (Render, fake provider, synthetic-only). |
| Smoke test | A signed start to the production webhook returned HTTP 202 `{"accepted":true}`; the signature check passed; `$vars` access works; the signed-call workflow reached the backend. No provider call was made. |

Facts this is built on, from n8n's documentation excerpts and one observed import (not from a tested Cloud
deployment of these files): `$env` is blocked in Cloud Code nodes and cannot be enabled; `require('crypto')` is
available in Cloud Code nodes; custom variables are read as `$vars.NAME`; Cloud assigned `2gI9R00RYxNRFnD` to the
imported signed-call workflow instead of `advisorai-signed-call`.

## How the workflows read their values (committed, verified on Cloud)

Three Code nodes need deployment values: the master's "Verify signature", the signed-call "Sign and call", and the
fan-out "One item per work item". Each reads them through one small accessor, `cfg('NAME')`: a non-empty n8n custom
variable (`$vars`) wins, otherwise `$env` (self-hosted); a blocked or missing source gives `undefined`, never a throw.
So the same committed files run on self-hosted n8n (environment variables, as before) and on n8n Cloud (custom
variables). A missing value makes verification fail closed (`valid: false`) or stops the call
(`advisorai_env_missing`). The names read are `ADVISORAI_N8N_HMAC_SECRET`, `ADVISORAI_API_BASE_URL` and the optional
`ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS` (default 300 s when unset). No value is ever written into a file.

This replaced the hand edits that were first made in the Cloud editor (`$env` to `$vars`, skew fixed at 300), so the
repository is again the source of truth for what is published. The Cloud workflow ids still differ per tenant and are
set at import time (below), so they cannot live in Git.

## What the build step does

`n8n/tools/cloud_build.py` reads the five **committed, unmodified** files in `n8n/workflows/` and writes Cloud
variants to `n8n/cloud-build/` (git-ignored). It makes exactly one kind of change: every Execute Workflow reference
and the master's `errorWorkflow` setting is rewritten from the repository id to the Cloud id you supply.

Nothing else changes: same nodes, names, connections, stage logic and webhook path. There are no per-specialist
nodes; the 51 specialists stay registry-driven and fanned out dynamically. Mapping keys are the five logical
workflows `master`, `signed`, `stage`, `fanout`, `error` (the repository ids `advisorai-master` and so on are
accepted as aliases). The tool prints no values, reads no secret, and `verify` checks that no direct `$env.NAME`
access remains, that every reference resolves against your id map, and that no secret-shaped literal is in a
generated file.

## Steps

Import leaves first; each Cloud id exists only after its workflow is imported (read it from the URL
`/workflow/<id>`). Ids are identifiers, not secrets.

1. If an earlier import of `advisorai-05-signed-call.json` exists, delete it or leave it unused.
2. `python3 n8n/tools/cloud_build.py build --id signed=<id>` writes the 05 variant (and 10 and 90, which reference
   only 05). Import `n8n/cloud-build/advisorai-05-signed-call.json` through *Import from file*. Note its new id.
3. Re-run `build` with every id you know. Import `advisorai-10-run-stage.json`, note its id.
4. Re-run `build` with `signed` and `stage`. Import `advisorai-20-fanout-stage.json`, note its id.
5. Import `advisorai-90-error-recovery.json` (built in step 3 or later), note its id.
6. Re-run `build` with the ids of `signed`, `stage`, `fanout` and `error` (the master has none yet). Import `advisorai-00-master.json`, note its id.
7. `python3 n8n/tools/cloud_build.py verify --id signed=… --id stage=… --id fanout=… --id error=… --id master=…`
   must print `ok`.
8. Open each workflow in Cloud and confirm the Execute Workflow nodes show their target workflow by name.
9. `python3 n8n/tools/cloud_build.py variables` lists the variable names the workflows read (names only).

If the id of a workflow changes (for example it is re-imported), repeat the build with the new id and re-import
every workflow that references it.

## Not done by this repository

- Creating the Cloud variables or deciding where the HMAC secret lives.
- Publishing (activating) workflows: not needed to inspect the canvas.
- Deploying the backend, or any real provider.

Self-hosted deployment is unchanged: see `docs/n8n.md`.
