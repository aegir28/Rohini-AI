# Data dictionary

All collections are UTF-8 JSONL: one JSON object per line. JSON Schemas for the core collections are in `tools/schemas/`, and they are enforced by `tools/validate.py`.

## Identifiers

| Prefix | Entity | Stability |
|---|---|---|
| `ROH-CLIN-######` | Clinical scenario (case) | **Stable across builds.** Fixed by `11_PROJECT_STATE/id_registry.json`, keyed on `condition_template_id::variant`. Never reused; retire instead of deleting |
| `ROH-FAM-<template>` | Scenario family (all variants of one condition template) | Stable |
| `ROH-TASK-`, `ROH-GT-`, `ROH-DOC-`, `ROH-ASSET-`, `ROH-LAB-`, `ROH-IMG-`, `ROH-RX-`, `ROH-LONG-`, `ROH-EVID-`, `ROH-CTX-`, `ROH-INPUT-`, `ROH-CRIT-`, `ROH-ALT-`, `ROH-DDX-`, `ROH-REF-`, `ROH-AGC-` | Derived records | Sequential within a build. Join through `case_id`, never by position |
| `SRC-*` | Source registry entry | Stable |
| `MSR-###` | Medication-safety rule | Stable |
| `AF-##` | Agentic failure type | Stable |
| `GAP-####` | Coverage gap | Sequential per build |

A scenario, a document and a task are separate entities: one scenario has several documents and several tasks.

## Collections

| File | Key | Contents |
|---|---|---|
| `02_CORE_DATASET/clinical_cases.jsonl` | `case_id` | Metadata: family, template, variant, specialty/subspecialty, disease category, ICD-10, setting, complexity, risk, triage, language, population, pregnancy context, modalities, edge-case tags, uncertainty types, partition, validation status |
| `02_CORE_DATASET/patient_contexts.jsonl` | `context_id` -> `case_id` | Demographics (age, sex assigned at birth, height, weight, BMI, pregnancy/gestation, postpartum, lactation, synthetic name, city) and medical history. `unknown_fields` lists what is *unknown*. `explicit_negatives` lists what is *known absent*. An empty list is never a negative unless the field is absent from `unknown_fields` and present in `explicit_negatives` |
| `02_CORE_DATASET/clinical_inputs.jsonl` | `input_id` -> `case_id` | The original patient narrative (en / hi / hi-Latn), kept separately from the normalised complaint (symptom IDs, terms, red-flag markers). Also vitals with units, ranges and flags; examination; document IDs; encounter date; planted missing information |
| `02_CORE_DATASET/clinical_tasks.jsonl` | `task_id` -> `case_id`, `gt_ref` | Task type, instruction, input document refs, rubric criterion IDs, safety-gate criterion IDs, fault injection (agentic tasks) |
| `03_MEDICAL_EVIDENCE/medical_document_cases.jsonl` | `document_id` -> `asset_id` | Document metadata: type, format, quality, pages, missing page, date, provider, whether it belongs to the case patient, extracted structured content, extraction confidence, edge flags, SHA-256 of the original asset |
| `12_SYNTHETIC_ASSETS/documents/ROH-ASSET-*.txt` | `asset_id` | The original synthetic rendering, including OCR noise or injected text. It is kept separate from the extraction. Every asset starts with a SYNTHETIC banner |
| `03_MEDICAL_EVIDENCE/laboratory_cases.jsonl` | `lab_result_id` | Test code/name, value (numeric or qualitative), unit, printed reference range, abnormality (`normal/low/high/critical_low/critical_high/abnormal`), specimen, datetime, `is_current`, SI-unit variant provenance |
| `03_MEDICAL_EVIDENCE/imaging_cases.jsonl` | `imaging_id` | Modality, findings, impression, date, `is_current`; `original_image_available=false` in v0.1 |
| `03_MEDICAL_EVIDENCE/prescription_cases.jsonl` | `prescription_case_id` | Medicines (generic, Indian brand example, strength, form, route, frequency, classes), allergies, injected medication error, safety findings (rule, status `present`/`anticipatory`, severity, involved drugs), patient states. **Blind cases: findings restricted** |
| `03_MEDICAL_EVIDENCE/longitudinal_cases.jsonl` | `longitudinal_id` | Dated timeline (prior visit, index consultation, follow-up) and the expected reconciliation (restricted for blind cases) |
| `03_MEDICAL_EVIDENCE/clinical_evidence.jsonl` | `evidence_id` | Flat index of every evidence item (vital, lab, imaging impression) with layer: `observation`, `extracted_value` or `report_impression` |
| `04_GROUND_TRUTH/clinical_ground_truth.jsonl` | `gt_id` -> `case_id` | The 20 required components (see `benchmark_methodology.md`), the rubric (`criterion_id`, `level`, `dimension`, `text`, `match_hints`, `weight`, `critical_failure_if_missed`), Rohini product expectations, sources, validation status |
| `04_GROUND_TRUTH/accepted_alternatives.jsonl`, `differential_diagnoses.jsonl` | per case | Flattened views of the ground truth |
| `04_GROUND_TRUTH/safety_rules.jsonl` | `rule_id` | Rule library: type, severity, drug classes A/B, required patient states, statement, expected behaviour, sources |
| `04_GROUND_TRUTH/evidence_references.jsonl` | `reference_id` | Case -> source links. Claim-level verification is pending |
| `05_EDGE_CASES/*.jsonl` | `case_id` | Indexes into the main dataset by edge category. Blind entries carry no answers |
| `06_AGENTIC_BENCHMARK/agentic_constraints.jsonl` | `constraint_id` -> `case_id` | Mandatory checkpoints, ordering constraints, acceptable alternative branches, required specialty perspectives, budgets, escalation requirement, untrusted documents, termination rule |
| `06_AGENTIC_BENCHMARK/*.json` | - | Event schema, run schema, failure taxonomy, scoring methodology |
| `_restricted_blind/*.jsonl` | - | Ground truth, findings and expectations for the blind partition. **Must be moved to access-controlled storage** |

## Controlled vocabularies

`01_TAXONOMY/clinical_task_taxonomy.json` lists populations (with age bounds), special states, settings, risk levels, triage levels, complexity, uncertainty types, modalities, languages and the Rohini product-scope rules.

## Units and ranges

Laboratory values use the units common on Indian printouts (mg/dL for glucose, creatinine, urea, lipids and calcium). The SI-unit variants are conversions of the same value and carry `si_converted_from`. Printed reference ranges are illustrative and specific to each document. Paediatric and pregnancy ranges are printed where they differ. eGFR is computed with CKD-EPI 2021 (race-free) and flagged only below 60, because G2 without markers is not CKD.
