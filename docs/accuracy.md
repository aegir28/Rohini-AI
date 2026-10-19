# How accurate is Agent Jenny?

_Generated 2026-10-13 17:37 UTC at commit `95eb9c0` by `backend/scripts/accuracy_report.py`._

> **Read this first.** These numbers measure the **correctness of Agent Jenny's own pipeline on synthetic cases**, with a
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

* Gold cases: **312**   Regression cases passing: **11/11**
* Shown-fact accuracy: **100.00 %**   Coverage: **100.00 %**   Hallucinations: **0**
* Lab range and status accuracy: **100.00 %**   Medicine purpose accuracy: **100.00 %**
* Time: 0.252 s per case (code only, no model call)
* Release gate (accuracy >= 98%, no hallucination, no failing regression, range/status and purpose >= 99%): **PASS**

* Completeness (expected facts found plus the verified facts of the completeness map): **100.00 %**   Contradictions: **0**   Completeness-map items: 2068 (0 missing)
* Gate per case type: accuracy >= 95% and completeness >= 95% for every case type and every kind of test case

### Per field

| Field | Shown | Accuracy | Present | Coverage |
|---|---:|---:|---:|---:|
| lab_value | 875 | 100.00 % | 875 | 100.00 % |
| lab_unit | 875 | 100.00 % | 875 | 100.00 % |
| lab_range | 875 | 100.00 % | 875 | 100.00 % |
| lab_status | 907 | 100.00 % | 907 | 100.00 % |
| med_name | 654 | 100.00 % | 654 | 100.00 % |
| med_dose | 654 | 100.00 % | 636 | 100.00 % |
| med_frequency | 626 | 100.00 % | 626 | 100.00 % |
| med_duration | 636 | 100.00 % | 636 | 100.00 % |
| med_purpose | 654 | 100.00 % | 654 | 100.00 % |
| course_end | 654 | 100.00 % | 0 | - |
| symptom | 409 | 100.00 % | 409 | 100.00 % |
| symptom_wording | 409 | 100.00 % | 0 | - |
| symptom_duration | 125 | 100.00 % | 0 | - |
| count | 692 | 100.00 % | 513 | 100.00 % |
| case_type | 312 | 100.00 % | 0 | - |
| condition | 54 | 100.00 % | 0 | - |
| question | 3004 | 100.00 % | 0 | - |
| tests_pending | 312 | 100.00 % | 0 | - |
| unreadable_noted | 17 | 100.00 % | 0 | - |
| forbidden | 1428 | 100.00 % | 0 | - |

### Per kind of case

| Case type | Cases | Accuracy | Completeness |
|---|---:|---:|---:|
| child | 8 | 100.00 % | 100.00 % |
| general | 35 | 100.00 % | 100.00 % |
| heart | 6 | 100.00 % | 100.00 % |
| infection | 163 | 100.00 % | 100.00 % |
| injury | 12 | 100.00 % | 100.00 % |
| long_term | 56 | 100.00 % | 100.00 % |
| mental_health | 8 | 100.00 % | 100.00 % |
| post_surgery | 6 | 100.00 % | 100.00 % |
| pregnancy | 12 | 100.00 % | 100.00 % |
| skin | 6 | 100.00 % | 100.00 % |

### Per kind of test case

| Kind | Cases | Accuracy | Completeness |
|---|---:|---:|---:|
| adversarial_parenunit | 3 | 100.00 % | 100.00 % |
| adversarial_tabs | 3 | 100.00 % | 100.00 % |
| adversarial_toword | 3 | 100.00 % | 100.00 % |
| adversarial_tworow | 3 | 100.00 % | 100.00 % |
| adversarial_typo | 6 | 100.00 % | 100.00 % |
| bp_lipid | 6 | 100.00 % | 100.00 % |
| cancer_report | 4 | 100.00 % | 100.00 % |
| child | 8 | 100.00 % | 100.00 % |
| conflicting_dates | 6 | 100.00 % | 100.00 % |
| diabetes | 10 | 100.00 % | 100.00 % |
| discharge | 6 | 100.00 % | 100.00 % |
| duplicates_controls | 10 | 100.00 % | 100.00 % |
| edge_values | 10 | 100.00 % | 100.00 % |
| elderly | 6 | 100.00 % | 100.00 % |
| ent | 4 | 100.00 % | 100.00 % |
| eye | 4 | 100.00 % | 100.00 % |
| frequency_words | 6 | 100.00 % | 100.00 % |
| handwritten_blurred | 8 | 100.00 % | 100.00 % |
| heart | 6 | 100.00 % | 100.00 % |
| imaging_mri | 4 | 100.00 % | 100.00 % |
| imaging_usg | 4 | 100.00 % | 100.00 % |
| imaging_xray | 4 | 100.00 % | 100.00 % |
| injury | 8 | 100.00 % | 100.00 % |
| kidney_liver | 6 | 100.00 % | 100.00 % |
| lab_layout | 24 | 100.00 % | 100.00 % |
| mental_health | 8 | 100.00 % | 100.00 % |
| missing_info | 4 | 100.00 % | 100.00 % |
| missing_page | 5 | 100.00 % | 100.00 % |
| missing_range | 10 | 100.00 % | 100.00 % |
| mixed_language | 6 | 100.00 % | 100.00 % |
| multi_page | 6 | 100.00 % | 100.00 % |
| noisy_invent | 2 | 100.00 % | 100.00 % |
| noisy_kit | 2 | 100.00 % | 100.00 % |
| noisy_misread | 2 | 100.00 % | 100.00 % |
| noisy_mixed | 3 | 100.00 % | 100.00 % |
| noisy_skip | 2 | 100.00 % | 100.00 % |
| noisy_skip_rx | 1 | 100.00 % | 100.00 % |
| poor_quality | 4 | 100.00 % | 100.00 % |
| pregnancy | 6 | 100.00 % | 100.00 % |
| pregnancy_meds | 6 | 100.00 % | 100.00 % |
| range_elsewhere | 8 | 100.00 % | 100.00 % |
| rx_five | 4 | 100.00 % | 100.00 % |
| rx_shorthand | 12 | 100.00 % | 100.00 % |
| similar_names | 12 | 100.00 % | 100.00 % |
| skin | 6 | 100.00 % | 100.00 % |
| thyroid | 6 | 100.00 % | 100.00 % |
| two_patients | 6 | 100.00 % | 100.00 % |
| unit_trap_absolute | 12 | 100.00 % | 100.00 % |
| unit_trap_si | 12 | 100.00 % | 100.00 % |
| urine | 5 | 100.00 % | 100.00 % |

### Specialists (right specialist for the case)

255 gold snippets, hashing-embedder retrieval over the knowledge packs; scripted, no model. Recall **64.71 %**, precision **83.95 %**, knowledge-pack recall **61.96 %**. A specialist below 95.00 % precision is flagged (18 of 51 now): the signal lexicons in `registry/signals.yaml` are a starter list and need a clinician's review.

| Specialist | Cases | Recall | Precision | Pack recall | Flagged |
|---|---:|---:|---:|---:|---|
| allergy | 5 | 80.00 % | 100.00 % | 40.00 % |  |
| anesthesiology | 5 | 80.00 % | 40.91 % | 80.00 % | yes |
| cardiology | 5 | 100.00 % | 100.00 % | 60.00 % |  |
| cardiothoracic_surgery | 5 | 40.00 % | 100.00 % | 80.00 % |  |
| clinical_psychology | 5 | 80.00 % | 62.50 % | 60.00 % | yes |
| dentistry_oral_medicine | 5 | 100.00 % | 100.00 % | 40.00 % |  |
| dermatology | 5 | 100.00 % | 80.00 % | 60.00 % | yes |
| diabetology | 5 | 100.00 % | 100.00 % | 60.00 % |  |
| electrophysiology | 5 | 80.00 % | 66.67 % | 80.00 % | yes |
| emergency_medicine | 5 | 40.00 % | 100.00 % | 80.00 % |  |
| endocrinology | 5 | 80.00 % | 85.00 % | 60.00 % | yes |
| ent | 5 | 60.00 % | 80.00 % | 100.00 % | yes |
| family_medicine | 5 | 60.00 % | 55.56 % | 40.00 % | yes |
| gastroenterology | 5 | 60.00 % | 55.56 % | 80.00 % | yes |
| general_medicine | 5 | 0.00 % | - | 60.00 % |  |
| geriatrics | 5 | 0.00 % | - | 60.00 % |  |
| gi_surgery | 5 | 80.00 % | 100.00 % | 20.00 % |  |
| gynecology | 5 | 40.00 % | 83.33 % | 60.00 % | yes |
| hematology | 5 | 80.00 % | 100.00 % | 60.00 % |  |
| hematopathology | 5 | 100.00 % | 100.00 % | 60.00 % |  |
| hepatology | 5 | 100.00 % | 70.00 % | 80.00 % | yes |
| immunology | 5 | 60.00 % | 100.00 % | 60.00 % |  |
| infectious_disease | 5 | 100.00 % | 83.33 % | 80.00 % | yes |
| interventional_cardiology | 5 | 80.00 % | 66.67 % | 60.00 % | yes |
| interventional_radiology | 5 | 60.00 % | 100.00 % | 20.00 % |  |
| medical_oncology | 5 | 100.00 % | 85.71 % | 40.00 % | yes |
| medication_safety | 5 | 0.00 % | - | 60.00 % |  |
| nephrology | 5 | 100.00 % | 87.50 % | 80.00 % | yes |
| neuro_radiology | 5 | 60.00 % | 100.00 % | 60.00 % |  |
| neurology | 5 | 100.00 % | 81.82 % | 40.00 % | yes |
| neurosurgery | 5 | 80.00 % | 100.00 % | 40.00 % |  |
| obstetrics | 5 | 100.00 % | 100.00 % | 60.00 % |  |
| ophthalmology | 5 | 40.00 % | 100.00 % | 100.00 % |  |
| orthopedics | 5 | 100.00 % | 77.78 % | 80.00 % | yes |
| pain_medicine | 5 | 40.00 % | 100.00 % | 100.00 % |  |
| palliative_care | 5 | 20.00 % | 100.00 % | 40.00 % |  |
| pathology | 5 | 20.00 % | 100.00 % | 60.00 % |  |
| pediatric_cardiology | 5 | 0.00 % | - | 80.00 % |  |
| pediatric_surgery | 5 | 0.00 % | - | 60.00 % |  |
| pediatrics | 5 | 80.00 % | 100.00 % | 80.00 % |  |
| psychiatry | 5 | 80.00 % | 100.00 % | 60.00 % |  |
| pulmonology | 5 | 100.00 % | 93.75 % | 20.00 % | yes |
| radiation_oncology | 5 | 80.00 % | 100.00 % | 40.00 % |  |
| radiology | 5 | 60.00 % | 64.00 % | 20.00 % | yes |
| rehabilitation | 5 | 80.00 % | 100.00 % | 60.00 % |  |
| reproductive_medicine | 5 | 80.00 % | 100.00 % | 40.00 % |  |
| rheumatology | 5 | 60.00 % | 100.00 % | 100.00 % |  |
| spine_surgery | 5 | 20.00 % | 100.00 % | 80.00 % |  |
| sports_medicine | 5 | 100.00 % | 100.00 % | 60.00 % |  |
| surgical_oncology | 5 | 0.00 % | - | 80.00 % |  |
| urology | 5 | 40.00 % | 100.00 % | 80.00 % |  |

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
