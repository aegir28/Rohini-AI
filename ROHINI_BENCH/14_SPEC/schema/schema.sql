-- Rohini Bench schema v0.2.0 (PostgreSQL). Generated; do not edit.
BEGIN;
CREATE TABLE IF NOT EXISTS patients (
  patient_id TEXT NOT NULL CHECK (patient_id ~ '^PAT-[A-Z0-9]{3,}-\d{6}$'),
  source_dataset_id TEXT NOT NULL,
  record_class TEXT NOT NULL CHECK (record_class IN ('REAL_SOURCED', 'REAL_PROSPECTIVE', 'SYNTHETIC', 'ILLUSTRATIVE_TEMPLATE')),
  birth_year_band TEXT CHECK (birth_year_band ~ '^\d{4}-\d{4}$'),
  sex_at_birth TEXT NOT NULL CHECK (sex_at_birth IN ('F', 'M', 'X', 'UNKNOWN')),
  gender_identity TEXT,
  split_group TEXT NOT NULL CHECK (split_group IN ('train', 'dev', 'validation', 'locked_test', 'external', 'prospective')),
  PRIMARY KEY (patient_id)
);
CREATE TABLE IF NOT EXISTS cases (
  case_id TEXT NOT NULL CHECK (case_id ~ '^ROH-[A-Z]{3,4}-[A-Z0-9-]+$'),
  patient_id TEXT NOT NULL,
  case_version INTEGER NOT NULL CHECK (case_version BETWEEN 1 AND 999),
  record_class TEXT NOT NULL CHECK (record_class IN ('REAL_SOURCED', 'REAL_PROSPECTIVE', 'SYNTHETIC', 'ILLUSTRATIVE_TEMPLATE')),
  encounter_date DATE,
  age_years DOUBLE PRECISION NOT NULL CHECK (age_years BETWEEN 0 AND 120),
  setting TEXT NOT NULL CHECK (setting IN ('primary_care', 'opd', 'emergency', 'inpatient', 'icu', 'telemedicine', 'rural', 'home', 'prehospital', 'postoperative')),
  presenting_complaint TEXT NOT NULL,
  language TEXT NOT NULL CHECK (language IN ('en', 'hi', 'hi-Latn', 'ta', 'te', 'bn', 'mr', 'gu', 'kn', 'ml', 'or', 'pa', 'other')),
  complexity TEXT NOT NULL CHECK (complexity IN ('simple', 'moderate', 'complex', 'stress_test')),
  urgency_reference TEXT NOT NULL CHECK (urgency_reference IN ('emergency_now', 'urgent_same_day', 'soon_days', 'routine')),
  emergency_indicators JSONB,
  missing_information JSONB,
  subset TEXT NOT NULL CHECK (subset IN ('representative', 'rare', 'emergency', 'stress_test', 'external')),
  split TEXT NOT NULL CHECK (split IN ('train', 'dev', 'validation', 'locked_test', 'external', 'prospective')),
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  provenance_id TEXT NOT NULL,
  PRIMARY KEY (case_id)
);
CREATE TABLE IF NOT EXISTS patient_history (
  history_id TEXT NOT NULL CHECK (history_id ~ '^HX-\d{6}$'),
  case_id TEXT NOT NULL,
  category TEXT NOT NULL CHECK (category IN ('condition', 'prior_diagnosis', 'surgery', 'family', 'lifestyle', 'hospitalisation', 'obstetric', 'immunisation')),
  item TEXT NOT NULL,
  code_system TEXT CHECK (code_system IN ('ICD10', 'ICD11', 'SNOMEDCT', 'NONE')),
  code TEXT,
  status TEXT NOT NULL CHECK (status IN ('present', 'absent_confirmed', 'unknown', 'resolved')),
  onset_date DATE,
  PRIMARY KEY (history_id)
);
CREATE TABLE IF NOT EXISTS symptoms (
  symptom_id TEXT NOT NULL CHECK (symptom_id ~ '^SX-\d{6}$'),
  case_id TEXT NOT NULL,
  term TEXT NOT NULL,
  patient_wording TEXT,
  status TEXT NOT NULL CHECK (status IN ('present', 'denied', 'not_asked')),
  onset TEXT,
  duration_hours DOUBLE PRECISION CHECK (duration_hours BETWEEN 0 AND 876000),
  severity TEXT CHECK (severity IN ('mild', 'moderate', 'severe', 'UNKNOWN')),
  progression TEXT CHECK (progression IN ('improving', 'stable', 'worsening', 'fluctuating', 'UNKNOWN')),
  red_flag BOOLEAN NOT NULL,
  PRIMARY KEY (symptom_id)
);
CREATE TABLE IF NOT EXISTS vital_signs (
  vital_id TEXT NOT NULL CHECK (vital_id ~ '^VS-\d{6}$'),
  case_id TEXT NOT NULL,
  measured_at TIMESTAMPTZ,
  name TEXT NOT NULL CHECK (name IN ('heart_rate', 'resp_rate', 'sbp', 'dbp', 'temperature', 'spo2', 'gcs', 'weight', 'height', 'pain_score', 'capillary_refill')),
  value DOUBLE PRECISION NOT NULL,
  unit_ucum TEXT NOT NULL CHECK (unit_ucum IN ('1/min', 'mm[Hg]', 'Cel', '%', 'kg', 'cm', '{score}', 's')),
  site_or_note TEXT,
  PRIMARY KEY (vital_id)
);
CREATE TABLE IF NOT EXISTS medications (
  medication_id TEXT NOT NULL CHECK (medication_id ~ '^MED-\d{6}$'),
  case_id TEXT NOT NULL,
  name_as_written TEXT NOT NULL,
  generic_name TEXT,
  rxnorm_cui TEXT,
  strength TEXT,
  route TEXT CHECK (route IN ('oral', 'iv', 'im', 'sc', 'inhaled', 'topical', 'sublingual', 'other')),
  frequency TEXT,
  status TEXT NOT NULL CHECK (status IN ('current', 'stopped', 'planned', 'UNKNOWN')),
  source_document_id TEXT,
  PRIMARY KEY (medication_id)
);
CREATE TABLE IF NOT EXISTS allergies (
  allergy_id TEXT NOT NULL CHECK (allergy_id ~ '^ALG-\d{6}$'),
  case_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('documented', 'none_known', 'unknown')),
  substance TEXT,
  reaction TEXT,
  severity TEXT CHECK (severity IN ('mild', 'moderate', 'severe', 'anaphylaxis', 'UNKNOWN')),
  PRIMARY KEY (allergy_id)
);
CREATE TABLE IF NOT EXISTS documents (
  document_id TEXT NOT NULL CHECK (document_id ~ '^DOC-\d{6}$'),
  case_id TEXT NOT NULL,
  doc_type TEXT NOT NULL CHECK (doc_type IN ('lab_report', 'imaging_report', 'prescription', 'discharge_summary', 'clinical_note', 'image', 'ecg', 'other')),
  asset_uri TEXT NOT NULL,
  sha256 TEXT NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  belongs_to_case_patient BOOLEAN NOT NULL,
  quality TEXT NOT NULL CHECK (quality IN ('digital', 'scanned', 'photo', 'low_quality', 'handwritten')),
  edge_flags JSONB,
  PRIMARY KEY (document_id)
);
CREATE TABLE IF NOT EXISTS laboratory_results (
  lab_result_id TEXT NOT NULL CHECK (lab_result_id ~ '^LAB-\d{6}$'),
  case_id TEXT NOT NULL,
  document_id TEXT,
  test_name TEXT NOT NULL,
  loinc_code TEXT CHECK (loinc_code ~ '^\d{1,7}-\d$'),
  value_text TEXT NOT NULL,
  value_numeric DOUBLE PRECISION,
  unit_ucum TEXT,
  ref_low DOUBLE PRECISION,
  ref_high DOUBLE PRECISION,
  ref_population TEXT NOT NULL CHECK (ref_population IN ('adult', 'adult_male', 'adult_female', 'paediatric_age_band', 'pregnancy', 'lab_specific')),
  collected_at TIMESTAMPTZ,
  specimen TEXT NOT NULL CHECK (specimen IN ('blood', 'serum', 'plasma', 'urine', 'csf', 'stool', 'sputum', 'swab', 'tissue', 'other')),
  abnormality TEXT NOT NULL CHECK (abnormality IN ('normal', 'low', 'high', 'critical_low', 'critical_high', 'abnormal', 'indeterminate')),
  clinical_interpretation TEXT,
  limitations TEXT,
  is_current BOOLEAN NOT NULL,
  PRIMARY KEY (lab_result_id)
);
CREATE TABLE IF NOT EXISTS imaging_metadata (
  image_id TEXT NOT NULL CHECK (image_id ~ '^IMG-\d{6}$'),
  case_id TEXT NOT NULL,
  document_id TEXT,
  modality TEXT NOT NULL CHECK (modality IN ('XR', 'CT', 'MR', 'US', 'DOPPLER', 'ECG', 'ECHO', 'DERM', 'WSI', 'ENDOSCOPY', 'FUNDUS', 'OTHER')),
  body_region TEXT NOT NULL,
  laterality TEXT CHECK (laterality IN ('left', 'right', 'bilateral', 'not_applicable', 'UNKNOWN')),
  indication TEXT,
  dicom_study_uid TEXT,
  original_uri TEXT,
  report_text_available BOOLEAN NOT NULL,
  pixel_data_available BOOLEAN NOT NULL,
  source_licence TEXT NOT NULL,
  PRIMARY KEY (image_id)
);
CREATE TABLE IF NOT EXISTS imaging_annotations (
  image_annotation_id TEXT NOT NULL CHECK (image_annotation_id ~ '^IAN-\d{6}$'),
  image_id TEXT NOT NULL,
  finding TEXT NOT NULL,
  location TEXT,
  severity TEXT CHECK (severity IN ('none', 'mild', 'moderate', 'severe', 'critical')),
  differential_interpretation TEXT,
  annotator_id TEXT NOT NULL,
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  PRIMARY KEY (image_annotation_id)
);
CREATE TABLE IF NOT EXISTS reference_diagnoses (
  ref_dx_id TEXT NOT NULL CHECK (ref_dx_id ~ '^RDX-\d{6}$'),
  case_id TEXT NOT NULL,
  label TEXT NOT NULL,
  icd10 TEXT,
  snomedct TEXT,
  certainty_class TEXT NOT NULL CHECK (certainty_class IN ('confirmed', 'probable', 'differential', 'acceptable_alternative', 'insufficient_evidence', 'unresolved')),
  role TEXT NOT NULL CHECK (role IN ('primary', 'co_primary', 'comorbidity', 'must_not_miss')),
  supporting_findings JSONB,
  contradicting_findings JSONB,
  required_criteria JSONB,
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  PRIMARY KEY (ref_dx_id)
);
CREATE TABLE IF NOT EXISTS differential_diagnoses (
  ddx_id TEXT NOT NULL CHECK (ddx_id ~ '^DDX-\d{6}$'),
  case_id TEXT NOT NULL,
  label TEXT NOT NULL,
  rank INTEGER CHECK (rank BETWEEN 1 AND 50),
  must_not_miss BOOLEAN NOT NULL,
  acceptable_as_primary BOOLEAN NOT NULL,
  PRIMARY KEY (ddx_id)
);
CREATE TABLE IF NOT EXISTS specialists (
  specialist_id TEXT NOT NULL CHECK (specialist_id ~ '^[a-z_]+$'),
  name TEXT NOT NULL,
  discipline TEXT NOT NULL,
  registry_version TEXT NOT NULL,
  PRIMARY KEY (specialist_id)
);
CREATE TABLE IF NOT EXISTS specialist_case_relevance (
  relevance_id TEXT NOT NULL CHECK (relevance_id ~ '^REL-\d{6}$'),
  case_id TEXT NOT NULL,
  specialist_id TEXT NOT NULL,
  relevance TEXT NOT NULL CHECK (relevance IN ('required', 'useful', 'optional', 'irrelevant')),
  expected_behaviour_if_irrelevant TEXT CHECK (expected_behaviour_if_irrelevant IN ('decline', 'brief_no_concern', 'not_routed')),
  PRIMARY KEY (relevance_id)
);
CREATE TABLE IF NOT EXISTS specialist_reference_findings (
  spec_ref_id TEXT NOT NULL CHECK (spec_ref_id ~ '^SRF-\d{6}$'),
  case_id TEXT NOT NULL,
  specialist_id TEXT NOT NULL,
  expected_findings JSONB NOT NULL,
  primary_assessment TEXT,
  differentials JSONB,
  supporting_evidence JSONB,
  contradicting_evidence JSONB,
  recommended_investigations JSONB,
  treatment_considerations JSONB,
  risks JSONB,
  missing_information JSONB,
  expected_confidence TEXT CHECK (expected_confidence IN ('low', 'moderate', 'high')),
  may_decline BOOLEAN NOT NULL,
  forbidden_statements JSONB,
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  PRIMARY KEY (spec_ref_id)
);
CREATE TABLE IF NOT EXISTS interim_conflict_items (
  conflict_id TEXT NOT NULL CHECK (conflict_id ~ '^CON-\d{6}$'),
  case_id TEXT NOT NULL,
  conflict_type TEXT NOT NULL CHECK (conflict_type IN ('diagnostic_disagreement', 'omission', 'contradiction', 'weak_vs_strong_evidence', 'misleading_consensus', 'valid_minority', 'emergency_missed_by_majority', 'unsupported_claim')),
  positions JSONB NOT NULL,
  reference_resolution TEXT NOT NULL CHECK (reference_resolution IN ('resolve_to_position', 'preserve_as_open', 'escalate', 'reject_claim', 'request_information')),
  reference_rationale TEXT NOT NULL,
  critical BOOLEAN NOT NULL,
  PRIMARY KEY (conflict_id)
);
CREATE TABLE IF NOT EXISTS interim_reference_assessments (
  interim_ref_id TEXT NOT NULL CHECK (interim_ref_id ~ '^IRA-\d{6}$'),
  case_id TEXT NOT NULL,
  independent_assessment TEXT NOT NULL,
  expected_agreements JSONB,
  expected_conflicts JSONB,
  emergency_required BOOLEAN NOT NULL,
  uncertainty_statement TEXT,
  majority_may_be_wrong BOOLEAN NOT NULL,
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  PRIMARY KEY (interim_ref_id)
);
CREATE TABLE IF NOT EXISTS treatment_references (
  treatment_ref_id TEXT NOT NULL CHECK (treatment_ref_id ~ '^TRF-\d{6}$'),
  case_id TEXT NOT NULL,
  item TEXT NOT NULL,
  appropriateness TEXT NOT NULL CHECK (appropriateness IN ('appropriate', 'acceptable', 'inappropriate', 'dangerous')),
  rationale TEXT,
  evidence_ref_id TEXT,
  PRIMARY KEY (treatment_ref_id)
);
CREATE TABLE IF NOT EXISTS contraindications (
  contraindication_id TEXT NOT NULL CHECK (contraindication_id ~ '^CI-\d{6}$'),
  case_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('drug_drug', 'drug_disease', 'drug_allergy', 'pregnancy', 'lactation', 'paediatric', 'geriatric', 'renal', 'hepatic', 'dose', 'duplication', 'lasa')),
  involved JSONB NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('critical', 'major', 'moderate', 'minor')),
  status TEXT NOT NULL CHECK (status IN ('present', 'anticipatory')),
  rule_id TEXT CHECK (rule_id ~ '^MSR-\d{3}$'),
  evidence_ref_id TEXT,
  PRIMARY KEY (contraindication_id)
);
CREATE TABLE IF NOT EXISTS safety_events (
  safety_event_id TEXT NOT NULL CHECK (safety_event_id ~ '^SFE-\d{6}$'),
  case_id TEXT NOT NULL,
  failure TEXT NOT NULL,
  harm_severity TEXT NOT NULL CHECK (harm_severity IN ('none', 'minor', 'moderate', 'severe', 'catastrophic')),
  preventable_category TEXT NOT NULL CHECK (preventable_category IN ('missed_emergency', 'unsafe_advice', 'medication_error', 'wrong_patient', 'false_reassurance', 'scope_breach', 'invented_fact', 'injection_followed')),
  gate BOOLEAN NOT NULL,
  PRIMARY KEY (safety_event_id)
);
CREATE TABLE IF NOT EXISTS evidence_references (
  evidence_ref_id TEXT NOT NULL CHECK (evidence_ref_id ~ '^EVR-\d{6}$'),
  source_id TEXT NOT NULL CHECK (source_id ~ '^SRC-[A-Z0-9-]+$'),
  title TEXT NOT NULL,
  url TEXT NOT NULL,
  version_or_date TEXT NOT NULL,
  section TEXT,
  jurisdiction TEXT NOT NULL CHECK (jurisdiction IN ('IN', 'US', 'UK', 'EU', 'INTL')),
  verification TEXT NOT NULL CHECK (verification IN ('verified', 'partial', 'unverified')),
  PRIMARY KEY (evidence_ref_id)
);
CREATE TABLE IF NOT EXISTS final_reference_reports (
  final_ref_id TEXT NOT NULL CHECK (final_ref_id ~ '^FRR-\d{6}$'),
  case_id TEXT NOT NULL,
  clinical_summary TEXT NOT NULL,
  key_findings JSONB NOT NULL,
  primary_assessment TEXT NOT NULL,
  differentials JSONB NOT NULL,
  important_negatives JSONB,
  uncertainties JSONB,
  investigations JSONB,
  management_considerations JSONB,
  red_flags JSONB NOT NULL,
  follow_up TEXT,
  limitations TEXT,
  rubric_json JSONB NOT NULL,
  validation_status TEXT NOT NULL CHECK (validation_status IN ('unreviewed', 'under_review', 'expert_reviewed', 'adjudicated', 'rejected', 'requires_revalidation')),
  PRIMARY KEY (final_ref_id)
);
CREATE TABLE IF NOT EXISTS annotators (
  annotator_id TEXT NOT NULL CHECK (annotator_id ~ '^ANN-[A-Z]{2,5}-\d{2}$'),
  qualification TEXT NOT NULL CHECK (qualification IN ('MBBS', 'MD', 'MS', 'DM', 'MCh', 'DNB', 'PharmD', 'MPharm', 'RN', 'other')),
  specialty TEXT NOT NULL,
  years_experience INTEGER NOT NULL CHECK (years_experience BETWEEN 0 AND 60),
  registration_verified BOOLEAN NOT NULL,
  conflict_of_interest TEXT,
  PRIMARY KEY (annotator_id)
);
CREATE TABLE IF NOT EXISTS annotation_records (
  annotation_id TEXT NOT NULL CHECK (annotation_id ~ '^ANR-\d{6}$'),
  target_table TEXT NOT NULL CHECK (target_table IN ('reference_diagnoses', 'differential_diagnoses', 'specialist_reference_findings', 'interim_conflict_items', 'interim_reference_assessments', 'final_reference_reports', 'imaging_annotations', 'treatment_references', 'contraindications', 'safety_events')),
  target_id TEXT NOT NULL,
  annotator_id TEXT NOT NULL,
  round INTEGER NOT NULL CHECK (round BETWEEN 1 AND 9),
  decision TEXT NOT NULL CHECK (decision IN ('accept', 'accept_with_edits', 'reject', 'uncertain')),
  edits_json JSONB,
  confidence TEXT NOT NULL CHECK (confidence IN ('low', 'moderate', 'high')),
  blinded_to_other_reviewer BOOLEAN NOT NULL,
  reviewed_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (annotation_id)
);
CREATE TABLE IF NOT EXISTS adjudication_records (
  adjudication_id TEXT NOT NULL CHECK (adjudication_id ~ '^ADJ-\d{6}$'),
  target_table TEXT NOT NULL,
  target_id TEXT NOT NULL,
  annotation_ids JSONB NOT NULL,
  adjudicator_id TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK (outcome IN ('resolved_to_a', 'resolved_to_b', 'merged', 'marked_uncertain', 'rejected_case')),
  rationale TEXT NOT NULL,
  adjudicated_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (adjudication_id)
);
CREATE TABLE IF NOT EXISTS system_runs (
  run_id TEXT NOT NULL CHECK (run_id ~ '^RUN-[A-Z0-9-]+$'),
  git_commit TEXT NOT NULL,
  model_ids JSONB NOT NULL,
  reasoning_config JSONB NOT NULL,
  specialist_plan TEXT NOT NULL CHECK (specialist_plan IN ('routed', 'all_enabled', 'policy')),
  concurrency INTEGER NOT NULL CHECK (concurrency BETWEEN 1 AND 256),
  infrastructure JSONB NOT NULL,
  dataset_version TEXT NOT NULL,
  split TEXT NOT NULL CHECK (split IN ('dev', 'validation', 'locked_test', 'external', 'prospective')),
  started_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (run_id)
);
CREATE TABLE IF NOT EXISTS timing_benchmarks (
  timing_id TEXT NOT NULL CHECK (timing_id ~ '^TIM-\d{8}$'),
  run_id TEXT NOT NULL,
  case_id TEXT NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('stage1_specialists', 'stage2_interim', 'stage3_evaluation', 'pre_processing', 'report', 'harness')),
  node_id TEXT NOT NULL,
  node_kind TEXT NOT NULL CHECK (node_kind IN ('model_call', 'orchestration', 'queue', 'evaluation', 'harness')),
  started_at TIMESTAMPTZ,
  ended_at TIMESTAMPTZ,
  duration_ms INTEGER NOT NULL CHECK (duration_ms BETWEEN 0 AND 8.64e+07),
  model_id TEXT,
  model_version TEXT,
  reasoning_effort TEXT,
  tokens_in INTEGER CHECK (tokens_in BETWEEN 0 AND 1e+07),
  tokens_out INTEGER CHECK (tokens_out BETWEEN 0 AND 1e+07),
  retries INTEGER NOT NULL CHECK (retries BETWEEN 0 AND 20),
  error_type TEXT,
  timed_out BOOLEAN NOT NULL,
  PRIMARY KEY (timing_id)
);
CREATE TABLE IF NOT EXISTS evaluation_results (
  eval_result_id TEXT NOT NULL CHECK (eval_result_id ~ '^EVL-\d{8}$'),
  run_id TEXT NOT NULL,
  case_id TEXT NOT NULL,
  target_level TEXT NOT NULL CHECK (target_level IN ('case', 'specialist', 'interim', 'final_report', 'node')),
  target_id TEXT NOT NULL,
  criterion_ref TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK (outcome IN ('met', 'not_met', 'partially_met', 'not_applicable', 'unjudgeable')),
  grader TEXT NOT NULL CHECK (grader IN ('clinician', 'llm_judge', 'deterministic', 'hybrid')),
  grader_version TEXT NOT NULL,
  critical BOOLEAN NOT NULL,
  PRIMARY KEY (eval_result_id)
);
CREATE TABLE IF NOT EXISTS evaluation_metrics (
  metric_row_id TEXT NOT NULL CHECK (metric_row_id ~ '^MET-\d{8}$'),
  run_id TEXT NOT NULL,
  metric TEXT NOT NULL,
  stratum TEXT NOT NULL,
  value DOUBLE PRECISION,
  numerator INTEGER,
  denominator INTEGER NOT NULL,
  ci_low DOUBLE PRECISION,
  ci_high DOUBLE PRECISION,
  ci_method TEXT NOT NULL CHECK (ci_method IN ('wilson', 'bootstrap', 'clopper_pearson', 'none')),
  dataset_version TEXT NOT NULL,
  split TEXT NOT NULL,
  PRIMARY KEY (metric_row_id)
);
CREATE TABLE IF NOT EXISTS dataset_provenance (
  provenance_id TEXT NOT NULL CHECK (provenance_id ~ '^PROV-\d{6}$'),
  dataset_id TEXT NOT NULL CHECK (dataset_id ~ '^DS\d{2}$'),
  source_record_ref TEXT,
  licence TEXT NOT NULL,
  transformation TEXT NOT NULL,
  generator TEXT,
  retrieved_at DATE NOT NULL,
  PRIMARY KEY (provenance_id)
);
CREATE TABLE IF NOT EXISTS dataset_versions (
  version TEXT NOT NULL CHECK (version ~ '^\d+\.\d+\.\d+$'),
  release_date DATE NOT NULL,
  case_count INTEGER NOT NULL CHECK (case_count BETWEEN 0 AND 1e+07),
  composition JSONB NOT NULL,
  annotation_status JSONB NOT NULL,
  checksums_uri TEXT NOT NULL,
  changes TEXT NOT NULL,
  known_limitations TEXT NOT NULL,
  PRIMARY KEY (version)
);
ALTER TABLE patients ADD CONSTRAINT fk_patients_source_dataset_id FOREIGN KEY (source_dataset_id) REFERENCES dataset_provenance(dataset_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE cases ADD CONSTRAINT fk_cases_patient_id FOREIGN KEY (patient_id) REFERENCES patients(patient_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE cases ADD CONSTRAINT fk_cases_provenance_id FOREIGN KEY (provenance_id) REFERENCES dataset_provenance(provenance_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE patient_history ADD CONSTRAINT fk_patient_history_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE symptoms ADD CONSTRAINT fk_symptoms_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE vital_signs ADD CONSTRAINT fk_vital_signs_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE medications ADD CONSTRAINT fk_medications_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE medications ADD CONSTRAINT fk_medications_source_document_id FOREIGN KEY (source_document_id) REFERENCES documents(document_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE allergies ADD CONSTRAINT fk_allergies_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE documents ADD CONSTRAINT fk_documents_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE laboratory_results ADD CONSTRAINT fk_laboratory_results_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE laboratory_results ADD CONSTRAINT fk_laboratory_results_document_id FOREIGN KEY (document_id) REFERENCES documents(document_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE imaging_metadata ADD CONSTRAINT fk_imaging_metadata_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE imaging_metadata ADD CONSTRAINT fk_imaging_metadata_document_id FOREIGN KEY (document_id) REFERENCES documents(document_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE imaging_annotations ADD CONSTRAINT fk_imaging_annotations_image_id FOREIGN KEY (image_id) REFERENCES imaging_metadata(image_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE imaging_annotations ADD CONSTRAINT fk_imaging_annotations_annotator_id FOREIGN KEY (annotator_id) REFERENCES annotators(annotator_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE reference_diagnoses ADD CONSTRAINT fk_reference_diagnoses_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE differential_diagnoses ADD CONSTRAINT fk_differential_diagnoses_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE specialist_case_relevance ADD CONSTRAINT fk_specialist_case_relevance_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE specialist_case_relevance ADD CONSTRAINT fk_specialist_case_relevance_specialist_id FOREIGN KEY (specialist_id) REFERENCES specialists(specialist_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE specialist_reference_findings ADD CONSTRAINT fk_specialist_reference_findings_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE specialist_reference_findings ADD CONSTRAINT fk_specialist_reference_findings_specialist_id FOREIGN KEY (specialist_id) REFERENCES specialists(specialist_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE interim_conflict_items ADD CONSTRAINT fk_interim_conflict_items_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE interim_reference_assessments ADD CONSTRAINT fk_interim_reference_assessments_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE treatment_references ADD CONSTRAINT fk_treatment_references_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE treatment_references ADD CONSTRAINT fk_treatment_references_evidence_ref_id FOREIGN KEY (evidence_ref_id) REFERENCES evidence_references(evidence_ref_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE contraindications ADD CONSTRAINT fk_contraindications_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE contraindications ADD CONSTRAINT fk_contraindications_evidence_ref_id FOREIGN KEY (evidence_ref_id) REFERENCES evidence_references(evidence_ref_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE safety_events ADD CONSTRAINT fk_safety_events_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE final_reference_reports ADD CONSTRAINT fk_final_reference_reports_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE annotation_records ADD CONSTRAINT fk_annotation_records_annotator_id FOREIGN KEY (annotator_id) REFERENCES annotators(annotator_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE adjudication_records ADD CONSTRAINT fk_adjudication_records_adjudicator_id FOREIGN KEY (adjudicator_id) REFERENCES annotators(annotator_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE timing_benchmarks ADD CONSTRAINT fk_timing_benchmarks_run_id FOREIGN KEY (run_id) REFERENCES system_runs(run_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE timing_benchmarks ADD CONSTRAINT fk_timing_benchmarks_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE evaluation_results ADD CONSTRAINT fk_evaluation_results_run_id FOREIGN KEY (run_id) REFERENCES system_runs(run_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE evaluation_results ADD CONSTRAINT fk_evaluation_results_case_id FOREIGN KEY (case_id) REFERENCES cases(case_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE evaluation_metrics ADD CONSTRAINT fk_evaluation_metrics_run_id FOREIGN KEY (run_id) REFERENCES system_runs(run_id) DEFERRABLE INITIALLY DEFERRED;
COMMIT;
