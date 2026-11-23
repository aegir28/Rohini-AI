# Legal and privacy checklist (counsel to confirm each; bots do not give legal advice)

| # | Item | Owner | Status |
| --- | --- | --- | --- |
| 1 | Engage counsel experienced in Indian health-tech and the DPDP Act, 2023 + Rules | Founder | open |
| 2 | Is Rohini AI a medical device/software under CDSCO rules? Classification opinion | Counsel | open |
| 3 | Doctor endorsement and advertising limits (NMC ethics regulations); wording for any doctor mention | Counsel | open |
| 4 | Reviewer agreement and fee structure; TDS/GST treatment | Counsel + finance | open |
| 5 | DPDP: consent notice, purpose limitation, children's data (family profiles), data-principal rights, breach process, data fiduciary duties, cross-border transfer to the AI provider | Counsel + engineering | open |
| 6 | Provider zero-data-retention evidence on file; hosting sub-processor terms | Founder + counsel | open (gates `openai_zdr_approved`, `hosting_subprocessor_terms`) |
| 7 | Retention, deletion and backup policy approved | Counsel + engineering | open (gate `retention_deletion_backup`) |
| 8 | Telemedicine guidelines: confirm we are outside them (no consultation by us); clinic-side doctor flow reviewed | Counsel | open |
| 9 | Privacy policy and deletion page: remove `[LAWYER REVIEW]` marks only after counsel signs off | Counsel | open |
| 10 | Clinic agreement: trial, subscription, data roles (clinic vs us) | Counsel | open |
| 11 | Instagram/X/website: claim audit against `playbooks/marketing-guardrails.md` | compliance-trust | open |
| 12 | Independent security test | Security reviewer | open (gate `independent_security_test`) |

Legal workspace (briefs and audits prepared 2026-11-23; nothing sent): [`../legal/lawyer-brief.md`](../legal/lawyer-brief.md),
[`../legal/documents-to-send-counsel.md`](../legal/documents-to-send-counsel.md),
[`../legal/counsel-selection.md`](../legal/counsel-selection.md), [`../legal/claims-audit.md`](../legal/claims-audit.md).

Real-data switch stays off until items 2, 3, 5, 6, 7 and the doctor-validation gate are closed in writing.
