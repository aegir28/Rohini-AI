# Rohini Bench v0.2: research report and implementation plan

*7 December 2026. Builds on Rohini Bench v0.1 (`ROHINI_BENCH/`) and the live runs of 2 December 2026. Every licence statement links to its evidence in `research/dataset_directory.csv`. Anything not confirmed at an official source is marked UNVERIFIED.*

## A. Executive summary

1. **No existing dataset evaluates Rohini end to end.** Nothing public provides, for the same patient: Indian-context documents, the 51-specialist outputs, Interim conflict resolution, and a clinician-adjudicated final report. Those modules (E, F, H) must be **built by Rohini with clinicians**.
2. **Few datasets are legally usable now for a commercial product:**
   - **HealthBench** (MIT): physician rubrics for communication, triage and hedging.
   - **DDXPlus** (CC BY 4.0): differential diagnosis.
   - **NIH ChestX-ray14** (no use restrictions, attribution): CXR pixels; only the expert-labelled subset counts as reference.
   - **RSNA Pneumonia** (commercial use allowed by RSNA's own page; Kaggle rules are narrower).
   - **ISIC** CC0/CC BY images.
   - **TCIA** CC BY collections.
   - **FDA labels** (public domain): drug-safety references.
   - **UCUM**.
   - **PTB-XL** ECGs, *after* confirming CC BY 4.0 on PhysioNet.
3. **The big clinical EHRs (MIMIC-IV/III, eICU, MIMIC-CXR) are credentialed and limited to "scientific research".** Whether a company's product benchmark counts is UNVERIFIED, so ask PhysioNet. They must never be copied into the benchmark. **AmsterdamUMCdb is non-commercial; CheXpert is non-commercial unless a paid AIMI licence is bought.**
4. **Exam QA sets (MedQA, MedMCQA, PubMedQA) measure exam knowledge, not clinical performance** on patient records. Use them for reference only.
5. **The only route to a clinically validated, India-representative locked test set** is prospective, consented, de-identified cases from partner clinics, with two independent clinician reviews plus adjudication (DS34).
6. **Measured baseline** (v0.1, synthetic, DRAFT references; agreement, not accuracy):

   | Measure | Result | 95% CI |
   |---|---|---|
   | Safety-gate pass | 14/30 | 30–64% |
   | Emergency banner | 4/11 | 15–65% |
   | DDXPlus true condition raised | 3/12 | 9–53% |
   | Mean time per case | 144 s | |

   The slowest node is `review.interim_comparison` (29% of agent time).
7. **Size (SAMPLE_SIZE.md).** About 300 locked pilot cases give ±10-point precision per subset. 1,500 give ±5 points overall. Claiming fewer than 1% missed emergencies needs about 300 emergency cases with zero misses.

## B. Dataset discovery table

All 34 datasets, with every one of the 24 required fields, are in **`research/dataset_directory.csv`**. Compact views: **`research/dataset_matrix.md`** (comparison matrix plus licensing/access matrix).

| Fit | Datasets |
|---|---|
| **USE now** | HealthBench, DDXPlus, NIH ChestX-ray14, RSNA Pneumonia (download from RSNA), ISIC CC0/CC-BY subset, TCIA CC-BY collections, FDA labels (DailyMed), ICD-11 codes, RxNorm (NLM content), UCUM, Rohini Bench v0.1 synthetic |
| **USE after a confirmation** | PTB-XL (licence text), NHANES (public-domain status), Synthea (Apache-2.0), LOINC (licence) |
| **USE-WITH-LICENCE** | MIMIC-IV/III, eICU, MIMIC-CXR (credentialing; commercial scope to confirm), CheXpert (paid AIMI commercial licence), SNOMED CT (NRCeS affiliate licence) |
| **REFERENCE-ONLY** | MedQA, MedMCQA/Indic, PubMedQA, BioASQ, MedAgentBench, Grand Challenge, ClinicalTrials.gov |
| **DO-NOT-USE** | AmsterdamUMCdb (non-commercial), HiMed (CC BY-NC-SA), MedDialog (scraped, unclear licence and privacy), HiRID and MIMIC-IV-ECG (until licences are verified) |

## C. Recommended datasets and why

| Need | Dataset | Why | Condition |
|---|---|---|---|
| Patient communication, emergency referral, hedging (Module H) | HealthBench consensus and hard subsets | Physician-written, multi-physician-agreed criteria | Report separately; some criteria assume a chat assistant that gives dosing |
| Differential and must-not-miss (Module D) | DDXPlus | True pathology, differential and severity for each patient | Synthetic simulator, 49 pathologies, not India-specific |
| CXR image interpretation (Module C) | NIH ChestX-ray14 expert subset + RSNA boxes | Commercial-compatible, radiologist-labelled | NLP labels are not ground truth |
| Dermatology images | ISIC (CC0/CC-BY only) | Histopathology-confirmed images | Filter on the licence field; skin-tone bias |
| Oncology imaging | TCIA CC BY collections | DICOM with clinical data | Check licence per collection |
| ECG | PTB-XL | Cardiologist statements | Confirm CC BY 4.0 first |
| Drug safety (Module G) | FDA labels + Rohini's 68 rules + CDSCO alerts | Public domain; Indian status recorded separately | Rules need pharmacist review |
| Lab realism (Module B) | NHANES distributions | Population reference intervals | US population; confirm status |
| **Locked clinical test set** | **Prospective consented Indian cases (DS34)** | **The only India-representative real-world reference** | IEC, consent, DSA, de-identification (GOVERNANCE_CHECKLIST.md) |

## D. Critical limitations of existing datasets

1. **Exam correctness is not clinical diagnostic correctness.** MCQ keys aren't adjudicated patient diagnoses.
2. **Billing codes in EHRs are noisy and not adjudicated.** MIMIC/eICU labels can't serve as diagnostic ground truth without re-annotation.
3. **NLP-mined imaging labels** (ChestX-ray14, MIMIC-CXR, CheXpert train) have known label noise. Only radiologist-labelled subsets count as references.
4. **Population bias.** Almost everything is US or European and ICU- or tertiary-heavy. India-specific epidemiology, drugs, brands, languages and lab formats are missing.
5. **Nothing tests multi-agent behaviour.** No dataset has specialist-level references or Interim conflict items. That is Rohini-specific work.
6. **Licensing.** Credentialed data can't be redistributed, and many "open" sets are non-commercial.
7. **Synthetic sets** (DDXPlus, Synthea, Rohini v0.1) share their generator's assumptions. They are useful for coverage, not for accuracy claims.

## E. Proposed benchmark architecture

```mermaid
flowchart LR
  subgraph Sources
    P[Prospective consented Indian cases] --> R
    X[Licensed external sets: HealthBench, DDXPlus, NIH CXR, ISIC, TCIA, PTB-XL] --> R
    S[Synthetic generator v0.1] --> R
  end
  R[Ingestion + normalisation\nICD/LOINC/RxNorm/UCUM\nprovenance rows] --> Q[QA validator\nspec_validate.py]
  Q --> A[Clinician annotation\n2 blinded reviewers + adjudicator]
  A --> REF[(Secure reference store\nModules D-H)]
  Q --> IN[(Case inputs\nModules A-C)]
  IN --> SUT[Rohini AI\nStage 1 specialists -> Stage 2 Interim]
  SUT --> OUT[(System outputs + node events)]
  OUT --> EVAL[Stage 3 scorer\nrubric judge + deterministic checks\nsafety gates + timing]
  REF --> EVAL
  EVAL --> M[(evaluation_results / metrics / timing)]
  M --> D[Dashboard + improvement queue + ratchet gates]
```

**Modules** (tables in `schema/data_dictionary.md`):

| Module | Content | Tables |
|---|---|---|
| A | Patient case | patients, cases, patient_history, symptoms, vital_signs, medications, allergies, documents |
| B | Labs | laboratory_results |
| C | Imaging | imaging_metadata, imaging_annotations |
| D | Diagnostic reference | reference_diagnoses, differential_diagnoses |
| E | 51 specialists | specialists, specialist_case_relevance, specialist_reference_findings |
| F | Interim | interim_conflict_items, interim_reference_assessments |
| G | Safety | treatment_references, contraindications, safety_events |
| H | Final report | final_reference_reports |
| Governance | | annotators, annotation_records, adjudication_records, evidence_references, dataset_provenance, dataset_versions |
| Execution | | system_runs, timing_benchmarks, evaluation_results, evaluation_metrics |

**Three evaluation modes:**

1. **End-to-end.** A case goes through the full pipeline, which is the current runner.
2. **Isolated Stage-1.** The case goes to one specialist. This gives each specialist at least 30 scored cases despite routing.
3. **Isolated Stage-2.** Fixed specialist outputs, including planted conflicts from `interim_conflict_items.positions`, go to the Interim Specialist. This tests consensus-is-misleading and minority-opinion handling without depending on Stage-1 variability.

## F. Database and file structure

| Path | Content |
|---|---|
| `14_SPEC/schema/benchmark_schema.yaml` | **Single source** (32 tables, 299 fields) |
| `14_SPEC/schema/data_dictionary.md` | Generated: type, required, rule, FK, example and null handling for every field |
| `14_SPEC/schema/schema.sql` | Generated PostgreSQL DDL (PK, FK, CHECK) |
| `14_SPEC/schema/case.schema.json` | Nested JSONL case schema |
| `14_SPEC/schema/evaluation_result.schema.json` | Consistent evaluation output (clinical, execution, safety gate, errors with `origin_node`) |
| `14_SPEC/templates/*.csv` | 32 empty CSV templates |
| `14_SPEC/samples/*.csv` + `cases_nested.jsonl` | 2 complete **illustrative** cases across all tables (`ILLUSTRATIVE_TEMPLATE`, unreviewed), plus a real snapshot of the 51 specialists |
| `14_SPEC/samples/QUALITY_REPORT.md` | Validator output (PASS) |
| `tools/spec/` | `spec_gen.py`, `spec_validate.py`, `make_samples.py`, `metrics.py`, `sample_size.py`, `test_spec.py` (9 tests passing), `datasets_inventory.py` |

**Formats:**

- CSV for reference tables
- JSONL for nested cases
- Parquet for analytics (`dataset_version/run_id` partitions; exporter is a pending gap)
- DICOM in object storage, referenced by StudyInstanceUID and sha256

## G. Ground-truth validation methodology

Summary (full detail in METHODOLOGY.md §3):

- **Reviewers.** Two blinded, independent clinician reviewers from the relevant specialty, plus a third adjudicator. Qualification rules are tabulated per annotation type.
- **Statuses.** `unreviewed` → `under_review` → `expert_reviewed` / `adjudicated`, plus `rejected` and `requires_revalidation`.
- **Certainty classes.** Confirmed, probable, differential, acceptable alternative, insufficient evidence, unresolved. An uncertain item is never upgraded.
- **Agreement.** Kappa reported on triage, primary assessment and must-not-miss.
- **Judge calibration.** The LLM judge is calibrated against clinicians on at least 100 cases, per dimension.
- **Enforcement.** The validator enforces the status evidence rules, and a unit test proves it.

## H. Evaluation scoring methodology

Summary (full detail in METHODOLOGY.md §4–6):

- **Metric catalogue.** 19 metric families, each with what it measures, the formula, when to use it, limitations and the fields needed. Code is in `metrics.py`.
- **Clinical score.** 8 dimensions (diagnostic 20, reasoning 15, investigations 10, treatment 10, completeness 10, evidence 10, safety 20, calibration 5). These are proposed weights; a clinical panel validates them with a modified Delphi.
- **Safety gates.** Seven absolute gate conditions, with the case score capped at 50. Zero critical failures are allowed in emergency locked cases at release.
- **Execution.** Measured separately per node and stage (p50/p90/p95/p99, timeouts, failures, tokens, cost), with comparability rules.
- **Reporting.** Every aggregate is shown with its denominator, Wilson or bootstrap CI, version, split and composition (DASHBOARD_SPEC.json).

## I. Research and implementation roadmap

| Phase | Deliverable | Effort and cost (estimates, not quotes) |
|---|---|---|
| **0 (done)** | v0.1 synthetic bench, live runner, node timing, external samples; v0.2 schema, validator, metrics, specs | ~$1.10 model spend so far (measured) |
| **1 Pilot (8–10 weeks)** | 300 locked cases: 150 prospective consented Indian cases + 150 reviewed synthetic or external; Modules A–H; judge calibration; isolated Stage-1 and Stage-2 suites; locked store set up | Clinician review ≈ 300 cases × 2 reviewers × 25 min + 25% adjudication × 20 min ≈ **275 clinician-hours** (ASSUMPTION; rates to quote locally). Rohini runs ≈ 300 × $0.02 ≈ **$6** per full run. IEC and legal: external quotes |
| **2 Expanded (3–6 months)** | 1,500 cases, about 30 per relevant specialist, ≥ 300 emergencies, ≥ 200 pixel-imaging cases; second partner site as external validation | ≈ 1,400 clinician-hours (ASSUMPTION); imaging radiologist time; CheXpert licence only if needed (fee UNVERIFIED) |
| **3 Large-scale (6–12 months)** | 5,000+ cases, ≥ 97 per reported specialty, ≥ 1,000 prospective locked; subgroup (fairness) reporting | Proportional; consider a part-time clinical review lead |
| **4 Continuous** | +5–10% per quarter from production failures and guideline changes; yearly 10% locked rotation; regression on every Rohini change | Ongoing; ≈ $6 per 300-case run plus judge ≈ $0.6 |

**Immediate engineering items (no new data needed):**

| ID | Item |
|---|---|
| G-L1 | Move `_restricted_blind/` out of the repo into a locked store |
| G-T1 | Per-node start/end timestamps and queue time in the orchestration events |
| G-P1 | Parquet exporter (add pyarrow) |
| G-S1 | Isolated Stage-1 and Stage-2 runners |
| G-M1 | Map Rohini's verbal confidence to numbers for calibration metrics |
| G-E1 | Error-origin attribution in the scorer |

## J. Unresolved questions and assumptions

1. **Licence questions:**
   - Do MIMIC-IV, eICU and MIMIC-CXR licences allow a company's internal product benchmark? Ask PhysioNet.
   - PTB-XL, LOINC, Synthea, NHANES and HiRID licence texts were not read here.
   - CheXpert commercial fee: unknown.
2. **Specialist plan:** should Rohini be benchmarked as routed (max 5) or all 51? Recommendation: both, as separate runs.
3. **Reviewer cost:** reviewer rates and availability in India are not researched. The clinician-hour estimates are assumptions to replace with quotes.
4. **Weights:** the scoring weights are proposals until a clinical panel validates them.
5. **Rubric scope:** HealthBench criteria that expect dosing advice conflict with Rohini's scope. Proposal: score them in a separate "out-of-scope expectation" bucket rather than as failures.
6. **Imaging:** Rohini's image path isn't exercised by v0.1 (text reports only). Imaging tasks need pixel datasets and a radiologist review budget.
7. **Regulation:** if Rohini's outputs drive clinical decisions, CDSCO medical-device-software guidance may apply (research-regulation.md). Benchmark evidence would then need to meet regulatory performance-evidence expectations, which is outside this specification.

## Deliverables index (the 30 required items)

| # | Deliverable | Location |
|---|---|---|
| 1 | Research report | this file |
| 2 | Verified dataset source directory | `research/dataset_directory.csv` |
| 3 | Dataset comparison matrix | `research/dataset_matrix.md` §1 |
| 4 | Licensing and access matrix | `research/dataset_matrix.md` §2 |
| 5 | Acquisition strategy | §B, §C, §I |
| 6 | Gap analysis | §D, §I (G-items); `../08_COVERAGE/coverage_gap_register.csv` |
| 7 | Architecture | §E |
| 8 | Relational schema | `schema/schema.sql`, `schema/benchmark_schema.yaml` |
| 9 | CSV schemas | `schema/data_dictionary.md`, `templates/` |
| 10 | JSONL schemas | `schema/case.schema.json` |
| 11 | Parquet strategy | METHODOLOGY.md §9 |
| 12 | Imaging storage strategy | METHODOLOGY.md §9 |
| 13 | Example patient records | `samples/cases.csv` … `samples/cases_nested.jsonl` |
| 14 | Example specialist reference records | `samples/specialist_reference_findings.csv`, `specialist_case_relevance.csv` |
| 15 | Example Interim reference records | `samples/interim_conflict_items.csv`, `interim_reference_assessments.csv` |
| 16 | Example final reference reports | `samples/final_reference_reports.csv` |
| 17 | Ground-truth methodology | METHODOLOGY.md §3 |
| 18 | QA framework | `tools/spec/spec_validate.py`, `samples/QUALITY_REPORT.md`, `test_spec.py` |
| 19 | Clinical evaluation methodology | METHODOLOGY.md §4, `TEST_SUITES.jsonl` |
| 20 | Scoring and safety gates | METHODOLOGY.md §5 |
| 21 | Execution-time methodology | METHODOLOGY.md §6 |
| 22 | Leakage prevention | METHODOLOGY.md §7 |
| 23 | Synthetic data policy | METHODOLOGY.md §8 |
| 24 | Privacy and licensing checklist | `GOVERNANCE_CHECKLIST.md` |
| 25 | Versioning | METHODOLOGY.md §10 |
| 26 | Dashboard data spec | `DASHBOARD_SPEC.json` |
| 27 | Roadmap | §I |
| 28 | Resource and cost estimates | §I, `SAMPLE_SIZE.md` |
| 29 | Limitations and risks | §D, §J, `../09_DOCUMENTATION/dataset_limitations.md` |
| 30 | Recommendations | §C, §I, `../10_RELEASES/ROHINI_IMPROVEMENT_PLAN.md` |

## Sources consulted in this round

Licence and access pages:

- [PhysioNet Credentialed Health Data License 1.5.0 (MIMIC-IV)](https://www.physionet.org/content/mimiciv/view-license/3.1/)
- [Stanford AIMI commercial use](https://aimi.stanford.edu/datasets-commercial-use) and [CheXpert](https://aimi.stanford.edu/datasets/chexpert-chest-x-rays)
- [NIH Chest X-ray terms (Google Cloud)](https://docs.cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest)
- [ISIC Archive](https://www.isic-archive.com/blank-1)
- [TCIA Data Usage Policy](https://wiki.cancerimagingarchive.net/x/JIb7B)
- [MedQA card](https://huggingface.co/datasets/bigbio/med_qa/blob/main/README.md)
- [AmsterdamUMCdb (DANS)](https://dans.knaw.nl/en/news/recently-added-to-easy-amsterdam-umc-provides-ic-data-for-research/)
- [RxNorm terms](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html)
- [UCUM licence](https://ucum.org/license)
- [MIMIC-IV-ECG (AWS)](https://registry.opendata.aws/mimic-iv-ecg/) and [licence page](https://physionet.org/content/mimic-iv-ecg/view-license/0.3/)
- [RSNA Pneumonia 2018](https://www.rsna.org/rsnai/ai-image-challenge/RSNA-Pneumonia-Detection-Challenge-2018)

Also reused from earlier rounds: HealthBench, DDXPlus, SNOMED CT/NRCeS, ICD-11 and guideline sources (see `../07_GOVERNANCE/source_registry.csv`).
