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
