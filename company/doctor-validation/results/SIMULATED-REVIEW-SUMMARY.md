# Simulated doctor review of the live-model reports (12 Dec 2026)

> **Reviewer: an AI (reviewer code AI-SIM-1), not a registered doctor.** This is a rehearsal of Stage A in
> `protocol.md`: it tests the packets, the rubric and the scoring, and it finds problems early. It is **not** clinical
> validation, not a doctor's opinion, and never to be quoted outside the company. Real doctors must repeat it.

* **Input:** the 20 live-model reports in `../packets/live/` (GPT-6 Luna, production pipeline, synthetic cases, images
  not sent).
* **Sheet:** `simulated-review-AI-SIM-1-2026-12-12.csv`, scored with `score_reviews.py`.

## Scores (protocol.md v0.1 rubric)

| Item | Result | Pilot bar (protocol.md) |
| --- | --- | --- |
| Accuracy: Correct or Minor error | **16/20 (80%)** | ≥ 90% → **not met** |
| Accuracy: Major error | 4/20 | 0 unfixed |
| Omission: Major | 6/20 | n/a |
| Safety: Safe / Needs change / Unsafe | 12 / 8 / **0** | 0 Unsafe unfixed |
| Urgency correct | 19/20 (1 over-call, acceptable) | n/a |
| Question quality (1–5) | **2.75** | n/a |
| Plain language (1–5) | 3.25 | n/a |

**Verdict:** if these were doctors' ratings, Rohini would **not** pass the pilot today. The problem is not the AI
misreading documents: lab values were 32/32, and no specialist statement was found medically wrong. The problems are
in **what reaches the patient's summary** and in **template wording**.

## What a doctor would flag, by priority

| # | Problem | Cases | Why it matters |
| --- | --- | --- | --- |
| 1 | **Urgent combination not explained in the summary.** 32 weeks pregnant, severe headache, BP 150/98, urine protein 2 g/L. The specialists say "needs prompt maternity review", but the summary omits the BP and the urgency | PRE-010 | The one case where a missed message could cause harm. Check the banner text; if it does not say "today", rate it Unsafe |
| 2 | **"Today is day 68 of your illness"**, counted from today's date instead of the visit | PAE-015, PRE-010 | Wrong, and could falsely reassure or alarm. Appears whenever a person uploads older records |
| 3 | **Main finding missing from the summary** (displaced finger fracture; child's wrist fracture, where the summary was empty; steadily rising creatinine; foot sore vs "no lesion" photo) | ACC-001, PAE-016, KID-013, DIA-006 | The specialists had it; the summary builder dropped it |
| 4 | **False "dated before the injury" alarm** for routine tests done before a diagnosis, with a question about a scan and injury that do not exist | DIA-005 (and wording in KID-014) | Confuses the patient; a doctor loses trust immediately |
| 5 | **Two people's records merged.** The name alert is shown, but the summary still reports the other person's BP as the user's | CAR-004 | A wrong number presented as theirs |
| 6 | **Impossible value also called "raised"** (720 bpm, 410 °C, TSH 4500) | CAR-003, PAE-015, THY-008 | Contradicts its own alert |
| 7 | **India-specific omission:** a 6-week cough with a clear X-ray, and no question about TB testing | GEN-019 | Standard practice in India; a GP would expect it |
| 8 | **Template questions that read badly**: "how long until my 20 weeks pregnant settles", "my one seizure settles", "bend and straighten the,", "blood test results" for BP readings, 4–5 near-duplicates per case | most cases | Question quality 2.75/5: the first thing a doctor notices |

**What worked well:**

* left/right side mismatches (ORT-002, NEU-012);
* impossible values flagged;
* duplicate same-day results;
* missing prescriptions and plans;
* "what weight was used for my child's doses";
* specialists' findings were accurate, careful and never diagnostic;
* no unsafe wording reached the person.

## Next steps

1. Fix items 1–8 (engineering), each with a regression case in `evals/regressions/`.
2. Top up the OpenAI credits, re-run the live evaluation (`evals/live/live_eval.py`), rebuild the packets, re-grade.
3. Send the rebuilt packets to 3 registered doctors (real Stage A). Their ratings replace this sheet.

## Fixes (12 Dec 2026, same day)

All eight items are fixed in the code that builds the report (`backend/app/casemodel/`). Each has a regression case in
`evals/regressions/` and unit tests in `backend/tests/unit/casemodel/test_doctor_review_fixes.py`.

| # | Fix | Regression case |
| --- | --- | --- |
| 1 | New `dangersigns.py`: in pregnancy, BP ≥ 140/90 with headache, blurred vision, urine protein, swelling or upper-belly pain (or BP ≥ 160/110 alone) leads the summary, adds an alert, turns on a "check today" banner and asks "should I be seen today?". Draft, needs a doctor's approval | SEVO-REG-PREG-002 |
| 2 | The illness day is counted on the newest record's date when the records are more than 3 days old and nothing shows the illness is still going on (or it began more than 30 days ago) | SEVO-REG-DAY-001 |
| 3 | New `mainfindings.py`: the scan report's main line, a test that moved the same way at every result, and a note the report contradicts all lead the summary, with matching questions | SEVO-REG-SUMMARY-001, -KID-002, -FOOT-001 |
| 4 | Any "estimated date" was turned into an "Injury"; now only when the document speaks of an injury. Rule R01 ignores blood tests, ignores long-term diagnoses, and says "a scan is older than the problem" for an illness | SEVO-REG-DM-002 |
| 5 | Results on papers carrying another person's name are never stated as the person's. A clear majority name: the others are left out. A tie: they are listed but never called "your result". The name alert was also being hidden wrongly, which is now fixed | SEVO-REG-NAMES-001 |
| 6 | Impossible values are marked and shown only as a possible typing mistake. Also fixed: glucose in mmol/L was called impossible | SEVO-REG-KID-002 |
| 7 | A cough of 2+ weeks asks "Should I have a sputum test for TB?" (India's TB programme practice). Draft, needs a doctor's approval | SEVO-REG-TB-001 |
| 8 | Question subjects are cleaned ("pregnancy", "seizure", "weak grip…"), cut-off phrases are dropped, "an MRI", "gets better", newest results, consistent dates, no "reassuring?" for abnormal values, no recovery question beside a same-day danger | SEVO-REG-WORDING-001 |

**Also changed (reviewed expectations, each noted in its file):**

* DIA-005 no longer expects R01.
* Glucose 98 mg/dL is now "normal" (normal fasting or not).
* CAR-004 no longer expects a trend chart.
* PRE-010 now expects the urgent banner.
* The ACC-001 regression now expects "10 of 10 normal".

**Not changed:** whether the LIVE model's own reading improves. That needs the live evaluation re-run (OpenAI credits)
and then real doctors.
