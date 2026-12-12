# Doctor validation program

Goal: before any real patient uses Rohini AI, registered doctors have reviewed it, we know honestly how it performs, and
the legal, privacy and ethics questions are answered in writing. Owner: clinical-quality (with compliance-trust). Every
step that touches a person outside the company is **red**: the founder approves and sends.

## Ground rules (non-negotiable)

1. **Synthetic data only.** Doctors review the 20 engineer cases in `evals/cases/` and new synthetic cases. No real
   patient record, photo, name or phone number is shared, uploaded, discussed or stored. If a doctor offers real data,
   decline.
2. **Review, not endorsement.** A doctor's review is feedback on a product. It is never used as an endorsement, quote,
   logo, name, photo or "approved by doctors" claim unless that doctor gives separate written consent and counsel has
   cleared the wording (medical-ethics rules limit doctors' advertising and endorsements; counsel confirms the current
   NMC rules).
3. **No clinical advice flows through us.** The reviewing doctor is not treating anyone through Rohini AI. The product
   still says "not a doctor; your doctor decides".
4. **Written agreement first.** No review starts until the reviewer signs `reviewer-agreement-draft.md` (reviewed by
   counsel): confidentiality, no real data, IP of feedback, fee, no endorsement, conflicts of interest.
5. **Numbers are published only if measured** under the pre-set method in `protocol.md`, with limits stated.

## Phases and exit gates

| Phase | What happens | Exit gate |
| --- | --- | --- |
| 0. Prepare (now, bots) | Protocol, rubric, reviewer spec, agreement draft, outreach draft, case packets | Founder approves the documents |
| 1. Counsel | Founder engages a lawyer: agreement, DPDP, endorsement rules, doctor payment, liability. Gate `legal_regulatory_review` | Written advice filed in `company/legal/` |
| 2. Recruit | Founder contacts 5 to 8 registered doctors (target 3 specialties first: general medicine, endocrinology/diabetes, cardiology). Verify registration on the state medical council / NMC register | At least 3 signed agreements |
| 3. Pilot review | Each doctor rates 10 synthetic reports with the rubric; 2 doctors rate the same cases to measure agreement | Rubric agreement measured; every "major error" triaged |
| 4. Fix and re-test | Engineering fixes errors, regression cases added, re-run | No open major error on reviewed cases |
| 5. Registry approval | Doctors approve or reject `draft` items in `registry/` through Clinical review. Gate `clinical_validation`, `registered_clinician_oversight` | Items approved with `reviewed_on`; unreviewed items stay draft |
| 6. Decision | CEO writes a go / no-go memo; founder decides. Real data stays off until all three open gates are closed | Memo in `decision-log.md` |

## Files

* `protocol.md`: what is tested, rubric, sample, pass criteria (fixed before any review).
* `accuracy-study-protocol.md`: Stage B, the study whose result may be published (real de-identified records, ethics approval, doctor reference standard, confidence intervals, pass bars). Draft.
* `finding-review-sheet-template.csv`: Stage B grading sheet, one row per statement or reference finding.
* `packets/live/`: Stage A packets built from the LIVE model (`evals/live/build_live_packets.py`), synthetic cases, expected answers withheld.
* `reviewer-spec.md`: who we want, how to verify them, what we pay for (founder and counsel decide fee).
* `reviewer-agreement-draft.md`: draft for counsel. Not legal advice and not to be signed as is.
* `outreach-draft.md`: first message to a doctor (draft; founder sends).
* `review-sheet-template.csv`: one row per rated report.
* `legal-privacy-checklist.md`: what counsel and the founder must close before and after.
