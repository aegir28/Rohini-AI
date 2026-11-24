# Launch readiness: the CEO plan for a grand, safe, revenue-from-day-1 launch (2026-11-24)

**Principle.** "No flaws" is not a promise anyone can make for a health product; what we CAN do is define launch criteria that are measurable, stage the launch so a flaw hurts few people, and be able to stop in minutes. The grand launch happens only after a clean soft launch.

## 1. Launch stages (each stage has a gate; we do not skip)
| Stage | What | Gate to enter the next | Status |
| --- | --- | --- | --- |
| L0 Foundation | Positioning, claims fixed, billing built, QA audit, lawyer engaged, doctor protocol approved | Founder items done (queue 0, 2, 3, 33) | In progress |
| L1 Closed test | Play closed test, 12+ testers, 14 days, FICTIONAL data only; Google sign-in and Play billing proven on a real phone | Zero P0 defects, crash-free sessions measured, purchase and refund path proven | Not started (needs testers) |
| L2 Trust gates | ZDR evidence, legal/regulatory review, retention/deletion/backup review, doctor validation (3+ doctors, 30 ratings), Accuracy Ledger v1 ready | All 3 release gates closed in `registry/release_gates.yaml` with evidence, no unfixed Unsafe rating | Blocked on counsel, provider, doctors |
| L3 Soft launch | Real data, Indore only, invite-only (clinic partners and their patients), daily cap, kill switch, daily review | 2 clean weeks: zero P0/P1 incidents, no unsafe output reported, support answered within 24h | Not started |
| L4 Grand launch | Play listing public, X/LinkedIn/Instagram, press, clinic network wave 2, Accuracy Ledger published | Founder go/no-go meeting using section 3 | Not started |

Earliest realistic dates are ESTIMATES: counsel engagement 1 to 2 weeks, legal opinions several weeks, Play closed test minimum 14 days, doctor validation 4 to 6 weeks after agreements. So earliest soft launch is about 8 to 12 weeks after the lawyer is engaged; grand launch 2 to 4 weeks after that. External parties set this pace, not us.

## 2. Revenue from day 1: what that can honestly mean
* **Patients (L3 onward):** first report free, then Play credit packs (existing prices; cost per case estimated INR 3 to 46 vs INR 99). Day 1 = the first paid pack can be bought and the refund path works, proven in L1.
* **Clinics (from L2/L3):** pilot clinics that started their 30-day trial convert to a paid seat (billing built, flag off; Play route or manual invoice fallback; CA confirms GST first). Price test range INR 999 to 1,999 per month, founder decides.
* **Founding-partner offer (idea, needs counsel):** early clinics get a locked price, no ranking perks, no per-patient fees.
* We do NOT charge anyone before the gates close and the agreements are signed.

## 3. Go / no-go checklist for the grand launch (all must be true)
1. `registry/release_gates.yaml`: all gates PASS_WITH_EVIDENCE (ZDR, legal/regulatory, retention/deletion/backup, clinical validation, clinician oversight, security test).
2. QA audit (`qa-report.md`): zero open P0 and zero open P1; P2 list has an owner and date.
3. Soft launch ran 2 weeks with no P0/P1 incident; crash-free sessions at or above the target set after L1 (estimate 99%).
4. Doctor validation: no unfixed Unsafe rating; Accuracy Ledger v1 approved by counsel.
5. Payments proven end to end on a real phone: buy, use, refund, restore; clinic billing proven with one paid pilot.
6. Support and incident runbook live: who answers, 24h reply, how to switch off new cases (kill switch), how to roll back, how to notify users and regulators of a data incident (DPDP).
7. Monitoring and cost guardrails: error alerts, AI budget cap per day, abuse limits (free-report farming, share links), status page.
8. Claims audit closed (no "doctor" wording, no unmeasured numbers), privacy policy, terms and deletion page signed off by counsel and not marked [LAWYER REVIEW].
9. Accounts ready: Instagram recovered, X, LinkedIn, website, company email 2-step verified.
10. Clinic network: at least 10 verified clinic partners signed (agreement) before public launch, so the first patients have somewhere to send a case.

## 4. The new USPs the CEO is betting on (founder to approve; existing product features are NOT counted as new)
1. **Confirmed Case File** (being built on branch `claude/confirmed-case-file`, flag off): the treating doctor taps Confirmed / Corrected on key facts in a shared case; the patient carries a record that says their doctor reviewed it. Short and simple: no source links.
2. **Public Accuracy Ledger** (spec in `accuracy-ledger-spec.md`): measured, doctor-reviewed results with method and limits, updated monthly. Competitors hide theirs. Publish only when measured.
3. Kept as post-launch candidates: Visit Recap (patient-side plan and follow-ups after the visit, owner's roadmap step 2) and per-clinic measured proof.
"Nobody else does this" is checked each quarter against the research, not asserted.

## 5. Workstreams and owners
| Workstream | Owner | Next action |
| --- | --- | --- |
| Counsel, ZDR, retention review | Founder (+ legal-brief ready) | Engage a lawyer; request provider ZDR evidence |
| Doctor validation + Accuracy Ledger | clinical-quality, founder recruits doctors | Agreements, 3 doctors, review on live model output |
| QA and defects | engineering | Fix P0/P1 from `qa-report.md` |
| Confirmed Case File | engineering | Branch built; review and doctor test on fictional cases |
| Clinic network and sales | clinic-partnerships, founder | Positioning confirmed; v2 email; founder calls |
| Closed test testers | Founder | 12+ testers; CEO writes invite and test script |
| Marketing/launch assets | growth-content | Calendar after positioning; launch-day kit; X/LinkedIn first |
| Finance | finance-analytics | Cost per case measurement run; pricing and GST with CA |

## 6. What I cannot do for you (and what blocks launch)
Engage the lawyer, obtain the provider's zero-data-retention evidence, recruit doctors, sign agreements, enroll 12 testers, recover the Instagram account, pay anyone, and apply the final go decision. Those are red actions and external lead times, and they set the launch date.
