# Documents to send counsel (a list only; the founder sends, nothing here has been sent)

Sending is red: the founder decides what leaves the company. Send copies (PDF or plain text), not repository access. Do not
send secrets, keys, real personal data, the `.env` files, or the Play service-account file. Everything below is synthetic or
internal text. In `lawyer-brief.md`, check the items marked [FOUNDER TO CONFIRM] and fill or remove any you do not want to disclose.

## Tier 1: send before the first call
| File | Why counsel needs it |
| --- | --- |
| `company/legal/lawyer-brief.md` | The brief: facts, data flows, questions |
| `docs/legal/privacy-policy.md` | Draft policy with the `[LAWYER REVIEW]` and `[TO CONFIRM]` marks |
| `docs/legal/account-deletion.md` | Public deletion page draft (Play requires it) |
| `company/legal/claims-audit.md` | Public-claim risks we found, with suggested wording |
| `registry/release_gates.yaml` | The gates that block real data and who owns each |
| `docs/launch/play-store-listing.md` | Store text (English and Hindi) |

## Tier 2: send with the engagement letter or when asked
| File | Why |
| --- | --- |
| `company/doctor-validation/reviewer-agreement-draft.md` | Agreement for counsel to finalise |
| `company/doctor-validation/README.md`, `protocol.md`, `reviewer-spec.md`, `outreach-draft.md` | What the doctor program is and the first message |
| `company/doctor-validation/legal-privacy-checklist.md` | Open legal items, owners |
| `docs/launch/play-data-safety.md` | Data Safety answers (processor vs shared; push; purchases) |
| `docs/launch/play-content-rating.md` | Target-audience and medical-device declarations |
| `docs/launch/disclaimer-check.md` | Where the "not a doctor" wording appears |
| `docs/launch/clinic-onboarding.md`, `company/playbooks/clinic-outreach.md` | Clinic flow, verification, trial, outreach script |
| `docs/credits.md`, `docs/play-billing-plan.md`, `docs/launch/google-play-billing.md` | Plans, prices, refunds, billing flow |
| `docs/account-deletion-plan.md` | What is deleted, kept, and why (retention questions) |
| `docs/production-readiness/04-legal-regulatory.md` | Our own regulatory research and its gaps |
| `docs/production-readiness/02-data-providers-and-zdr.md`, `16-openai-zdr-evidence-record.md` | Provider data handling and missing evidence |
| `docs/production-readiness/15-patient-rights-and-clinician-workflow.md` | Rights features that do not exist yet |
| `company/playbooks/marketing-guardrails.md`, `company/plan-90-days.md` (sections 4 and 5) | Planned marketing and tie-ups |
| `docs/strategy/product-direction.md` | Why clinics, "Doctor check" idea, what could go wrong |

## Tier 3: technical background (only if counsel wants proof of a statement)
| File | Why |
| --- | --- |
| `docs/security.md`, `docs/security-app.md`, `docs/security-scans.md` | Security measures and known gaps |
| `docs/ai-architecture.md`, `docs/provider-integration.md`, `docs/family-and-chat.md` | What the AI does, provider handling, family profiles, chat guards |
| `docs/deployment.md`, `docs/backup-and-restore.md`, `docs/push-notifications.md` | Hosts, regions, backups, push |
| `docs/adr/0005-database-user-context.md`, `0006-privacy-controls-audit-and-storage.md`, `0011-ai-gateway-and-pii-boundary.md` | Access boundary, audit log, de-identification |
| `frontend/src/content/public-pages.ts` | In-app About, Privacy, Terms (draft), FAQ text |
| `frontend/src/i18n/profile-text.ts` (consent text, lines 27-31) and `family` consent text | The consent wording the user ticks |
| `README.md` | Public positioning line |

## Not to send
Repository access, database dumps, `.env`, any key or token, Render/Supabase dashboards, the Gmail mailbox, Instagram appeal
text, personal data of any person other than the founder's name and public business facts.

## Facts only the founder can supply (counsel will ask)
Legal form and any registration besides Udyam; correct registered address; GST status; PAN of the business; bank account used;
whether the founder holds other employment; who owns the domain/handles; whether any doctor or clinic has already been spoken to.
