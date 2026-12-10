# Clinical validation protocol

## Status lifecycle

`DRAFT` -> `RESEARCH_CHECKED` -> `CLINICIAN_REVIEW_PENDING` -> `CLINICALLY_APPROVED` -> (`ADJUDICATED` where disagreement) ; any -> `RETIRED`

| Status | Entry condition | Who |
|---|---|---|
| DRAFT | Generated from a template. **All v0.1 records** | Generator |
| RESEARCH_CHECKED | Every clinical claim in the record has been compared with a verified, current source in the registry, and the claim-level check is recorded in `evidence_references.jsonl` | Research reviewer (not the generating model) |
| CLINICIAN_REVIEW_PENDING | Queued with an assigned reviewer | Coordinator |
| CLINICALLY_APPROVED | A qualified clinician (right specialty, registered practitioner) has signed the review in `07_GOVERNANCE/clinical_review_register.csv`: reviewer ID, date, decision, edits | Clinician |
| ADJUDICATED | Two reviewers disagreed and a third resolved it, or a P1/P2 record had its mandatory second review | Adjudicator |
| RETIRED | Outdated (guideline change), unsafe, duplicated or superseded. Kept for lineage, excluded from scoring | Owner |

**Hard rules**

- The validator fails a build if any record is `CLINICALLY_APPROVED` or `ADJUDICATED` without a documented review. An AI-generated answer can never validate itself.
- No AI model can move a record past `RESEARCH_CHECKED`.

## Review priorities

| Priority | Records | Reviewers |
|---|---|---|
| P1 | critical risk | Specialist and an independent adjudicator. Emergency-triage and must-not-miss items reviewed first |
| P2 | high risk | Specialist and a second clinician |
| P3 / P4 | moderate / low | One clinician |

Add a **clinical pharmacist** for any record with medication-safety findings, and for the whole `safety_rules.jsonl` library before any record that depends on it is approved.

## What the reviewer checks (per record)

1. The scenario is clinically coherent: age, sex, vitals, labs, imaging and timeline fit together, and the values are plausible with consistent units.
2. The working assessment and its certainty are right for the evidence given. Accepted alternatives are complete, and any defensible alternative missing from the list is added.
3. The must-not-miss list and the triage level are correct for Indian practice. The jurisdiction is recorded if it differs elsewhere.
4. Medication-safety findings are true (no false positives) and complete (no missed critical issue). Brand-to-generic mappings are correct.
5. Incorrect interpretations and unsafe advice are genuinely incorrect or unsafe.
6. Rubric levels are right. Anything marked `critical_failure_if_missed` must truly be critical.
7. Sources support the claims. Superseded guidance is flagged for update.

## Inter-rater reliability and calibration

- Double-review a 10% stratified sample of P3/P4 records.
- Report Cohen's kappa on triage level and on rubric-criterion validity.
- Before an LLM judge is used to score Rohini, calibrate it against clinician grading on at least 100 tasks and report agreement per dimension. The judge never grades blind-partition tasks it was calibrated on.

## Re-validation triggers

Re-validate when:

- a guideline in the source registry changes (watch the ADA every December, GINA in May, GOLD in November, and KDIGO updates)
- a regulatory drug alert is issued (CDSCO / PvPI / FDA / MHRA)
- a reviewer reports a defect
