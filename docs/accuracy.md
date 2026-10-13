# How accurate is SevoAI?

_Generated 2026-10-13 10:54 UTC at commit `53bc078` by `backend/scripts/accuracy_report.py`._

> **Read this first.** These numbers measure the **correctness of SevoAI's own pipeline on synthetic cases**, with a
> scripted stand-in for the extraction model. They are **not** medical accuracy, and they say nothing about what a live
> model reads from a real photo. No clinician has reviewed the ground truth yet; every registry item is `draft` until a
> doctor approves it in the admin Clinical review area. A live run with the real model has **not** been made.

> **Why a score near 100 % does not mean 98-99 % in the real world.** The gold set was written together with the code
> and every failure it showed was fixed until it passed, so a high score here is a floor that guards against regressions,
> not an estimate of accuracy on real reports. Real photos, real layouts and a live model will score lower. The score
> becomes meaningful only as harder cases are added (de-identified real layouts, doctor-rated reports) and the live model
> is run on the same documents.

## How accuracy is measured

* The **gold set** (`evals/gold`, regenerate with `python evals/gold/generate.py`) holds synthetic cases: Indian lab
  layouts (look-alikes of the big chains and small local labs), count units (lakh/cumm, cells/cumm, x10^3/µL, Thou/mm3),
  range formats, lab comments and kit-control lines, prescriptions in Indian shorthand (OD, BD, TDS, HS, x 5/7, brands,
  typos), imaging and ECG reports, discharge summaries, eight kinds of case, a model that skips, misreads or invents a
  result, and poor-quality or incomplete records.
* Each case has an `expected.json` written from the same numbers the text was printed from, never from the code under test.
* A **shown fact** is one fact the report shows (a value, a unit, a range, a status, a medicine's dose or purpose, a symptom's
  wording, a count, the case type, a possible condition, a question). **Accuracy** = correct shown facts / all shown facts.
  **Coverage** = facts shown / facts present in the documents. A **hallucination** is a shown fact that is not in the documents.
* Code, not the model, decides status, counts, dates, durations and unit conversions (`ranges.py`, `labs.py`, `registries.py`).

## Current scores

* Gold cases: **151**   Regression cases passing: **9/9**
* Shown-fact accuracy: **100.00 %**   Coverage: **100.00 %**   Hallucinations: **0**
* Lab range and status accuracy: **100.00 %**   Medicine purpose accuracy: **100.00 %**
* Time: 0.195 s per case (code only, no model call)
* Release gate (accuracy >= 98%, no hallucination, no failing regression, range/status and purpose >= 99%): **PASS**

### Per field

| Field | Shown | Accuracy | Present | Coverage |
|---|---:|---:|---:|---:|
| lab_value | 481 | 100.00 % | 481 | 100.00 % |
| lab_unit | 481 | 100.00 % | 481 | 100.00 % |
| lab_range | 481 | 100.00 % | 481 | 100.00 % |
| lab_status | 507 | 100.00 % | 507 | 100.00 % |
| med_name | 382 | 100.00 % | 382 | 100.00 % |
| med_dose | 382 | 100.00 % | 364 | 100.00 % |
| med_frequency | 374 | 100.00 % | 374 | 100.00 % |
| med_duration | 364 | 100.00 % | 364 | 100.00 % |
| med_purpose | 382 | 100.00 % | 382 | 100.00 % |
| course_end | 382 | 100.00 % | 0 | - |
| symptom | 250 | 100.00 % | 250 | 100.00 % |
| symptom_wording | 250 | 100.00 % | 0 | - |
| symptom_duration | 78 | 100.00 % | 0 | - |
| count | 361 | 100.00 % | 260 | 100.00 % |
| case_type | 151 | 100.00 % | 0 | - |
| condition | 47 | 100.00 % | 0 | - |
| question | 1479 | 100.00 % | 0 | - |
| tests_pending | 151 | 100.00 % | 0 | - |
| unreadable_noted | 9 | 100.00 % | 0 | - |
| forbidden | 752 | 100.00 % | 0 | - |

### Per kind of case

| Case type | Cases | Accuracy | Coverage |
|---|---:|---:|---:|
| child | 8 | 100.00 % | 100.00 % |
| heart | 6 | 100.00 % | 100.00 % |
| infection | 83 | 100.00 % | 100.00 % |
| injury | 8 | 100.00 % | 100.00 % |
| long_term | 28 | 100.00 % | 100.00 % |
| post_surgery | 6 | 100.00 % | 100.00 % |
| pregnancy | 6 | 100.00 % | 100.00 % |
| skin | 6 | 100.00 % | 100.00 % |

### Per kind of test case

| Kind | Cases | Accuracy | Coverage |
|---|---:|---:|---:|
| adversarial_parenunit | 3 | 100.00 % | 100.00 % |
| adversarial_tabs | 3 | 100.00 % | 100.00 % |
| adversarial_toword | 3 | 100.00 % | 100.00 % |
| adversarial_tworow | 3 | 100.00 % | 100.00 % |
| adversarial_typo | 6 | 100.00 % | 100.00 % |
| bp_lipid | 6 | 100.00 % | 100.00 % |
| child | 8 | 100.00 % | 100.00 % |
| diabetes | 10 | 100.00 % | 100.00 % |
| discharge | 6 | 100.00 % | 100.00 % |
| heart | 6 | 100.00 % | 100.00 % |
| injury | 8 | 100.00 % | 100.00 % |
| kidney_liver | 6 | 100.00 % | 100.00 % |
| lab_layout | 24 | 100.00 % | 100.00 % |
| missing_info | 4 | 100.00 % | 100.00 % |
| noisy_invent | 2 | 100.00 % | 100.00 % |
| noisy_kit | 2 | 100.00 % | 100.00 % |
| noisy_misread | 2 | 100.00 % | 100.00 % |
| noisy_mixed | 3 | 100.00 % | 100.00 % |
| noisy_skip | 2 | 100.00 % | 100.00 % |
| noisy_skip_rx | 1 | 100.00 % | 100.00 % |
| poor_quality | 4 | 100.00 % | 100.00 % |
| pregnancy | 6 | 100.00 % | 100.00 % |
| rx_five | 4 | 100.00 % | 100.00 % |
| rx_shorthand | 12 | 100.00 % | 100.00 % |
| skin | 6 | 100.00 % | 100.00 % |
| thyroid | 6 | 100.00 % | 100.00 % |
| urine | 5 | 100.00 % | 100.00 % |

## Top 10 error types

None: every shown fact on the gold set is correct and every present fact is shown.

## What to fix next

1. **Run the live model on the gold documents.** The gold set scores the pipeline with a scripted extraction; the largest
   unknown is how well the real vision model reads photos. Export the gold documents as images and run `gold_eval.py` with the
   real extraction (needs a provider key; not done yet).
2. **Clinician review.** Approve the registries item by item (`/admin/clinical-review`) and rate sample reports
   (`/admin/clinical-review` sample queue); doctor ratings become regression cases.
3. **Grow the gold set to 200+** with real-world look-alike layouts from users' reports (de-identified) and every mistake a
   doctor or user reports (`backend/scripts/feedback_to_regression.py`).
4. **Hindi and Hinglish wording** of the new medicine lines has had no native-speaker medical review.
