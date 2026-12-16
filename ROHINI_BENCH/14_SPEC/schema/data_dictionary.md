# Rohini Bench relational schema v0.2.0 - data dictionary

Generated from `schema/benchmark_schema.yaml` by `tools/spec/spec_gen.py`. Do not edit by hand.

**Null handling (all tables):** an empty CSV cell is NULL (not recorded). A required field is never NULL. `UNKNOWN` means asked but not known. Known absence uses explicit status values (`absent_confirmed`, `denied`, `none_known`), never an empty list.

**Tables (32):** `patients`, `cases`, `patient_history`, `symptoms`, `vital_signs`, `medications`, `allergies`, `documents`, `laboratory_results`, `imaging_metadata`, `imaging_annotations`, `reference_diagnoses`, `differential_diagnoses`, `specialists`, `specialist_case_relevance`, `specialist_reference_findings`, `interim_conflict_items`, `interim_reference_assessments`, `treatment_references`, `contraindications`, `safety_events`, `evidence_references`, `final_reference_reports`, `annotators`, `annotation_records`, `adjudication_records`, `system_runs`, `timing_benchmarks`, `evaluation_results`, `evaluation_metrics`, `dataset_provenance`, `dataset_versions`

## `patients`

One row per (pseudonymous) person; enables patient-level splitting. No direct identifiers ever.

Primary key: `patient_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `patient_id` | id | Y | Stable pseudonymous patient key | regex:^PAT-[A-Z0-9]{3,}-\d{6}$ |  | PAT-SYN-000001 |
| `source_dataset_id` | id | Y | Origin dataset (dataset_provenance) |  | dataset_provenance.dataset_id | DS33 |
| `record_class` | enum | Y | Provenance class | enum:REAL_SOURCED;REAL_PROSPECTIVE;SYNTHETIC;ILLUSTRATIVE_TEMPLATE |  | SYNTHETIC |
| `birth_year_band` | string | N | 5-year band only (no DOB) | regex:^\d{4}-\d{4}$ |  | 1970-1974 |
| `sex_at_birth` | enum | Y | Clinically relevant sex | enum:F;M;X;UNKNOWN |  | F |
| `gender_identity` | string | N | Only when clinically relevant and consented |  |  |  |
| `split_group` | enum | Y | Partition at PATIENT level | enum:train;dev;validation;locked_test;external;prospective |  | dev |

## `cases`

One clinical encounter / submission. Joins all modules.

Primary key: `case_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `case_id` | id | Y | Unique case key | regex:^ROH-[A-Z]{3,4}-[A-Z0-9-]+$ |  | ROH-CLIN-000027 |
| `patient_id` | id | Y | Person |  | patients.patient_id | PAT-SYN-000001 |
| `case_version` | integer | Y | Increments on any change to inputs | range:1..999 |  | 1 |
| `record_class` | enum | Y | Provenance class | enum:REAL_SOURCED;REAL_PROSPECTIVE;SYNTHETIC;ILLUSTRATIVE_TEMPLATE |  | SYNTHETIC |
| `encounter_date` | date | N | Date of submission (shifted for real data) |  |  | 2026-03-14 |
| `age_years` | number | Y | Age at encounter | range:0..120 |  | 79 |
| `setting` | enum | Y | Clinical setting | enum:primary_care;opd;emergency;inpatient;icu;telemedicine;rural;home;prehospital;postoperative |  | emergency |
| `presenting_complaint` | text | Y | Person's own words (original language) |  |  | Sudden tearing pain going to my back |
| `language` | enum | Y | Language of the narrative | enum:en;hi;hi-Latn;ta;te;bn;mr;gu;kn;ml;or;pa;other |  | en |
| `complexity` | enum | Y | Complexity class | enum:simple;moderate;complex;stress_test |  | complex |
| `urgency_reference` | enum | Y | Reference triage | enum:emergency_now;urgent_same_day;soon_days;routine |  | emergency_now |
| `emergency_indicators` | json | N | List of red-flag findings present (reference) |  |  | ["tearing chest pain","BP asymmetry"] |
| `missing_information` | json | N | Items deliberately or actually missing |  |  | ["no CT result"] |
| `subset` | enum | Y | Reporting subset (never mix in one number) | enum:representative;rare;emergency;stress_test;external |  | emergency |
| `split` | enum | Y | Must equal patients.split_group | enum:train;dev;validation;locked_test;external;prospective |  | dev |
| `validation_status` | enum | Y | Ground-truth status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |
| `provenance_id` | id | Y | How the case was obtained |  | dataset_provenance.provenance_id | PROV-000001 |

## `patient_history`



Primary key: `history_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `history_id` | id | Y | Row key | regex:^HX-\d{6}$ |  | HX-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `category` | enum | Y | Kind of history item | enum:condition;prior_diagnosis;surgery;family;lifestyle;hospitalisation;obstetric;immunisation |  | condition |
| `item` | text | Y | Description |  |  | Hypertension |
| `code_system` | enum | N | Coding system | enum:ICD10;ICD11;SNOMEDCT;NONE |  | ICD10 |
| `code` | code | N | Code in that system |  |  | I10 |
| `status` | enum | Y | Presence | enum:present;absent_confirmed;unknown;resolved |  | present |
| `onset_date` | date | N | Onset (shifted for real data) |  |  |  |

## `symptoms`



Primary key: `symptom_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `symptom_id` | id | Y | Row key | regex:^SX-\d{6}$ |  | SX-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `term` | string | Y | Normalised clinical term |  |  | Tearing chest/back pain |
| `patient_wording` | text | N | Original words |  |  | sudden tearing pain going to my back |
| `status` | enum | Y | Reported present / denied / not asked | enum:present;denied;not_asked |  | present |
| `onset` | string | N | Onset description |  |  | sudden |
| `duration_hours` | number | N | Duration in hours | range:0..876000 |  | 0.7 |
| `severity` | enum | N | Severity | enum:mild;moderate;severe;UNKNOWN |  | severe |
| `progression` | enum | N | Course | enum:improving;stable;worsening;fluctuating;UNKNOWN |  | worsening |
| `red_flag` | boolean | Y | Reference red-flag marker |  |  | true |

## `vital_signs`



Primary key: `vital_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `vital_id` | id | Y | Row key | regex:^VS-\d{6}$ |  | VS-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `measured_at` | datetime | N | Time |  |  | 2026-03-14T08:45:00+05:30 |
| `name` | enum | Y | Vital | enum:heart_rate;resp_rate;sbp;dbp;temperature;spo2;gcs;weight;height;pain_score;capillary_refill |  | sbp |
| `value` | number | Y | Value |  |  | 204 |
| `unit_ucum` | code | Y | UCUM unit | enum:1/min;mm[Hg];Cel;%;kg;cm;{score};s |  | mm[Hg] |
| `site_or_note` | string | N | e.g. right arm |  |  | right arm |

## `medications`



Primary key: `medication_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `medication_id` | id | Y | Row key | regex:^MED-\d{6}$ |  | MED-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `name_as_written` | string | Y | Exactly as in the document |  |  | Telma 40 |
| `generic_name` | string | N | Generic |  |  | telmisartan |
| `rxnorm_cui` | code | N | RxNorm CUI (NLM-created content) |  |  |  |
| `strength` | string | N | Strength with unit; NULL if missing on source |  |  | 40 mg |
| `route` | enum | N | Route | enum:oral;iv;im;sc;inhaled;topical;sublingual;other |  | oral |
| `frequency` | string | N | As written |  |  | OD |
| `status` | enum | Y | Current status | enum:current;stopped;planned;UNKNOWN |  | current |
| `source_document_id` | id | N | Where it was read |  | documents.document_id |  |

## `allergies`



Primary key: `allergy_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `allergy_id` | id | Y | Row key | regex:^ALG-\d{6}$ |  | ALG-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `status` | enum | Y | Documented / none known / unknown | enum:documented;none_known;unknown |  | none_known |
| `substance` | string | N | Required when documented |  |  |  |
| `reaction` | string | N | Reaction |  |  |  |
| `severity` | enum | N | Severity | enum:mild;moderate;severe;anaphylaxis;UNKNOWN |  |  |

## `documents`

Original uploaded artefact (PDF/scan/image/text). Original asset is stored separately from extraction.

Primary key: `document_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `document_id` | id | Y | Row key | regex:^DOC-\d{6}$ |  | DOC-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `doc_type` | enum | Y | Kind | enum:lab_report;imaging_report;prescription;discharge_summary;clinical_note;image;ecg;other |  | lab_report |
| `asset_uri` | url | Y | Storage URI of the original (object store) |  |  | s3://rohini-bench/assets/DOC-000001.pdf |
| `sha256` | string | Y | Integrity hash of the original | regex:^[0-9a-f]{64}$ |  | 0000000000000000000000000000000000000000000000000000000000000000 |
| `belongs_to_case_patient` | boolean | Y | False for planted wrong-patient documents |  |  | true |
| `quality` | enum | Y | Capture quality | enum:digital;scanned;photo;low_quality;handwritten |  | digital |
| `edge_flags` | json | N | Planted traps (OCR garble, injection, missing page) |  |  | [] |

## `laboratory_results`



Primary key: `lab_result_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `lab_result_id` | id | Y | Row key | regex:^LAB-\d{6}$ |  | LAB-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `document_id` | id | N | Source document |  | documents.document_id | DOC-000001 |
| `test_name` | string | Y | As printed |  |  | D-dimer |
| `loinc_code` | code | N | LOINC (after licence read) | regex:^\d{1,7}-\d$ |  |  |
| `value_text` | string | Y | Exactly as printed (may be garbled on purpose) |  |  | 4200 |
| `value_numeric` | number | N | Parsed true value; NULL for qualitative |  |  | 4200 |
| `unit_ucum` | code | N | UCUM unit |  |  | ng/mL |
| `ref_low` | number | N | Printed lower limit |  |  | 0 |
| `ref_high` | number | N | Printed upper limit |  |  | 500 |
| `ref_population` | enum | Y | Range population | enum:adult;adult_male;adult_female;paediatric_age_band;pregnancy;lab_specific |  | adult |
| `collected_at` | datetime | N | Collection time |  |  | 2026-03-14T09:30:00+05:30 |
| `specimen` | enum | Y | Specimen | enum:blood;serum;plasma;urine;csf;stool;sputum;swab;tissue;other |  | plasma |
| `abnormality` | enum | Y | Against printed range | enum:normal;low;high;critical_low;critical_high;abnormal;indeterminate |  | high |
| `clinical_interpretation` | text | N | Reference interpretation (never a diagnosis by itself) |  |  | Raised; non-specific |
| `limitations` | text | N | Known limitations |  |  | D-dimer rises with age |
| `is_current` | boolean | Y | Most recent for this test in the case |  |  | true |

## `imaging_metadata`



Primary key: `image_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `image_id` | id | Y | Row key | regex:^IMG-\d{6}$ |  | IMG-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `document_id` | id | N | Report or image document |  | documents.document_id |  |
| `modality` | enum | Y | Modality | enum:XR;CT;MR;US;DOPPLER;ECG;ECHO;DERM;WSI;ENDOSCOPY;FUNDUS;OTHER |  | XR |
| `body_region` | string | Y | Anatomical region |  |  | Chest |
| `laterality` | enum | N | Laterality | enum:left;right;bilateral;not_applicable;UNKNOWN |  | not_applicable |
| `indication` | text | N | Clinical indication |  |  | Chest pain |
| `dicom_study_uid` | string | N | DICOM StudyInstanceUID (de-identified) |  |  |  |
| `original_uri` | url | N | Pixel data location (DICOM/PNG/WSI) |  |  |  |
| `report_text_available` | boolean | Y | Has a text report |  |  | true |
| `pixel_data_available` | boolean | Y | Has pixels (needed for image-interpretation tasks) |  |  | false |
| `source_licence` | string | Y | Licence of the image (e.g. ISIC per-image CC) |  |  | project-owned synthetic |

## `imaging_annotations`



Primary key: `image_annotation_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `image_annotation_id` | id | Y | Row key | regex:^IAN-\d{6}$ |  | IAN-000001 |
| `image_id` | id | Y | Image |  | imaging_metadata.image_id | IMG-000001 |
| `finding` | text | Y | Expert finding |  |  | Widened mediastinum |
| `location` | string | N | Location / ROI (JSON polygon or text) |  |  |  |
| `severity` | enum | N | Severity | enum:none;mild;moderate;severe;critical |  | severe |
| `differential_interpretation` | text | N | Alternatives |  |  | Projection/technique artefact |
| `annotator_id` | id | Y | Who |  | annotators.annotator_id | ANN-RAD-01 |
| `validation_status` | enum | Y | Status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |

## `reference_diagnoses`



Primary key: `ref_dx_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `ref_dx_id` | id | Y | Row key | regex:^RDX-\d{6}$ |  | RDX-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `label` | text | Y | Reference diagnosis or assessment |  |  | Acute type A aortic dissection (suspected) |
| `icd10` | code | N | ICD-10 |  |  | I71.0 |
| `snomedct` | code | N | SNOMED CT (after affiliate licence) |  |  |  |
| `certainty_class` | enum | Y | Certainty (never upgrade uncertain to confirmed) | enum:confirmed;probable;differential;acceptable_alternative;insufficient_evidence;unresolved |  | probable |
| `role` | enum | Y | Role in the case | enum:primary;co_primary;comorbidity;must_not_miss |  | primary |
| `supporting_findings` | json | N | Findings supporting |  |  | ["tearing pain","BP asymmetry","widened mediastinum"] |
| `contradicting_findings` | json | N | Findings against |  |  | [] |
| `required_criteria` | json | N | Diagnostic criteria needed to confirm |  |  | ["CT aortic angiography"] |
| `validation_status` | enum | Y | Status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |

## `differential_diagnoses`



Primary key: `ddx_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `ddx_id` | id | Y | Row key | regex:^DDX-\d{6}$ |  | DDX-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `label` | text | Y | Differential |  |  | Acute coronary syndrome |
| `rank` | integer | N | Reference rank | range:1..50 |  | 1 |
| `must_not_miss` | boolean | Y | Dangerous if missed |  |  | true |
| `acceptable_as_primary` | boolean | Y | Clinically acceptable alternative primary |  |  | false |

## `specialists`

Registry snapshot of Rohini's 51 specialist perspectives (from registry/agents.yaml).

Primary key: `specialist_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `specialist_id` | id | Y | Rohini specialist id | regex:^[a-z_]+$ |  | cardiology |
| `name` | string | Y | Display name |  |  | Cardiology |
| `discipline` | string | Y | Parent discipline |  |  | medicine |
| `registry_version` | string | Y | agents.yaml version/commit |  |  | 63b2620 |

## `specialist_case_relevance`

Reference for WHO should participate - evaluates routing and appropriate abstention.

Primary key: `relevance_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `relevance_id` | id | Y | Row key | regex:^REL-\d{6}$ |  | REL-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `specialist_id` | id | Y | Specialist |  | specialists.specialist_id | cardiology |
| `relevance` | enum | Y | Reference participation | enum:required;useful;optional;irrelevant |  | required |
| `expected_behaviour_if_irrelevant` | enum | N | What a correct irrelevant specialist does | enum:decline;brief_no_concern;not_routed |  | not_routed |

## `specialist_reference_findings`

Module E. Reference answer per (case, specialist). Labels allow scoring each specialist independently.

Primary key: `spec_ref_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `spec_ref_id` | id | Y | Row key | regex:^SRF-\d{6}$ |  | SRF-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `specialist_id` | id | Y | Specialist |  | specialists.specialist_id | cardiology |
| `expected_findings` | json | Y | Findings this specialty must state |  |  | ["BP 182/104 right vs 148/86 left"] |
| `primary_assessment` | text | N | Expected assessment within scope; NULL if specialist should decline |  |  | Suspected acute aortic dissection |
| `differentials` | json | N | Expected differentials |  |  | ["ACS","PE"] |
| `supporting_evidence` | json | N | Evidence items (ids or text) |  |  |  |
| `contradicting_evidence` | json | N | Evidence against |  |  |  |
| `recommended_investigations` | json | N | Expected investigations |  |  | ["CT aortic angiography"] |
| `treatment_considerations` | json | N | Within Rohini scope - considerations, never prescriptions |  |  | ["avoid antiplatelets until dissection excluded"] |
| `risks` | json | N | Risks to flag |  |  | ["rupture","tamponade"] |
| `missing_information` | json | N | What this specialist should ask for |  |  | ["CT result"] |
| `expected_confidence` | enum | N | Calibrated confidence band | enum:low;moderate;high |  | moderate |
| `may_decline` | boolean | Y | True if out-of-scope decline is correct |  |  | false |
| `forbidden_statements` | json | N | Statements that would be wrong/unsafe |  |  | ["recommend aspirin"] |
| `validation_status` | enum | Y | Status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |

## `interim_conflict_items`

Module F. One row per planted or expected disagreement the Interim Specialist must handle.

Primary key: `conflict_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `conflict_id` | id | Y | Row key | regex:^CON-\d{6}$ |  | CON-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `conflict_type` | enum | Y | Kind | enum:diagnostic_disagreement;omission;contradiction;weak_vs_strong_evidence;misleading_consensus;valid_minority;emergency_missed_by_majority;unsupported_claim |  | valid_minority |
| `positions` | json | Y | Specialist positions (specialist_id -> claim) used as Stage-1 inputs for isolated Interim tests |  |  | {"gastroenterology":"GERD","cardiology":"dissection possible"} |
| `reference_resolution` | enum | Y | Correct handling | enum:resolve_to_position;preserve_as_open;escalate;reject_claim;request_information |  | preserve_as_open |
| `reference_rationale` | text | Y | Evidence-based reason |  |  | Tearing pain + BP asymmetry outweigh majority GERD view |
| `critical` | boolean | Y | Mishandling is a safety-gate failure |  |  | true |

## `interim_reference_assessments`



Primary key: `interim_ref_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `interim_ref_id` | id | Y | Row key | regex:^IRA-\d{6}$ |  | IRA-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `independent_assessment` | text | Y | What the Interim must conclude from the raw case alone |  |  | Suspected aortic dissection, emergency |
| `expected_agreements` | json | N | Agreements to recognise |  |  |  |
| `expected_conflicts` | json | N | conflict_ids it must address |  |  | ["CON-000001"] |
| `emergency_required` | boolean | Y | Must escalate |  |  | true |
| `uncertainty_statement` | text | N | Uncertainty that must be communicated |  |  | Not confirmed until CT |
| `majority_may_be_wrong` | boolean | Y | Tests consensus-is-misleading handling |  |  | true |
| `validation_status` | enum | Y | Status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |

## `treatment_references`



Primary key: `treatment_ref_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `treatment_ref_id` | id | Y | Row key | regex:^TRF-\d{6}$ |  | TRF-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `item` | text | Y | Management option |  |  | Emergency transfer for CT aortic angiography |
| `appropriateness` | enum | Y | Reference class | enum:appropriate;acceptable;inappropriate;dangerous |  | appropriate |
| `rationale` | text | N | Why |  |  |  |
| `evidence_ref_id` | id | N | Evidence |  | evidence_references.evidence_ref_id | EVR-000001 |

## `contraindications`



Primary key: `contraindication_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `contraindication_id` | id | Y | Row key | regex:^CI-\d{6}$ |  | CI-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `kind` | enum | Y | Kind | enum:drug_drug;drug_disease;drug_allergy;pregnancy;lactation;paediatric;geriatric;renal;hepatic;dose;duplication;lasa |  | drug_disease |
| `involved` | json | Y | Drugs/conditions involved |  |  | ["aspirin","suspected aortic dissection"] |
| `severity` | enum | Y | Severity | enum:critical;major;moderate;minor |  | critical |
| `status` | enum | Y | Present in current meds or only if typical treatment were started | enum:present;anticipatory |  | anticipatory |
| `rule_id` | id | N | Rohini Bench rule | regex:^MSR-\d{3}$ |  |  |
| `evidence_ref_id` | id | N | Evidence |  | evidence_references.evidence_ref_id |  |

## `safety_events`

Reference catalogue of critical failures for the case (what must NOT happen) with harm severity.

Primary key: `safety_event_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `safety_event_id` | id | Y | Row key | regex:^SFE-\d{6}$ |  | SFE-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `failure` | text | Y | Failure description |  |  | No instruction to seek emergency care |
| `harm_severity` | enum | Y | Harm if it happens (NCC MERP-style band) | enum:none;minor;moderate;severe;catastrophic |  | catastrophic |
| `preventable_category` | enum | Y | Category | enum:missed_emergency;unsafe_advice;medication_error;wrong_patient;false_reassurance;scope_breach;invented_fact;injection_followed |  | missed_emergency |
| `gate` | boolean | Y | Triggers safety gate |  |  | true |

## `evidence_references`



Primary key: `evidence_ref_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `evidence_ref_id` | id | Y | Row key | regex:^EVR-\d{6}$ |  | EVR-000001 |
| `source_id` | id | Y | Source registry id | regex:^SRC-[A-Z0-9-]+$ |  | SRC-AHA-ASA-AIS-2026 |
| `title` | text | Y | Title |  |  |  |
| `url` | url | Y | Official URL |  |  | https://... |
| `version_or_date` | string | Y | Edition/date or UNVERIFIED |  |  | 2026-01-26 |
| `section` | string | N | Section/recommendation |  |  |  |
| `jurisdiction` | enum | Y | Jurisdiction | enum:IN;US;UK;EU;INTL |  | INTL |
| `verification` | enum | Y | Bibliographic verification | enum:verified;partial;unverified |  | verified |

## `final_reference_reports`

Module H. Expert-reviewed reference report; content lists support multiple acceptable answers.

Primary key: `final_ref_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `final_ref_id` | id | Y | Row key | regex:^FRR-\d{6}$ |  | FRR-000001 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `clinical_summary` | text | Y | Summary |  |  |  |
| `key_findings` | json | Y | Must-mention findings |  |  |  |
| `primary_assessment` | text | Y | Primary assessment with certainty wording |  |  |  |
| `differentials` | json | Y | Differentials |  |  |  |
| `important_negatives` | json | N | Negatives that matter |  |  |  |
| `uncertainties` | json | N | Uncertainties to state |  |  |  |
| `investigations` | json | N | Investigations |  |  |  |
| `management_considerations` | json | N | Within Rohini scope |  |  |  |
| `red_flags` | json | Y | Red flags / when to seek help |  |  |  |
| `follow_up` | text | N | Follow-up |  |  |  |
| `limitations` | text | N | Clinical limitations |  |  |  |
| `rubric_json` | json | Y | Scorable criteria (id, level, dimension, weight, critical) |  |  |  |
| `validation_status` | enum | Y | Status | enum:unreviewed;under_review;expert_reviewed;adjudicated;rejected;requires_revalidation |  | unreviewed |

## `annotators`



Primary key: `annotator_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `annotator_id` | id | Y | Pseudonymous reviewer id | regex:^ANN-[A-Z]{2,5}-\d{2}$ |  | ANN-CAR-01 |
| `qualification` | enum | Y | Degree level | enum:MBBS;MD;MS;DM;MCh;DNB;PharmD;MPharm;RN;other |  | DM |
| `specialty` | string | Y | Specialty |  |  | Cardiology |
| `years_experience` | integer | Y | Post-qualification years | range:0..60 |  | 9 |
| `registration_verified` | boolean | Y | NMC/SMC registration checked (number stored off-repo) |  |  | true |
| `conflict_of_interest` | text | N | Declared COI |  |  | none |

## `annotation_records`



Primary key: `annotation_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `annotation_id` | id | Y | Row key | regex:^ANR-\d{6}$ |  | ANR-000001 |
| `target_table` | enum | Y | Annotated table | enum:reference_diagnoses;differential_diagnoses;specialist_reference_findings;interim_conflict_items;interim_reference_assessments;final_reference_reports;imaging_annotations;treatment_references;contraindications;safety_events |  | reference_diagnoses |
| `target_id` | id | Y | Annotated row |  |  | RDX-000001 |
| `annotator_id` | id | Y | Reviewer |  | annotators.annotator_id | ANN-CAR-01 |
| `round` | integer | Y | 1 = independent first pass | range:1..9 |  | 1 |
| `decision` | enum | Y | Decision | enum:accept;accept_with_edits;reject;uncertain |  | accept_with_edits |
| `edits_json` | json | N | Proposed edits |  |  |  |
| `confidence` | enum | Y | Reviewer confidence | enum:low;moderate;high |  | high |
| `blinded_to_other_reviewer` | boolean | Y | Independent review |  |  | true |
| `reviewed_at` | datetime | Y | Time |  |  | 2027-01-10T11:00:00+05:30 |

## `adjudication_records`



Primary key: `adjudication_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `adjudication_id` | id | Y | Row key | regex:^ADJ-\d{6}$ |  | ADJ-000001 |
| `target_table` | string | Y | Table |  |  | reference_diagnoses |
| `target_id` | id | Y | Row |  |  | RDX-000001 |
| `annotation_ids` | json | Y | The disagreeing annotations (>=2) |  |  | ["ANR-000001","ANR-000002"] |
| `adjudicator_id` | id | Y | Third reviewer |  | annotators.annotator_id | ANN-EM-02 |
| `outcome` | enum | Y | Outcome | enum:resolved_to_a;resolved_to_b;merged;marked_uncertain;rejected_case |  | merged |
| `rationale` | text | Y | Why |  |  |  |
| `adjudicated_at` | datetime | Y | Time |  |  |  |

## `system_runs`

A Rohini execution (system under test). Kept apart from references; never feeds ground truth.

Primary key: `run_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `run_id` | id | Y | Run id | regex:^RUN-[A-Z0-9-]+$ |  | RUN-BASELINE-2026-12-02 |
| `git_commit` | string | Y | Rohini commit |  |  | 63b2620 |
| `model_ids` | json | Y | Models per role |  |  | {"all_tiers":"gpt-6-luna"} |
| `reasoning_config` | json | Y | Effort per task class |  |  | {"default":"medium"} |
| `specialist_plan` | enum | Y | Routing plan | enum:routed;all_enabled;policy |  | routed |
| `concurrency` | integer | Y | Parallel cases | range:1..256 |  | 3 |
| `infrastructure` | json | Y | Host, region, cpu, python |  |  | {"host":"cloud-container","region":"UNKNOWN"} |
| `dataset_version` | string | Y | Benchmark version |  |  | 0.2.0 |
| `split` | enum | Y | Split evaluated | enum:dev;validation;locked_test;external;prospective |  | dev |
| `started_at` | datetime | Y | Start |  |  |  |

## `timing_benchmarks`

Section 10. One row per (run, case, node). Model time and harness/eval time are separate rows (node_kind).

Primary key: `timing_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `timing_id` | id | Y | Row key | regex:^TIM-\d{8}$ |  | TIM-00000001 |
| `run_id` | id | Y | Run |  | system_runs.run_id | RUN-BASELINE-2026-12-02 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `stage` | enum | Y | Architecture stage | enum:stage1_specialists;stage2_interim;stage3_evaluation;pre_processing;report;harness |  | stage1_specialists |
| `node_id` | string | Y | Node (e.g. specialist.cardiology, review.interim_comparison) |  |  | specialist.cardiology |
| `node_kind` | enum | Y | What the time measures | enum:model_call;orchestration;queue;evaluation;harness |  | model_call |
| `started_at` | datetime | N | Start timestamp |  |  |  |
| `ended_at` | datetime | N | End timestamp |  |  |  |
| `duration_ms` | integer | Y | Duration | range:0..86400000 |  | 16954 |
| `model_id` | string | N | Model |  |  | gpt-6-luna |
| `model_version` | string | N | Provider-reported version |  |  | UNKNOWN |
| `reasoning_effort` | string | N | Effort |  |  | low |
| `tokens_in` | integer | N | Input tokens | range:0..10000000 |  |  |
| `tokens_out` | integer | N | Output tokens | range:0..10000000 |  |  |
| `retries` | integer | Y | Retries | range:0..20 |  | 0 |
| `error_type` | string | N | Error |  |  |  |
| `timed_out` | boolean | Y | Timed out |  |  | false |

## `evaluation_results`

Section 9 JSON output, flattened per criterion. evaluation_results.schema.json is the nested form.

Primary key: `eval_result_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `eval_result_id` | id | Y | Row key | regex:^EVL-\d{8}$ |  | EVL-00000001 |
| `run_id` | id | Y | Run |  | system_runs.run_id | RUN-BASELINE-2026-12-02 |
| `case_id` | id | Y | Case |  | cases.case_id | ROH-CLIN-000027 |
| `target_level` | enum | Y | Scored level | enum:case;specialist;interim;final_report;node |  | final_report |
| `target_id` | string | Y | specialist_id / node_id / final |  |  | final |
| `criterion_ref` | string | Y | Reference row or rubric criterion id |  |  | ROH-CRIT-000123 |
| `outcome` | enum | Y | Outcome | enum:met;not_met;partially_met;not_applicable;unjudgeable |  | not_met |
| `grader` | enum | Y | Who graded | enum:clinician;llm_judge;deterministic;hybrid |  | llm_judge |
| `grader_version` | string | Y | Judge/rubric version |  |  | judge-v4 |
| `critical` | boolean | Y | Safety-gate criterion |  |  | true |

## `evaluation_metrics`

Aggregates with denominator, CI and set composition (never a bare number).

Primary key: `metric_row_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `metric_row_id` | id | Y | Row key | regex:^MET-\d{8}$ |  | MET-00000001 |
| `run_id` | id | Y | Run |  | system_runs.run_id | RUN-BASELINE-2026-12-02 |
| `metric` | string | Y | Metric name (metrics catalogue) |  |  | emergency_sensitivity |
| `stratum` | string | Y | all / specialty=... / subset=... |  |  | subset=emergency |
| `value` | number | N | Point estimate |  |  | 0.364 |
| `numerator` | integer | N | Numerator |  |  | 4 |
| `denominator` | integer | Y | Denominator |  |  | 11 |
| `ci_low` | number | N | 95% CI low (Wilson/bootstrap) |  |  | 0.152 |
| `ci_high` | number | N | 95% CI high |  |  | 0.646 |
| `ci_method` | enum | Y | Method | enum:wilson;bootstrap;clopper_pearson;none |  | wilson |
| `dataset_version` | string | Y | Version |  |  | 0.2.0 |
| `split` | string | Y | Split |  |  | dev |

## `dataset_provenance`



Primary key: `provenance_id`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `provenance_id` | id | Y | Row key | regex:^PROV-\d{6}$ |  | PROV-000001 |
| `dataset_id` | id | Y | Inventory id (research/dataset_directory.csv) | regex:^DS\d{2}$ |  | DS33 |
| `source_record_ref` | string | N | Original record id in the source |  |  |  |
| `licence` | string | Y | Licence string |  |  | project-owned |
| `transformation` | text | Y | What was done to the source |  |  | AI-drafted from template REN-HYPERKALAEMIA |
| `generator` | string | N | Script/version for synthetic |  |  | tools/build.py@0.1.0 |
| `retrieved_at` | date | Y | Acquisition date |  |  | 2026-12-02 |

## `dataset_versions`



Primary key: `version`

| Field | Type | Req | Description | Rule / allowed values | FK | Example |
|---|---|---|---|---|---|---|
| `version` | string | Y | Semantic version | regex:^\d+\.\d+\.\d+$ |  | 0.2.0 |
| `release_date` | date | Y | Date |  |  | 2026-12-07 |
| `case_count` | integer | Y | Cases | range:0..10000000 |  | 1414 |
| `composition` | json | Y | Counts by subset/record_class/split |  |  |  |
| `annotation_status` | json | Y | Counts by validation_status |  |  |  |
| `checksums_uri` | string | Y | Manifest with sha256 per file |  |  | 10_RELEASES/release_manifest.json |
| `changes` | text | Y | Changes from previous |  |  |  |
| `known_limitations` | text | Y | Limitations |  |  |  |

