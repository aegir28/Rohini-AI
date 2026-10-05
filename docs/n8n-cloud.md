# n8n Cloud: importing the AdvisorAI workflows for canvas inspection

> **Purpose: visual inspection of the orchestration on the n8n Cloud canvas. Not production execution.** Fake/offline
> provider only, synthetic data only, no provider key. Nothing here deploys the backend.

## Status and prerequisites (blocked until you supply them by hand)

| Prerequisite | State |
|---|---|
| Cloud custom variables `ADVISORAI_API_BASE_URL`, `ADVISORAI_N8N_HMAC_SECRET`, `ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS` | **Not supplied. A Cloud deployment prerequisite.** Custom variables need a plan that includes them (Pro or Enterprise per n8n's documentation). Storing the HMAC secret as an n8n variable is **not** decided or approved by this repository: the self-hosted design keeps n8n free of secrets (`docs/n8n.md`). Until it is decided, the workflows import and display, but a run cannot be signed. |
| A public HTTPS backend for `ADVISORAI_API_BASE_URL` | **None exists.** Needed only to execute a run, not to look at the canvas. |

Facts this is built on, from n8n's documentation excerpts and one observed import (not from a tested Cloud
deployment of these files): `$env` is blocked in Cloud Code nodes and cannot be enabled; `require('crypto')` is
available in Cloud Code nodes; custom variables are read as `$vars.NAME`; Cloud assigned `2gI9R00RYxNRFnD` to the
imported signed-call workflow instead of `advisorai-signed-call`.

## What the build step does

`n8n/tools/cloud_build.py` reads the five **committed, unmodified** files in `n8n/workflows/` and writes Cloud
variants to `n8n/cloud-build/` (git-ignored). It makes exactly two kinds of change:

1. `$env.ADVISORAI_*` becomes `$vars.ADVISORAI_*`.
2. Every Execute Workflow reference and the master's `errorWorkflow` setting is rewritten from the repository id
   to the Cloud id you supply.

Nothing else changes: same nodes, names, connections, stage logic and webhook path. There are no per-specialist
nodes; the 51 specialists stay registry-driven and fanned out dynamically. Mapping keys are the five logical
workflows `master`, `signed`, `stage`, `fanout`, `error` (the repository ids `advisorai-master` and so on are
accepted as aliases). The tool prints no values, reads no secret, and `verify` checks that no `$env` remains, that
every reference resolves against your id map, and that no secret-shaped literal is in a generated file.

## Steps

Import leaves first; each Cloud id exists only after its workflow is imported (read it from the URL
`/workflow/<id>`). Ids are identifiers, not secrets.

1. Delete the stale import of `advisorai-05-signed-call.json` (it still contains `$env`) or leave it unused.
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
