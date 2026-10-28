# Rohini AI production-readiness package

Status date: 2026-10-10. Scope: PR #62 (`feat/routing-speed` → `develop`). **Nothing here certifies clinical, legal,
contractual or security approval.** A document in this folder that lists a control is evidence only where it says
`PASS_WITH_EVIDENCE` and names the evidence. Real-patient processing stays disabled.

| File | Contents |
|---|---|
| [01-intended-use-and-architecture.md](01-intended-use-and-architecture.md) | Intended use, exclusions, pipeline, 51 specialists + Interim Doctor, change control |
| [02-data-providers-and-zdr.md](02-data-providers-and-zdr.md) | Data inventory, processors, retention/deletion, OpenAI ZDR audit, provider limits |
| [03-confidentiality-security.md](03-confidentiality-security.md) | Repository visibility, backend confidentiality, threat model, control matrix |
| [04-legal-regulatory.md](04-legal-regulatory.md) | DPDP, NMC/telemedicine, CDSCO software guidance: status and open questions |
| [05-clinical-validation.md](05-clinical-validation.md) | Accuracy metrics, validation plan, pilot design, what is NOT yet shown |
| [06-operations-performance.md](06-operations-performance.md) | Timing, benchmark, incidents, backup/restore, rollback |
| [07-risk-register.md](07-risk-register.md) | Risks with severity, mitigation, owner role |
| [08-environment-and-version-audit.md](08-environment-and-version-audit.md) | Historical Netlify/Render/Supabase audit (the website host is gone: the frontend is now the Android app), version mismatches |
| [09-modality-support-matrix.md](09-modality-support-matrix.md) | Medical File & Modality Support Matrix |
| [10-demo-wording-audit.md](10-demo-wording-audit.md) | Demo-wording classification |
| [11-real-data-workflow-map.md](11-real-data-workflow-map.md) | Service-by-service workflow, preview isolation, release gate |
| [12-migration-review-20261017000001.md](12-migration-review-20261017000001.md) | Full SQL, findings, hazards, recovery (NOT applied) |
| [13-provider-endpoint-inventory.md](13-provider-endpoint-inventory.md) | Provider endpoints, ZDR distinctions, owner-only checks |
| [14-security-and-workflow-status.md](14-security-and-workflow-status.md) | Scans, CSP, n8n, workflows status |
| [15-patient-rights-and-clinician-workflow.md](15-patient-rights-and-clinician-workflow.md) | Consent, data rights and clinician workflow: gaps and decisions needed |
| [16-openai-zdr-evidence-record.md](16-openai-zdr-evidence-record.md) | OpenAI ZDR: what is verified, exact missing evidence |

## Launch-gate matrix (statuses: `PASS_WITH_EVIDENCE`, `BLOCKED`, `EXTERNAL_REVIEW_REQUIRED`, `NOT_TESTED`)

| # | Gate | Status | Evidence / remaining action | Owner role |
|---|---|---|---|---|
| 1 | 51 specialists + Interim Doctor (Pass A before fan-out, Pass B with 51 records) | PASS_WITH_EVIDENCE (synthetic, scripted models) | `tests/unit/test_interim_doctor.py`, `test_workflow_config.py`; live-model behaviour NOT tested | Engineering |
| 2 | Evidence fidelity and report quality | PASS_WITH_EVIDENCE for the scripted regression suite only | provenance, salvage, five-case regression, unreadable-prescription tests; not clinical proof | Engineering + clinical reviewer |
| 3 | Clinician-led accuracy evaluation | NOT_TESTED | no clinician reference set exists; see 05 | Clinical lead |
| 4 | Integrated browser validation | PASS_WITH_EVIDENCE for the visual report at 390/768/1100 px (earlier commit); re-run needed on final build | see section D of the report | Engineering |
| 5 | Document states + prescription safety | PASS_WITH_EVIDENCE locally; DB constraint/pgTAP only in CI | `test_document_states.py`, `test_unreadable_prescription.py` | Engineering |
| 6 | Public website + patient workflows | BLOCKED for launch: pages added with owner details unresolved; no clinician workflow, no data-export/correction flow | owner inputs in 04/05 | Product owner |
| 7 | Backend repository confidentiality | PASS_WITH_EVIDENCE (partial): repository is now **private** as `aegir28/sevoai` (GitHub API, 2026-10-10); git-history secret scan and collaborator review not done | see 03 | Repository owner |
| 8 | API auth + patient isolation | PASS_WITH_EVIDENCE in CI database job per `docs/security.md`; no independent test | CI job logs | Engineering / Security reviewer |
| 9 | Sensitive-log protection | PASS_WITH_EVIDENCE for code paths reviewed (fixed codes, stage timing has ids/numbers only); hosting logs NOT reviewed | `test_stage_timing.py` | Engineering |
| 10 | Retention, deletion, backup | EXTERNAL_REVIEW_REQUIRED: case delete removes files + rows; backup expiry and provider retention unverified | 02 | Owner + counsel |
| 11 | OpenAI ZDR / provider eligibility | BLOCKED: not approved; project holds no ZDR record | 02 | Owner (OpenAI account) |
| 12 | Hosting + subprocessors | EXTERNAL_REVIEW_REQUIRED: Render, Supabase, n8n agreements not reviewed | 02 | Owner + counsel |
| 13 | Legal / regulatory | EXTERNAL_REVIEW_REQUIRED | 04 | Counsel |
| 14 | Clinical oversight + validation | NOT_TESTED / EXTERNAL_REVIEW_REQUIRED | 05 | Clinical lead |
| 15 | Security testing + independent review | NOT_TESTED (no pen-test, no dependency/container scan run here) | 03 | Security reviewer |
| 16 | Provider limits + performance | BLOCKED: 60 rpm / 4 concurrent unverified; no live-run timing | 06 | Owner |
| 17 | Monitoring, recovery, incident response | NOT_TESTED (no restore drill; documented only) | 06 | Operations |
| 18 | Final-commit CI | see PR #62 checks for the final SHA | report section C | Engineering |
| 19 | Staging rehearsal + rollback | NOT_TESTED (no staging environment reachable) | 06 | Operations |
| 20 | Explicit owner approval | NOT_TESTED (none given) | — | Owner |

## Go-live decision record (to be completed by people, not software)

Decision: **NOT APPROVED.** Required sign-offs: product owner, clinical lead (registered medical practitioner), data
protection/legal counsel, security reviewer, operations owner. Each: name / date / signature — _unfilled_.
