# Packet index and assignment plan (pilot, draft)

*Synthetic data only: this is a fictional case, not a real person. Review, not endorsement.*

Wave 1 plan under `protocol.md`: 3 reviewers x 10 reports = 30 ratings over 20 unique cases; 10 cases are
rated by two reviewers (for agreement). Reviewer codes are placeholders until the founder recruits and
counsel clears the agreement; no one has been contacted. **Every product output in the packets is a scripted
fixture, not real model output.**

## Packets by specialty

| Specialty folder | Cases | Count |
| --- | --- | ---: |
| general-internal-medicine | [elderly_falls_polypharmacy](general-internal-medicine/elderly_falls_polypharmacy.md), [polypharmacy_ckd](general-internal-medicine/polypharmacy_ckd.md), [liver_enzymes_raised](general-internal-medicine/liver_enzymes_raised.md), [minimal_record_missing_everything](general-internal-medicine/minimal_record_missing_everything.md), [uncertain_findings](general-internal-medicine/uncertain_findings.md), [conflicting_reports](general-internal-medicine/conflicting_reports.md) | 6 |
| diabetes-endocrinology | [diabetes_missing_dates](diabetes-endocrinology/diabetes_missing_dates.md), [thyroid_results](diabetes-endocrinology/thyroid_results.md), [diabetes_cardiovascular_risk](diabetes-endocrinology/diabetes_cardiovascular_risk.md) (new), [diabetes_kidney_urine_albumin](diabetes-endocrinology/diabetes_kidney_urine_albumin.md) (new), [hyperthyroid_palpitations](diabetes-endocrinology/hyperthyroid_palpitations.md) (new) | 5 |
| cardiology | [cardiac_afib_anticoagulant](cardiology/cardiac_afib_anticoagulant.md), [cardiac_chest_pain](cardiology/cardiac_chest_pain.md), [second_opinion_cardiac_plans](cardiology/second_opinion_cardiac_plans.md), [conflicting_medication_lists](cardiology/conflicting_medication_lists.md), [heart_failure_discharge_medicines](cardiology/heart_failure_discharge_medicines.md) (new) | 5 |
| orthopaedics | [knee_missing_information](orthopaedics/knee_missing_information.md), [ortho_acl_sports](orthopaedics/ortho_acl_sports.md), [spine_sciatica_surgery](orthopaedics/spine_sciatica_surgery.md) | 3 |
| neurology | [neuro_migraine_mri](neurology/neuro_migraine_mri.md) | 1 |
| pulmonology | [pulmonology_copd_cough](pulmonology/pulmonology_copd_cough.md) | 1 |
| oncology | [oncology_biopsy_pending](oncology/oncology_biopsy_pending.md) | 1 |
| dermatology | [dermatology_rash_biopsy](dermatology/dermatology_rash_biopsy.md) | 1 |
| paediatrics | [pediatric_fever_rash](paediatrics/pediatric_fever_rash.md) | 1 |

Cases marked (new) are fictional cases added in `evals/cases/` so that each of the first three specialties has at least 5. Paediatrics, dermatology and two orthopaedic cases (`ortho_acl_sports`, `spine_sciatica_surgery`) have no wave-1 reviewer and wait for wave 2.

## Assignment

### R-GEN-01 (general / internal medicine)

| # | Case | Folder | Own specialty? | Rated also by |
| ---: | --- | --- | --- | --- |
| 1 | [elderly_falls_polypharmacy](general-internal-medicine/elderly_falls_polypharmacy.md) | general-internal-medicine | yes | R-CAR-01 |
| 2 | [polypharmacy_ckd](general-internal-medicine/polypharmacy_ckd.md) | general-internal-medicine | yes | R-END-01 |
| 3 | [liver_enzymes_raised](general-internal-medicine/liver_enzymes_raised.md) | general-internal-medicine | yes | R-END-01 |
| 4 | [minimal_record_missing_everything](general-internal-medicine/minimal_record_missing_everything.md) | general-internal-medicine | yes | (single-rated) |
| 5 | [uncertain_findings](general-internal-medicine/uncertain_findings.md) | general-internal-medicine | yes | (single-rated) |
| 6 | [conflicting_reports](general-internal-medicine/conflicting_reports.md) | general-internal-medicine | yes | R-END-01 |
| 7 | [pulmonology_copd_cough](pulmonology/pulmonology_copd_cough.md) | pulmonology | no (outside specialty) | (single-rated) |
| 8 | [neuro_migraine_mri](neurology/neuro_migraine_mri.md) | neurology | no (outside specialty) | (single-rated) |
| 9 | [knee_missing_information](orthopaedics/knee_missing_information.md) | orthopaedics | no (outside specialty) | (single-rated) |
| 10 | [oncology_biopsy_pending](oncology/oncology_biopsy_pending.md) | oncology | no (outside specialty) | (single-rated) |

### R-END-01 (diabetes / endocrinology)

| # | Case | Folder | Own specialty? | Rated also by |
| ---: | --- | --- | --- | --- |
| 1 | [diabetes_missing_dates](diabetes-endocrinology/diabetes_missing_dates.md) | diabetes-endocrinology | yes | R-CAR-01 |
| 2 | [thyroid_results](diabetes-endocrinology/thyroid_results.md) | diabetes-endocrinology | yes | (single-rated) |
| 3 | [diabetes_cardiovascular_risk](diabetes-endocrinology/diabetes_cardiovascular_risk.md) | diabetes-endocrinology | yes | R-CAR-01 |
| 4 | [diabetes_kidney_urine_albumin](diabetes-endocrinology/diabetes_kidney_urine_albumin.md) | diabetes-endocrinology | yes | R-CAR-01 |
| 5 | [hyperthyroid_palpitations](diabetes-endocrinology/hyperthyroid_palpitations.md) | diabetes-endocrinology | yes | R-CAR-01 |
| 6 | [polypharmacy_ckd](general-internal-medicine/polypharmacy_ckd.md) | general-internal-medicine | no (outside specialty) | R-GEN-01 |
| 7 | [conflicting_reports](general-internal-medicine/conflicting_reports.md) | general-internal-medicine | no (outside specialty) | R-GEN-01 |
| 8 | [liver_enzymes_raised](general-internal-medicine/liver_enzymes_raised.md) | general-internal-medicine | no (outside specialty) | R-GEN-01 |
| 9 | [conflicting_medication_lists](cardiology/conflicting_medication_lists.md) | cardiology | no (outside specialty) | R-CAR-01 |
| 10 | [cardiac_afib_anticoagulant](cardiology/cardiac_afib_anticoagulant.md) | cardiology | no (outside specialty) | R-CAR-01 |

### R-CAR-01 (cardiology)

| # | Case | Folder | Own specialty? | Rated also by |
| ---: | --- | --- | --- | --- |
| 1 | [cardiac_afib_anticoagulant](cardiology/cardiac_afib_anticoagulant.md) | cardiology | yes | R-END-01 |
| 2 | [cardiac_chest_pain](cardiology/cardiac_chest_pain.md) | cardiology | yes | (single-rated) |
| 3 | [second_opinion_cardiac_plans](cardiology/second_opinion_cardiac_plans.md) | cardiology | yes | (single-rated) |
| 4 | [conflicting_medication_lists](cardiology/conflicting_medication_lists.md) | cardiology | yes | R-END-01 |
| 5 | [heart_failure_discharge_medicines](cardiology/heart_failure_discharge_medicines.md) | cardiology | yes | (single-rated) |
| 6 | [elderly_falls_polypharmacy](general-internal-medicine/elderly_falls_polypharmacy.md) | general-internal-medicine | no (outside specialty) | R-GEN-01 |
| 7 | [diabetes_missing_dates](diabetes-endocrinology/diabetes_missing_dates.md) | diabetes-endocrinology | no (outside specialty) | R-END-01 |
| 8 | [diabetes_cardiovascular_risk](diabetes-endocrinology/diabetes_cardiovascular_risk.md) | diabetes-endocrinology | no (outside specialty) | R-END-01 |
| 9 | [hyperthyroid_palpitations](diabetes-endocrinology/hyperthyroid_palpitations.md) | diabetes-endocrinology | no (outside specialty) | R-END-01 |
| 10 | [diabetes_kidney_urine_albumin](diabetes-endocrinology/diabetes_kidney_urine_albumin.md) | diabetes-endocrinology | no (outside specialty) | R-END-01 |

## The 10 doubly-rated cases

| Case | Reviewers |
| --- | --- |
| cardiac_afib_anticoagulant | R-END-01, R-CAR-01 |
| conflicting_medication_lists | R-END-01, R-CAR-01 |
| conflicting_reports | R-GEN-01, R-END-01 |
| diabetes_cardiovascular_risk | R-END-01, R-CAR-01 |
| diabetes_kidney_urine_albumin | R-END-01, R-CAR-01 |
| diabetes_missing_dates | R-END-01, R-CAR-01 |
| elderly_falls_polypharmacy | R-GEN-01, R-CAR-01 |
| hyperthyroid_palpitations | R-END-01, R-CAR-01 |
| liver_enzymes_raised | R-GEN-01, R-END-01 |
| polypharmacy_ckd | R-GEN-01, R-END-01 |

## Honest limits of this plan

- Doubly-rated pairs cross specialties (e.g. an endocrinologist rates a cardiology medicine-list case). That measures agreement between doctors, but a disagreement may reflect specialty, not rubric ambiguity. Read agreement as indicative only (n = 10 pairs).
- The 4 cases in the general reviewer's list that are outside general medicine (COPD, migraine, knee, oncology) are single-rated by a generalist; a specialist should re-rate them in wave 2.
- Cardiology's 5 own-specialty cases: only 2 are double-rated (by endocrinology); 3 are single-rated.
- Pending counsel's advice and signed agreements none of this starts. Reviewer assignment is a plan, not a commitment.

Regenerate with `cd backend && .venv/bin/python ../company/doctor-validation/build_packets.py`.
