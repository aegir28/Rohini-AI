# Counsel handoff index (one page)

Prepared by the compliance-trust bot, 2026-11-27. **Nothing has been sent to counsel; sending is red and is the founder's.** This
is a reading list and question map, not legal advice. Every legal point is "counsel to confirm". No gate is closed by any
document here. Synthetic data only today. The founder first fills the `[FOUNDER TO FILL]` facts (legal form, registered address,
grievance officer, who has production access) and removes anything not to be disclosed (`company/legal/documents-to-send-counsel.md`).

## Read in this order

| Step | Document (path) | Why, and what to decide |
| --- | --- | --- |
| 1 | `company/legal/lawyer-brief.md` | Facts, data flows, 49 questions (supersedes `docs/legal/lawyer-brief.md`). Note the 2026-11-26 correction: photos go to the AI as images |
| 2 | `company/launch/gates/consent-and-notice-draft.md` | Consent screens and privacy notice, English and Hindi (gate `consent_and_notice`). Marked where text must not go live until a flow exists |
| 3 | `company/launch/gates/subprocessor-register.md` | Every processor, what it sees, region (mostly unverified), terms to accept (gate `hosting_subprocessor_terms`) |
| 4 | `company/launch/gates/retention-and-deletion-draft.md` | Proposed retention periods, deletion rules, backups (gate `retention_deletion_backup`) |
| 5 | `company/launch/gates/zdr-request-pack.md` | What will be asked of OpenAI and what evidence follows (gates 1 to 3); counsel judges the resulting terms |
| 6 | `company/legal/claims-audit.md` and `claims-audit-status.md` | Public-claim risks and what was already reworded (gate `legal_regulatory_review`) |
| 7 | `docs/legal/privacy-policy.md`, `docs/legal/account-deletion.md` | The older drafts the new text would replace; compare the contradictions below |
| 8 | `registry/release_gates.yaml`, `company/launch/gate-closure-board.md` | The 20 gates, who owns each, what evidence closes it |
| 9 | `company/engineering/confirmed-case-file.md`, `company/product/visit-flow-v2-plan.md`, `company/engineering/reminder-channel.md` | Doctor-sharing and reminder designs with their own counsel questions |
| 10 | On request: `docs/production-readiness/02, 04, 13, 15, 16`, `docs/account-deletion-plan.md`, `docs/backup-and-restore.md`, `docs/provider-integration.md` | Proof behind statements |
| Missing | `company/engineering/visit-flow-final.md` and the vf2.1 consent text are on branch `origin/claude/visit-flow-gaps`, not on this branch, and were not read | CEO to merge or paste before step 2's sharing section goes to counsel |

## Open questions grouped (numbers refer to the Brief's list; new ones are marked N)

**A. Which law, and who we are** (Q1, Q2, Q6; N1: legal form and entity before real users, Q43, Q40)
**B. Consent and notice** (Q3, Q7, Q8; N2: one tick or per purpose; N3: re-consent on notice change; N4: may we say "we try to remove
names" given unmeasured coverage; N5: may a notice name the AI provider by category)
**C. Children and family** (Q9, Q45; N6: remove child profiles until a mechanism exists; N7: does "Remove person" keep their reports)
**D. Photos** (N8: images cannot be de-identified; are they ever acceptable, with what consent; ties to clinical gate 16)
**E. Doctor and clinic sharing** (Q15, Q16, Q35 to Q37; N9: exact vf2.1 consent and whole-report route; N10: anonymous "Confirmed"
and the line "Your doctor reviewed"; N11: clinic as separate fiduciary and the clinic's duty to delete)
**F. Cross-border and providers** (Q28 to Q30; N12: is ZDR plus `store:false` plus a DPA enough; N13: which processors must be named; N14: GitHub as a place encrypted backups rest)
**G. Retention, deletion, backups** (Q31 to Q34; N15: period for payment and audit rows; N16: backup-lag rule after erasure and the owner-held copies; N17: auto-delete dormant accounts)
**H. Rights and grievance** (Q4, Q5; N18: Gmail as grievance contact; response times; breach plan; withdrawal effect)
**I. Medical-device, NMC, telemedicine, advertising** (Q10 to Q22; N19: the "not a medical device" line and the Play Health declaration)
**J. Payments, GST, terms, insurance, trademark, reviewer agreement** (Q23 to Q27, Q38 to Q47)

## Top 10 to answer first (they unblock the most gates)

1. Which regime governs a pilot now, SPDI Rules or the DPDP Act, and is health data "sensitive" (Q1).
2. Fiduciary and processor roles, including clinics (Q2).
3. Is a tick-box plus notice valid consent for health data, per purpose, with re-consent and withdrawal (Q3, N2, N3).
4. Children and family profiles: mechanism, or remove (Q9, N6).
5. Photos sent as images with no de-identification: acceptable or not (N8).
6. Is OpenAI ZDR plus `store:false` plus a DPA enough; cross-border position (Q28, Q29, N12).
7. Retention: backups, audit and payment records, deletion after erasure (Q31 to Q33, N15, N16).
8. Is Rohini AI medical-device software, and which exact words may we use about device status (Q10, Q11).
9. Clinic sharing: vf2.1 consent, whole-report route, anonymous doctor confirmation wording (N9, N10, Q35).
10. Grievance officer, response times, breach duties, and the entity to sign everything (Q4, Q5, Q40, Q43).

## Contradictions in existing documents counsel should not rely on (found against the code, 2026-11-27)

1. `privacy-policy.md:48-50` and `provider-integration.md:41-43`: "original file is not sent / images never sent". Photos are sent as inline images.
2. `privacy-policy.md:9,96`: Bengaluru address versus Madhya Pradesh Udyam registration and a founder in Indore.
3. `privacy-policy.md:66`, `account-deletion.md:25`: backups "about 30 days"; the repo shows no scheduled backups on the free plan.
4. Render region "Singapore" is not in `render.yaml`; provider is OpenAI per `render.yaml` though some docs still say Gemini.
5. Rate limits 300/min and 51 concurrent in `render.yaml` versus 60 and 4 in docs; none verified.
6. `docs/production-readiness/16` says no prompt-cache key is sent; the Responses adapter can send `prompt_cache_key`.
7. The policy omits Firebase, Google sign-in, Play, payments, clinic sharing and family/child records.
8. n8n: `ADVISORAI_ORCHESTRATOR=local` ("no longer needed") and `ADVISORAI_N8N_ENABLED=true` in the same file.

## Founder actions before sending (red)

Fill the facts above; decide what to withhold; send Tier 1 and these drafts together with an engagement request; ask for a fee estimate,
the order of work, and a first call. File counsel's written replies in `company/legal/`. A gate is changed only by a person, in a
reviewed change, with that document id as evidence.
