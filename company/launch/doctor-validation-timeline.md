# Doctor validation timeline: now to first publishable Accuracy Ledger (DRAFT, ALL DATES ARE ESTIMATES)

*Author: clinical-quality bot, written 2026-11-24. Every duration below is a planning estimate from the bot's
judgment, not a measured or promised figure. Nothing here has started: as of today no counsel is engaged, no doctor
has been contacted, no agreement is signed, `company/doctor-validation/results/` is empty, and the review packets
contain scripted fixtures, not live model output (per `packets/INDEX.md`). Every external step is red and needs the
founder. Counsel to confirm anything legal.*

Week 0 = this week (2026-11-24 to 2026-11-29). Week 1 starts Monday 2026-11-30.

## 1. Critical path (what must happen, in order)

```
founder approves docs -> counsel shortlisted -> counsel engaged -> counsel advice (agreement, NMC/advertising,
fee structure) -> agreement final -> doctors recruited and registrations verified -> 3+ agreements signed
-> review round (2 weeks) -> debrief and defect triage -> one pass of fixes + regression cases -> re-rate affected
cases -> scoring and ledger build -> counsel wording sign-off -> founder approves -> FIRST PUBLISHABLE LEDGER
```

Parallel tracks that must finish before the review round starts: (a) packets regenerated from live model output, (b)
rubric and protocol frozen, (c) ledger build script and lint built.

## 2. Week-by-week (estimate)

| Week (Mon start) | Track | Work | Owner | Depends on |
| --- | --- | --- | --- | --- |
| 0 (to 11-29) | Founder | Review and approve protocol, reviewer spec, agreement draft, outreach draft, ledger spec; decide on method-only launch option | Founder | none |
| 0 to 1 (11-30) | Counsel | Pick counsel from `company/legal/counsel-selection.md`; send brief and documents (`lawyer-brief.md`, `documents-to-send-counsel.md`) | Founder (red) | Doc approval |
| 1 to 3 (11-30 to 12-18) | Counsel | Intro calls, scope, fee quote, engagement signed. **Estimate 1 to 3 weeks; could be longer** | Founder | Brief sent |
| 1 to 2 | Engineering | Add `model_version`/`packet_version` columns to review sheet (log protocol change); build `ledger_build.py` and lint (spec section 8) | clinical-quality + engineering | none |
| 1 to 3 | Engineering | Decide model/provider key and budget for **synthetic-data-only** live runs; run gold images through live extraction; regenerate packets from live output with model version recorded. Estimate 1 to 2 weeks of work once a key exists | Founder (spend, red) then engineering | Founder approves key and budget |
| 3 to 6 (12-14 to 01-08) | Counsel | Advice on reviewer agreement, fee/TDS/GST, NMC/advertising on aggregate unnamed ratings, wording of ledger. **Estimate 2 to 4 weeks after engagement.** Year-end holidays likely slow this | Counsel | Engagement |
| 3 to 6 | Recruit prep | Shortlist 5 to 8 doctors (general medicine, endocrinology, cardiology) from founder's network and public sources; no contact yet | Founder + clinical-quality | none |
| 6 to 7 (01-11) | Agreement | Finalise agreement per counsel; founder approves; reviewer outreach message cleared | Founder + counsel | Counsel advice |
| 7 to 10 (01-18 to 02-08) | Recruit | Founder contacts doctors (red); verify each registration on NMC/state council register; short call; sign agreements. **Estimate 2 to 4 weeks to get 3 signed; response rate unknown and could be low** | Founder | Final agreement |
| 9 to 10 | Packets | Freeze packets: live-output reports, blinded to model version, specialty assignment per `packets/INDEX.md` (re-balance if the signed three differ) | clinical-quality | Live-output packets, 3 doctors identified |
| 10 to 12 (02-08 to 02-22) | Review round | Each doctor rates 10 reports (about 4 to 6 hours each per `reviewer-spec.md`) over 2 weeks; 10 reports double-rated. Fee paid per counsel's structure (red) | Doctors | 3+ signed agreements, packets |
| 12 (02-22) | Debrief | 30-minute debrief per doctor; run `score_reviews.py`; list every Major error / Unsafe; open regression cases within 7 days per protocol | clinical-quality | Sheets received |
| 12 to 15 (02-22 to 03-15) | Fixes | **One pass of fixes** on defects (code rules, templates, wording, registry content), regression cases added, gold set re-run. Estimate 2 to 3 weeks depending on severity | Engineering | Triage |
| 15 to 16 (03-15 to 03-22) | Re-rate | Doctors re-rate the affected cases (short, estimate 1 week; needs doctor availability) | Doctors | Fixes merged (merge is red) |
| 16 to 17 | Ledger | Build snapshot, lint, write regression log, draft page; compliance-trust check | clinical-quality, compliance-trust | Re-rating done |
| 17 to 18 | Counsel | Counsel reviews the actual page text and snapshot. Estimate 1 to 2 weeks | Counsel via founder | Draft page |
| 18 to 19 | Founder | Founder approves exact text; publish (red) | Founder | Counsel sign-off |

## 3. Earliest realistic date range (estimate)

| Scenario | First publishable ledger | Assumptions |
| --- | --- | --- |
| Optimistic | about **mid to late February 2027** (week ~12) | Counsel engaged within 1 week; advice in 2 weeks; 3 doctors signed in 2 weeks of outreach; live-output packets ready in parallel; no major defects needing more than one short fix pass; counsel reviews page in 1 week. Everything goes right; low probability |
| Most likely | about **late March to mid April 2027** (weeks 17 to 20) | The timeline in section 2 |
| Slipped | **May to July 2027 or later** | Any of the slips below |

**Earliest realistic range for the first publishable ledger: roughly 2027-02-22 to 2027-04-19, centred on late March
to April 2027. This is an estimate, not a commitment.** "Publishable" means: all section 6.1 preconditions of
`accuracy-ledger-spec.md` met and founder approval given. Publication can still be withheld if counsel advises against
it; that is a separate gate.

A **method-only edition** (the method, rubric, regression log and "Not measured yet" with no doctor-rated numbers)
could be ready earlier, estimate **mid January to February 2027**, needing only counsel's wording sign-off and the live
gold run. Whether that is wise is a founder and counsel call (spec section 11, item 2).

## 4. What slips it (and by how much, estimates)

| Risk | Likely slip | Mitigation |
| --- | --- | --- |
| Founder approval or spend decision delayed (docs, counsel, API key) | 1 week per week of delay, directly | Put the four decisions in `founder-queue.md` now |
| Counsel hard to find, slow, or advises against doctor-rating statements or fee structure | +2 to 8 weeks | Engage early; pursue the method-only edition |
| Year-end holidays (late December to early January) slow counsel and doctors | +1 to 2 weeks | Schedule outreach for after mid-January |
| Fewer than 3 doctors sign, or they sign slowly; reviewer attrition | +2 to 6 weeks | Shortlist 5 to 8; stagger outreach; second wave |
| Live model output is much worse than scripted fixtures, producing many Major/Unsafe defects needing more than one fix pass | +3 to 8 weeks (a second pass resets the re-rating) | Accept; the spec publishes poor results honestly; the protocol requires no open Major before proceeding, not before publishing the log |
| Provider access, ZDR or terms questions for even synthetic data | +1 to 3 weeks | Synthetic only; confirm with founder what is allowed |
| Doctors' availability for re-rating | +1 to 3 weeks | Book re-rating at the first debrief |
| Scope creep: adding specialties or Hindi review | +2 to 6 weeks | Keep first wave to 3 specialties; Hindi review is wave 2 |
| Packet rebalancing if signed doctors' specialties differ from R-GEN, R-END, R-CAR | +1 week | `build_packets.py` regenerates |
| Real-record Stage 2 | Not in this timeline: requires every gate in `registry/release_gates.yaml` (clinical_validation, registered_clinician_oversight, legal_regulatory_review, consent_and_notice, retention_deletion_backup, ZDR, hosting terms) closed; months, not weeks, and not estimated here | Separate plan |

## 5. Milestones and checkpoints (what I will report on)

| Checkpoint | Evidence that it happened |
| --- | --- |
| Counsel engaged | Engagement record in `company/legal/` |
| Agreement final | Counsel-approved text in `company/doctor-validation/` |
| 3 doctors signed | Tracker entry (names stay out of the repo) with register-verification date |
| Packets on live output | Packet index states model version; fixtures removed from the index note |
| Review round complete | 30 sheets received, scorer runs clean |
| Defects triaged | Regression cases exist, each linked to a defect |
| Fix pass and re-rating done | Re-rated rows for each defect |
| Counsel wording sign-off | Written advice on the actual page text |
| First ledger approved | Founder entry in `company/decision-log.md` |

## 6. Honesty notes

* All durations are estimates; the bot has no data on counsel or doctor response times in this market.
* The dates assume a start the week of 2026-11-30 and no founder delay.
* The scorer and packet pipeline exist (`score_reviews.py`, `build_packets.py`); the ledger build script, wording lint
  and the live-model gold run do not exist yet.
* No result has been measured. None of the "defect count" or "pass rate" language above predicts an outcome.
