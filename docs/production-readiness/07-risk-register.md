# 7. Risk register

| # | Risk | Severity | Mitigation in place | Gap | Owner role |
|---|---|---|---|---|---|
| R1 | Public repository exposes backend/prompts | High | none | make private | Repo owner |
| R2 | OpenAI retention not ZDR-approved | Critical for real data | synthetic-only gate | obtain approval + evidence | Owner |
| R3 | AI error shown as fact | Critical | quote verification, labels, lint | no clinical validation | Clinical lead |
| R4 | Unreadable prescription misread | High | no guessing; "could not be read" node | live-model test | Engineering |
| R5 | Failed specialist looks complete | High | execution records, labels | live test | Engineering |
| R6 | Long run times / provider limits | Medium | bounded concurrency 4, budgets | limits unverified, no live timing | Owner/Ops |
| R7 | Regulatory classification (CDSCO) unknown | High | no claims | counsel opinion | Counsel |
| R8 | DPDP duties not implemented (export, consent, grievance) | High | partial | build + counsel | Product/Counsel |
| R9 | No independent security test | High | CI tests, RLS | pen-test | Security reviewer |
| R10 | Backups/log retention unknown | Medium | — | verify with providers | Ops |
| R11 | No CSP header | Medium | other headers | staging-tested CSP | Engineering |
