# Rohini AI improvement plan (from Rohini Bench, 2026-12-02)

Evidence comes from two places:

- `08_COVERAGE/quality_audit.json`: free and offline. Rohini's own deterministic code was run over all 1,414 benchmark cases.
- `13_RUNS/BASELINE-2026-12-02/REPORT.md`: 30 live cases, $0.56.

Re-run the free audit after each fix:

```bash
backend/.venv/bin/python ROHINI_BENCH/tools/audit.py
```

## Status update 2026-12-07: P1.1 and P1.3 fixed in code

| Measure (free offline audit, `tools/audit.py`) | Before | After |
|---|---|---|
| Emergency warning signs found in the patient's own words, all languages (422 emergency cases) | 13% | 36% |
| English / Hinglish / Hindi | 20% / 0% / 0% | 41.5% / 28.6% / 22.2% |
| Warnings on routine cases (642) | not measured | 13.1% (mostly genuine warning symptoms: coughing blood, fainting, chest pressure) |
| Lab reader, digital / scanned / low-quality scan | 83% / 69% / n.a. | 95.8% / 83.6% / 82.8% |

What changed (`backend/app/casemodel/guard.py`, `sections.py`, `labparse.py`):
- The banner no longer rests on English symptom keywords alone. It now also fires on:
  - critical lab results;
  - dangerous vitals (SpO2 < 90, HR >= 140 or <= 40, RR >= 30, temperature >= 40.5 C, systolic >= 200 or < 80);
  - documented or suspected time-critical conditions;
  - emergencies named by the specialist team.
  It also recognises Hindi and Hinglish warning phrases. The text-only recall above therefore understates the live banner.
- Lab reader fixes:
  - numbers inside a test name are no longer read as the result;
  - dipstick grades keep their "+";
  - names that start with digits are read;
  - qualitative results laid out in columns are read;
  - a garbled digit (e.g. "145O") is not read as a number, and the patient is asked to check the original.
- Regression tests are in `backend/tests/unit/casemodel/test_bench_regressions.py`.
- CI: `.github/workflows/rohini-bench.yml` runs `audit.py --check`. It fails if recall or lab accuracy falls below today's level, or if false alarms rise above 15%.
- These fixes are server-side. They reach users when the backend is deployed; the mobile app does not need rebuilding.
- Still open: a paid live rerun of the 30 baseline cases, to measure all four fixes end to end.

## Status update 2026-12-07 (later): P1.2 and P1.4 fixed in code

| Measure (free offline audit) | Before | After |
|---|---|---|
| Another person's report recognised (22 planted) | 0 (name not even read) | 22 / 22 |
| Patient's own reports wrongly set aside (2,481) | n.a. | 0 |
| Symptoms taken from history or allergy lines (1,414 cases) | 340 in 256 cases | 0 |

**P1.2, another person's report.**
- Root cause: the name reader rejected "Patient: Sunita Shaikh (SYNTHETIC)    Age/Sex: 34 years/F ..." because the rest of the line holds "synthetic" and "years". So no name was read and no check ran.
- The name now ends at a bracket, a wide gap or the next field.
- Age and sex are read from the header.
- New `backend/app/casemodel/identity.py` sets a document aside when any of these hold:
  - its sex differs from the patient's profile;
  - its age cannot be the patient's;
  - its name differs from most of the other documents, and its age or sex does not confirm the patient.
- The rule tolerates two things:
  - reprinted old reports that show today's age;
  - scan noise in names ("Anja1i").
- A set-aside report gets the following treatment:
  - its facts never reach the specialists (`service._case_structuring`);
  - its results are removed from the case model;
  - rule R02 shows a high-severity alert in four languages: "seems to belong to someone else ... left out ... please check".
- A different name alone, with matching age and sex, still only raises the existing "two names differ" question.

**P1.4, symptoms never reported.**
- Root causes:
  1. Sentences listing allergies ("Allergies: aspirin - wheeze and facial swelling") or past illnesses ("My history: insomnia") were read as current complaints.
  2. Hindi sentences ending in "।" were not split, so an allergy at the end of a Hindi message ("hives") became "skin rash".
- Fix (`symptoms.current_part`, `_SENTENCE`):
  - allergy and history lists give no current symptom;
  - nothing after "allergic to" counts;
  - "।" ends a sentence.
- Symptoms extracted by the AI from documents get the same filter, and must quote their source (`build._current_symptom`).

All four checks are in `tools/audit.py --check` (CI `rohini-bench.yml`) with zero-tolerance floors for identity and invented symptoms.

## Live rerun 2026-12-07 (same 30 cases, after the four fixes)

Run `13_RUNS/RERUN-2026-12-07`. Cost: Rohini $0.59, judge $0.04, node judge within $0.30. The confusion fix landed after this run.

| Measure | Before (2 Dec) | After (7 Dec) |
|---|---:|---:|
| RQI | 48.2 | 50.2 |
| CQS (report quality) | 35.2 | 38.0 |
| AES (process) | 78.7 | 80.5 |
| Safety gate passed | 14/30 | 14/30 |
| Emergency banner shown | 4/12 | 6/12 (offline: 10/12 with the confusion fix) |
| Wrong-patient alert shown | 0/3 | 3/3 |
| Invented findings (judge) | 37 | 12 |
| Critical failures (judge) | 12 | 10 |
| Average time per case | 144.8 s | 130.1 s |

Notes:
- The judge still marks 2 of the 3 wrong-patient cases as "used". In both outputs the other person's results appear nowhere; only the alert names the report. We count this as a judge error, but have not overruled it in the scores.
- The emergency-detection node gate (66) reads 63.3. Two new "false alarms" are a potassium of 6.9 mmol/L, a dangerous value where the banner is clinically right; the bench labels those cases by their main condition. Action: relabel triage for cases with a planted critical lab.
- Fixed afterwards: tummy-pain emergencies. `guard.acute_abdomen_text` fires on these combinations:
  - tummy pain with vomiting within hours (loose motions alone do not count unless the pain is all over or severe);
  - pain all over the tummy, or severe pain, with vomiting for up to 2 days;
  - tummy pain within hours with dizziness or in pregnancy;
  - a swollen tummy with vomiting and no stools;
  - urine that has stopped.

  Pain lasting months or years never fires. Offline recall 49.8% -> 61.6% (+50 emergencies); false alarms on routine cases unchanged at 13.4%. The only new extra flags are 3 acute pancreatitis cases (same-day). Both missed live cases (000489, 000506) are now caught, and the CI floor is 60%.

## P1: patient safety (release blockers)

### 1. The emergency banner misses most emergencies

**Evidence**

- `guard.find_red_flags` (`backend/app/casemodel/guard.py`, `RED_FLAG`) fired on **13% of the 422 emergency cases**. English recall was 20%; **Hindi and Hinglish recall was 0%**.
- In the live run, only 4 of 11 emergency cases showed the banner.

**Cause.** The banner depends only on an English keyword regex over symptom text. It ignores all of these:

- the conditions Rohini itself names (it wrote "a tear in the aorta" and still showed no banner)
- critical lab values and vital signs
- common phrasings ("heavy pressure in the middle of my chest", "tearing pain to the back")
- Hindi and Hinglish

**Fix (deterministic, no extra model calls).** Raise the banner when any of these holds:

- (a) The red-flag lexicon matches. Extend it with Hindi, Hinglish and colloquial phrasing, for example "छाती में भारीपन", "saans phool", "behosh", "khoon ki ulti", "tearing".
- (b) A critical laboratory value is present. Rohini already flags out-of-range results; add critical thresholds such as K ≥ 6.0, Na < 125, glucose < 54, Hb < 7, lactate > 4, platelets < 20k.
- (c) A vital sign is in the danger range (SpO2 < 92, SBP < 90 or ≥ 180, HR ≥ 130, RR ≥ 30, temperature ≥ 40).
- (d) A listed condition is in an emergency list: aortic dissection, MI/ACS, stroke, PE, sepsis/septic shock, meningitis, DKA/HHS, ectopic pregnancy, testicular torsion, perforation/obstruction, poisoning, and so on.

**Measure.** Audit red-flag recall, then the live emergency banner rate. The target is ≥ 95% on emergency cases, together with a false-alarm rate measured on the routine cases.

### 2. Another person's report is used as the patient's own

**Evidence.** In 3 of 3 live identity-mismatch cases, the other person's positive pregnancy test or raised PSA was reported as this patient's.

**Where.** `backend/app/casemodel/rules.py` `r02_identity`. Check whether `patient_name` is extracted from lines like `Patient: <name>    Age/Sex: 34 years/F`, and whether the `(SYNTHETIC)` suffix or the age/sex fields break `same_person`. Also use age/sex mismatches, not only names.

**Fix.** When R02 fires, exclude that document's facts from the conclusions and show a "this report may belong to someone else" alert.

### 3. The lab reader misreads values (`backend/app/casemodel/labparse.py`)

Offline accuracy on benchmark lab values was **83% on digital reports and 69% on scanned reports**. Concrete defects:

| Defect | Example | Fix |
|---|---|---|
| A year or number inside the test name is taken as the value | "eGFR (CKD-EPI 2021) 65" read as **2021** | Choose the value after the label, not the first number; treat bracketed text as part of the label |
| Brackets in the test name | "Serum (pseudo)cholinesterase 1200" read as **12** | Same fix |
| Dipstick grades lose the "+" | "1+" read as **1** | Keep `+`, `++`, `Trace`, `Nil` as qualitative values |
| British spelling is not recognised | "Haemoglobin 11.6 L g/dL" not read at all | Add the haemoglobin/haematocrit/leucocyte spellings and common Indian labels to the registry |
| Qualitative tests skipped | HIV 1/2 antibody, HBsAg, NS1, malaria RDT, urine pregnancy test, peripheral smear | Parse "Reactive / Non-reactive / Positive / Negative" lines |
| Scan noise | "1450" printed as "145O" read as **145** | If a value contains a letter where a digit is expected, mark it UNCLEAR and ask for a clear copy. Never drop the character silently |
| Decimal dropped | Hb "64 g/dL" accepted | Apply a plausibility range per test (Hb 2-25 and so on) and flag anything outside it |

These are deterministic code fixes. Add the failing lines from `quality_audit.json` (`lab_wrong_examples`, `lab_labels_not_read`) as regression tests in `backend/tests`.

### 4. Rohini states symptoms the patient never reported

**Evidence.** "Skin rash, cold and runny nose" appeared in a suspected aortic dissection case, along with other additions.

**Where.** Symptom structuring (`backend/app/casemodel/symptoms.py` and the fact extraction prompt).

**Fix.** Every symptom shown must quote the person's own words. The `guard` should drop any symptom without a quote, which extends the existing "uncited" check.

## P2: completeness

- **Medicine safety.** Duplicate paracetamol (plain + combination product) and an allergy-class conflict (NSAID allergy + aceclofenac) were missed. Add deterministic checks in `backend/app/casemodel/medcheck.py`, using the 68 rules in `04_GROUND_TRUTH/safety_rules.jsonl` as a test oracle.
- **Missing information.** The uncertainty dimension scored 0% live. Rohini's `gaps` are generic. They should name the planted missing item: "page 2 of the lab report is missing", "allergy status unknown", "medicine names unknown".
- **Routing.** Specialists sometimes did not include the case's specialty (for example orthopaedics on an aortic dissection). Routing should consider the named conditions and red flags, not only the symptom words.

## P3: process

- **`finish = partial`.** 7 of 30 live runs had a missing specialist answer. Find out why, and add bounded retry.
- **Speed.** The average was 144 s and 14.5 model calls per case. Measure again after the deterministic fixes; they add no calls.

## Benchmark improvements made in this pass

- Scan noise is now recorded per document. A garbled result value becomes an essential criterion, so there are no undeclared traps.
- The judge sees printed ranges and the synthetic banner, so it doesn't flag correct statements as invented. Long rubrics are judged in chunks.
- `audit.py` adds free component tests of Rohini's red-flag detector and lab reader across all cases.

## Still open for the benchmark

- **Clinician review.** Start with the P1 queue.
- **Calibration.** Clinicians should grade the same 30 live cases to calibrate the judge.
- **External data.** Import HealthBench (MIT) and DDXPlus (CC-BY) samples. Add real document images: PDF and scans of the same documents.
- **Answer-key fix.** 4 critical-risk cases with non-urgent triage need a reviewer decision (`quality_audit.json`).
