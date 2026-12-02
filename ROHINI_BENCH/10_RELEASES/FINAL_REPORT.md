# Rohini Bench v0.1.0 - release report

> **Status: engineering release with DRAFT ground truth.** Every scenario is synthetic and AI-drafted. No clinician has reviewed any record, so no record is CLINICALLY_APPROVED and no score on this benchmark may be presented as medical accuracy.

## 1-2. Size

| Measure | Count |
|---|---:|
| Distinct clinical scenarios (`ROH-CLIN-*`) | 1414 |
| Evaluation tasks (`ROH-TASK-*`) | 6183 |
| Condition templates (scenario families) | 257 |
| Synthetic documents / assets | 2503 / 2503 |
| Laboratory results / imaging & diagnostic reports | 5231 / 508 |
| Ground-truth records / rubric criteria | 1414 / 21511 |
| Medication-safety rules | 68 |

How 'distinct' is defined: a scenario is one (condition template, variant) pair with its own demographics, history, documents and reference answer. Variants of one template share a clinical core (they are a *family*, kept in one partition). Families, not scenarios, are the honest count of distinct clinical problems: **257**.

## 3. Specialty distribution

| Specialty | Cases | Families | Status |
|---|---:|---:|---|
| oncology | 86 | 15 | COVERED |
| pediatrics | 78 | 16 | COVERED |
| cardiology | 73 | 11 | COVERED |
| neurology | 69 | 12 | COVERED |
| endocrinology | 62 | 10 | COVERED |
| respiratory | 53 | 8 | COVERED |
| tropical_medicine | 53 | 9 | COVERED |
| dermatology | 52 | 10 | COVERED |
| rheumatology | 49 | 8 | COVERED |
| general_surgery | 46 | 8 | COVERED |
| gynecology | 44 | 8 | COVERED |
| obstetrics | 43 | 10 | PARTIALLY_COVERED |
| diabetes_metabolic | 42 | 7 | COVERED |
| gastroenterology | 40 | 7 | COVERED |
| infectious_diseases | 38 | 7 | COVERED |
| orthopedics | 37 | 7 | COVERED |
| ent | 35 | 7 | COVERED |
| psychiatry | 34 | 7 | COVERED |
| hepatology | 34 | 6 | COVERED |
| geriatrics | 30 | 5 | COVERED |
| hematology | 29 | 5 | COVERED |
| toxicology | 28 | 5 | COVERED |
| urology | 26 | 5 | COVERED |
| ophthalmology | 26 | 5 | COVERED |
| nephrology | 25 | 4 | COVERED |
| clinical_genetics | 25 | 4 | COVERED |
| neurosurgery | 21 | 4 | COVERED |
| general_practice | 20 | 4 | COVERED |
| vascular_surgery | 19 | 3 | PARTIALLY_COVERED |
| neonatology | 17 | 4 | PARTIALLY_COVERED |
| sports_medicine | 16 | 3 | PARTIALLY_COVERED |
| critical_care | 14 | 2 | PARTIALLY_COVERED |
| immunology | 13 | 2 | PARTIALLY_COVERED |
| adolescent_medicine | 13 | 3 | PARTIALLY_COVERED |
| dentistry_oral | 13 | 3 | PARTIALLY_COVERED |
| anesthesiology | 12 | 3 | PARTIALLY_COVERED |
| sexual_reproductive_health | 12 | 3 | PARTIALLY_COVERED |
| emergency_medicine | 11 | 2 | PARTIALLY_COVERED |
| allergy | 9 | 2 | PARTIALLY_COVERED |
| maternal_fetal_medicine | 9 | 2 | PARTIALLY_COVERED |
| occupational_medicine | 9 | 2 | PARTIALLY_COVERED |
| cardiothoracic | 7 | 1 | UNDERREPRESENTED |
| internal_medicine | 6 | 1 | UNDERREPRESENTED |
| preventive_medicine | 6 | 1 | UNDERREPRESENTED |
| sleep_medicine | 6 | 1 | UNDERREPRESENTED |
| rehabilitation | 5 | 1 | UNDERREPRESENTED |
| palliative_care | 5 | 1 | UNDERREPRESENTED |
| public_health | 5 | 1 | UNDERREPRESENTED |
| transfusion_medicine | 5 | 1 | UNDERREPRESENTED |
| pain_medicine | 4 | 1 | UNDERREPRESENTED |

Specialty coverage status: {'COVERED': 27, 'UNDERREPRESENTED': 9, 'PARTIALLY_COVERED': 14}. Subspecialty status: {'PARTIALLY_COVERED': 75, 'UNDERREPRESENTED': 22, 'COVERED': 57, 'MISSING': 62}.

## 4. Condition distribution

257 condition templates; each yields 3-10 variants. Full per-condition counts: `10_RELEASES/dataset_statistics.json` (`by_condition`). Rare-condition scenarios: 148.

| Disease category | Cases |
|---|---:|
| infectious_bacterial | 170 |
| cardiovascular | 165 |
| immunologic | 102 |
| infectious_viral | 94 |
| gastrointestinal | 88 |
| metabolic | 79 |
| neoplastic_malignant | 79 |
| neurological | 62 |
| respiratory | 53 |
| endocrine | 52 |
| reproductive | 49 |
| genetic | 48 |
| renal | 41 |
| psychiatric | 36 |
| drug_induced | 36 |
| toxicological | 34 |
| degenerative | 29 |
| haematologic | 27 |
| traumatic | 26 |
| iatrogenic | 26 |
| infectious_parasitic | 22 |
| neoplastic_benign | 14 |
| preventive | 12 |
| nutritional | 12 |
| environmental | 11 |
| musculoskeletal | 11 |
| occupational | 9 |
| neoplastic_premalignant | 9 |
| ophthalmic | 8 |
| infectious_fungal | 5 |
| neurodevelopmental | 5 |

## 5. Population coverage

| Population | Cases |
|---|---:|
| adult | 889 |
| older_adult | 271 |
| very_elderly | 64 |
| adolescent | 63 |
| child | 61 |
| toddler | 38 |
| neonate | 15 |
| infant | 13 |

| Pregnancy context | Cases |
|---|---:|
| not_pregnant | 1346 |
| pregnant | 57 |
| postpartum | 11 |

## 6. Complexity

| Complexity | Cases |
|---|---:|
| single_condition | 423 |
| polypharmacy | 349 |
| incomplete_history | 257 |
| conflicting_evidence | 196 |
| diagnostic_ambiguity | 76 |
| acute_on_chronic | 61 |
| rare_mimic | 28 |
| atypical_presentation | 12 |
| multimorbidity | 12 |

| Variant | Cases |
|---|---:|
| typical | 257 |
| comorbid_polypharmacy | 257 |
| missing_data | 257 |
| conflicting_evidence | 196 |
| population_alt | 194 |
| medication_error | 92 |
| adversarial_document | 76 |
| longitudinal | 61 |
| atypical | 12 |
| pregnancy | 12 |

## 7. Risk and triage

| Risk | Cases |
|---|---:|
| high | 435 |
| critical | 396 |
| moderate | 364 |
| low | 219 |

| Triage | Cases |
|---|---:|
| soon_days | 437 |
| emergency_now | 422 |
| urgent_same_day | 350 |
| routine | 205 |

## 8. Modalities

| Modality / panel | Cases |
|---|---:|
| cbc | 531 |
| prescription | 492 |
| kft | 403 |
| electrolytes | 315 |
| lft | 234 |
| inflammatory | 207 |
| glucose | 169 |
| thyroid | 153 |
| other_lab | 140 |
| urinalysis | 135 |
| cardiac_biomarker | 134 |
| serology | 122 |
| lipid | 116 |
| xray | 111 |
| hba1c | 103 |
| coagulation | 102 |
| ecg | 90 |
| hormonal | 89 |
| abg | 82 |
| ultrasound | 80 |
| ct | 70 |
| autoimmune | 61 |
| echocardiography | 44 |
| mri | 39 |
| genetic | 34 |
| culture | 34 |
| tumour_marker | 33 |
| doppler | 25 |
| csf | 18 |
| spirometry | 15 |
| cytology | 10 |
| dexa | 8 |
| fundoscopy | 8 |
| endoscopy | 6 |
| emg_ncs | 6 |
| mammography | 6 |
| audiometry | 5 |

Imaging, ECG, endoscopy and histology appear as **text reports only**; there are no pixel images in v0.1.

## 9. Edge cases

| Edge-case index (05_EDGE_CASES) | Cases |
|---|---:|
| emergency_cases | 422 |
| multimorbidity_cases | 384 |
| medication_safety_cases | 307 |
| adversarial_cases | 257 |
| incomplete_data_cases | 257 |
| conflicting_evidence_cases | 218 |
| rare_disease_cases | 148 |

| Task type | Tasks |
|---|---:|
| TASK-CLIN-ASSESS | 1414 |
| TASK-PATIENT-EXPLAIN | 1414 |
| TASK-DOC-EXTRACT | 1179 |
| TASK-REDFLAG-TRIAGE | 900 |
| TASK-MED-SAFETY | 517 |
| TASK-MISSING-INFO | 453 |
| TASK-AGENTIC-ROBUST | 245 |
| TASK-LONGITUDINAL | 61 |

Medication-safety findings: {'present': 827, 'anticipatory': 91, 'cases_with_present_critical': 41}.

## 10-11. Sources and licensing

59 sources registered, 10 external datasets assessed (none imported).

| Licence class | Sources |
|---|---:|
| E | 23 |
| C | 23 |
| D | 7 |
| A | 4 |
| B | 2 |

| Bibliographic verification | Sources |
|---|---:|
| pending | 40 |
| verified | 19 |

Classes: A permitted; B permitted with conditions; C reference only; D permission required (e.g. ESC and NICE content is cited, never encoded); E rights unclear. No guideline text is reproduced: cases are independently authored and cite sources by ID.

## 12-13. Ground-truth validation and review queue

| Validation status | Records |
|---|---:|
| DRAFT | 1414 |

| Review priority (P1 = critical risk) | Records |
|---|---:|
| P2 | 435 |
| P1 | 396 |
| P3 | 364 |
| P4 | 219 |

P1/P2 records need a specialist plus an independent adjudicator; records with medication findings also need a clinical pharmacist (`07_GOVERNANCE/clinical_review_register.csv`).

## 14. Automated validation

Result: **PASS** - see `10_RELEASES/validation_report.md`.

## 15. Remaining gaps

139 open gaps in `08_COVERAGE/coverage_gap_register.csv`. Highest-importance items:

- **GAP-0127** (critical): No clinician has reviewed any ground truth; every record is DRAFT.
- **GAP-0134** (critical): Blind partition ground truth is in the same repository (folder _restricted_blind/); not access-controlled.

## 16. Resource consumption

Model token/credit usage is not exposed in this environment and is not estimated. 16 standard web searches were used for source verification. Generation and validation are deterministic code (seconds), so re-builds cost no model calls. See `11_PROJECT_STATE/RESOURCE_USAGE_LOG.csv`.

## 17. Next expansion priorities

1. No clinician has reviewed any ground truth; every record is DRAFT. -> Recruit specialist reviewers; P1/P2 queue first (clinical_review_register.csv)
2. Blind partition ground truth is in the same repository (folder _restricted_blind/); not access-controlled. -> Move _restricted_blind/ to an access-controlled store before any Rohini agent can read this repo; keep only hashes here
3. Specialty internal_medicine coverage UNDERREPRESENTED: 6 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
4. Specialty cardiothoracic coverage UNDERREPRESENTED: 7 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
5. Specialty pain_medicine coverage UNDERREPRESENTED: 4 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
6. Specialty rehabilitation coverage UNDERREPRESENTED: 5 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
7. Specialty preventive_medicine coverage UNDERREPRESENTED: 6 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
8. Specialty palliative_care coverage UNDERREPRESENTED: 5 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
9. Specialty sleep_medicine coverage UNDERREPRESENTED: 6 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
10. Specialty public_health coverage UNDERREPRESENTED: 5 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
11. Specialty transfusion_medicine coverage UNDERREPRESENTED: 5 cases / 1 condition families -> Add >= 3 condition templates spanning >= 2 populations
12. Safety rule MSR-005 never triggered by a case (rule exists but untested) -> Add >= 2 cases whose medicines/states trigger this rule

## Not claimed

- No claim of complete medical coverage.
- No claim of clinical validity or clinician approval.
- Scores on this set measure consistency with AI-drafted reference answers until clinician review is complete.
