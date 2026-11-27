# Gate closure board (CEO, 2026-11-27)

Source: `registry/release_gates.yaml` (20 gates; 5 pass; 15 open; `owner_approval.approved: false`). A gate closes ONLY when evidence exists outside the code and a person edits the registry in a reviewed change. Bots prepare evidence and drafts; they never mark a gate PASS.

## The 15 open gates
| # | Gate | Status | Owner | Evidence that closes it | What the CEO/bots do | What the founder does |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | openai_zdr_approved | EXTERNAL | Founder (OpenAI account) | Written zero-data-retention approval or account record for the org, with the account/org id and date | Draft the exact request and the evidence-record checklist (`docs/production-readiness/16-openai-zdr-evidence-record.md`) | Request it from OpenAI, file the reply (outside git), give me the document id |
| 2 | provider_endpoints_eligible | EXTERNAL | Founder | The provider's current official table showing the two endpoints we use are ZDR-eligible, dated | Look up the public docs, list the endpoints and features we use (`store:false`, no stored objects) | Confirm on the official page, save a dated copy |
| 3 | provider_limits_verified | BLOCKED | Founder | Dashboard record of rate/usage tier and monthly cap | Compute our expected load and budget caps for the request | Screenshot/record from the OpenAI dashboard; set a spend cap |
| 4 | hosting_subprocessor_terms | EXTERNAL | Founder + counsel | Signed or accepted DPA/terms for each sub-processor (OpenAI, Supabase, Render, Netlify, n8n Cloud, Firebase, Google Play, Razorpay if used) with region noted | Build the sub-processor register with links, regions (unverified marked) and what data each sees | Accept/sign each DPA; counsel reviews |
| 5 | preview_backend_isolation | BLOCKED | Founder | A separate backend/database for any non-production build, shown in settings | Write the setup steps and config | Create the second Render service and Supabase project (free tier ok) |
| 6 | dependency_secret_scans | EXTERNAL | Security reviewer | Scan reports (deps, secrets in history, container) with findings triaged | Run what can run here (pip-audit, npm audit, detect-secrets), fix fixable items, write the report | A reviewer signs the report; run the container scan where Docker exists |
| 7 | consent_and_notice | NOT_TESTED | Counsel | Counsel-approved consent screens and privacy notice live in the app | Draft the consent flow and notice text (incl. children, doctor sharing, AI provider, retention) | Counsel approves; you publish |
| 8 | data_rights_workflows | NOT_TESTED | Founder (product owner) | Tested flows: access/export, correction, deletion, consent withdrawal, grievance | Build the missing flows and tests on a branch | Test on a real phone; appoint the grievance officer |
| 9 | sensitive_log_review_hosting | NOT_TESTED | Operations | Review of logs on Render/Supabase/Netlify showing no health data or tokens | Fix known leaks in code (share tokens in request paths), write the review checklist | Review the live dashboards (or give me a Render workspace to read logs) |
| 10 | retention_deletion_backup | EXTERNAL | Founder + counsel | Approved retention schedule + working deletion + backups with a restore test | Draft retention schedule and deletion rules | Approve; paid Supabase plan for backups; rehearse restore on a copy |
| 11 | incident_backup_rollback_rehearsed | NOT_TESTED | Operations | A recorded rehearsal: backup, restore, rollback of a deploy, incident drill | Write the runbook and rehearsal scripts | Run the rehearsal and record the outcome |
| 12 | independent_security_test | NOT_TESTED | Security reviewer | An external penetration test report with fixes | Prepare the scope pack and a pre-test self-assessment | Hire a tester (paid) |
| 13 | legal_regulatory_review | EXTERNAL | Counsel | Written legal opinion (DPDP, CDSCO, NMC advertising, telemedicine, consumer rules) | Lawyer brief is ready (49 questions) | Engage counsel |
| 14 | clinical_validation | NOT_TESTED | Clinical lead | Doctor-rated review results under the protocol, fixes done | Packets, protocol, scorer ready | Recruit doctors, sign agreements |
| 15 | registered_clinician_oversight | NOT_TESTED | Clinical lead | A named registered doctor with the oversight role and sign-off | Safety Case ready for sign-off | Appoint the clinical lead |
| 16 | modality_validation | NOT_TESTED | Clinical lead | Validation per input type (typed text, PDF, photo) | Plan per modality; photos need the on-device privacy work or a scrubbing step first | Doctors review per modality |

(The registry lists 15 open gates plus 5 passing; the table splits modality validation out, so the count is 16 here because `registered_clinician_oversight` and `clinical_validation` are separate rows: 16 rows, 15 distinct open ids plus `owner_approval`. Passing: repository_private, preview_frontend_guard, server_side_gate_enforcement, content_security_policy.)

## Shortest critical path
1. Counsel engaged (gates 4, 7, 10, 13) and OpenAI evidence requested (gates 1, 2, 3): start today, longest lead times.
2. Doctors recruited (gates 14, 15, 16): 4 to 6 weeks after agreements.
3. Code and documents that bots can finish in days: gates 6, 8, 9 (partial), 11 (runbook), 7 and 4 (drafts).
4. Photos: no real photos until the on-device redaction v1 or a scrubbing step exists (gate 16).
5. Final reviewed change: edit `registry/release_gates.yaml` only with evidence ids and a named approver, then switch the server to real-data mode.

## Rule
No gate is marked PASS by a bot or by me without evidence. If you want a gate closed faster, the way is to get the evidence faster.
