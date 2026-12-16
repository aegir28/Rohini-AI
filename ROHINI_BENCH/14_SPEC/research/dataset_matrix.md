# Dataset comparison and licensing matrices

Generated from `tools/spec/datasets_inventory.py` (full 24-field records: `dataset_directory.csv`). `VERIFIED` = licence read at the official source; `PARTIAL` = official page plus secondary sources; `UNVERIFIED` = do not rely on it.

## Comparison (what each dataset can measure)

| ID | Dataset | Records | Real records | Expert labels | Labs | Imaging | Longitudinal | Fit | Use in Rohini Bench |
|---|---|---|---|---|---|---|---|---|---|
| DS01 | [MIMIC-IV](https://physionet.org/content/mimiciv/) | ~300k+ patients (version-dependent; UNVERIFIED exact) | yes (de-identified) | billing ICD codes, not adjudicated | yes | no (linked MIMIC-CXR separate) | yes | **USE-WITH-LICENCE** | internal research only (lab-pattern realism, timing distributions); never copied into Rohini Bench files |
| DS02 | [MIMIC-III](https://physionet.org/content/mimiciii/) | ~46k patients (UNVERIFIED) | yes | billing codes | yes | no | yes | **USE-WITH-LICENCE** | prefer MIMIC-IV |
| DS03 | [eICU Collaborative Research Database](https://physionet.org/content/eicu-crd/) | ~200k ICU stays (UNVERIFIED) | yes | APACHE diagnoses | yes | no | within stay | **USE-WITH-LICENCE** | multi-site timing/lab realism research only |
| DS04 | [AmsterdamUMCdb](https://amsterdammedicaldatascience.nl/) | ~23k admissions (UNVERIFIED) | yes | no | yes | no | yes | **DO-NOT-USE** | not compatible with a commercial benchmark |
| DS05 | [HiRID](https://physionet.org/content/hirid/) | ~34k admissions (UNVERIFIED) | yes | no | yes | no | yes | **DO-NOT-USE (until verified)** | none for v0.2 |
| DS06 | [MIMIC-IV-ECG](https://physionet.org/content/mimic-iv-ecg/) | ~800k ECGs (UNVERIFIED) | yes | machine measurements; cardiologist reports partial (UNVERIFIED) | no | ECG | yes | **DO-NOT-USE (until verified)** | verify which licence applies to the waveform release |
| DS07 | [PTB-XL](https://physionet.org/content/ptb-xl/) | 21,799 ECGs | yes (de-identified) | cardiologist statements | no | ECG | partial | **USE (after licence confirmation)** | ECG-image/waveform module of Module C |
| DS08 | [Synthea](https://github.com/synthetichealth/synthea) | unlimited (generated) | no (synthetic) | module-defined | yes | no | yes | **USE (after licence confirmation)** | longitudinal noise / timeline stress tests |
| DS09 | [HealthBench](https://github.com/openai/simple-evals) | 5,000 conversations; 48,562 criteria | no (synthetic conversations) | physician rubric criteria (consensus subset = multi-physician agreement) | no | no | multi-turn | **USE** | external validation of patient communication, triage and hedging (IMPORTED sample: 60) |
| DS10 | [DDXPlus](https://github.com/mila-iqia/ddxplus) | ~1.3M patients, 49 pathologies | no (synthetic) | knowledge-base label + differential | no | no | no | **USE** | differential-diagnosis and must-not-miss metrics (IMPORTED sample: 60) |
| DS11 | [MedQA (USMLE)](https://github.com/jind11/MedQA) | ~12.7k English questions (UNVERIFIED) | no | exam key | in vignette | no | no | **REFERENCE-ONLY** | do not use as clinical ground truth |
| DS12 | [MedMCQA / MedMCQA-Indic](https://medmcqa.github.io/) | ~194k questions | no | exam key | no | no | no | **REFERENCE-ONLY** | Indic-language knowledge probes only |
| DS13 | [PubMedQA](https://pubmedqa.github.io/) | 1k expert-labelled + 211k generated (UNVERIFIED) | no | expert label on 1k | no | no | no | **REFERENCE-ONLY** | evidence-reasoning probe at most |
| DS14 | [BioASQ](http://bioasq.org/) | UNVERIFIED | no | expert answers | no | no | no | **REFERENCE-ONLY** | citation-support (evidence quality) metric research |
| DS15 | [MedDialog](https://github.com/UCSD-AI4H/Medical-Dialogue-System) | UNVERIFIED | real online consults (scraped) | doctor replies, not adjudicated | no | no | no | **DO-NOT-USE** | privacy and licence unclear |
| DS16 | [MedAgentBench](https://github.com/stanfordmlgroup/MedAgentBench) | 300 tasks | jittered real-derived | task answers | yes | no | yes | **REFERENCE-ONLY** | agentic task design reference |
| DS17 | [HiMed (Hindi medical benchmark)](https://arxiv.org/html/2605.24635v1) | ~6k bench items | no | benchmark key | no | no | no | **DO-NOT-USE** | internal reference only |
| DS18 | [MIMIC-CXR](https://physionet.org/content/mimic-cxr/) | ~377k images (UNVERIFIED) | yes | report-derived labels | no | CXR | yes | **USE-WITH-LICENCE** | internal imaging research only |
| DS19 | [CheXpert / CheXpert Plus](https://aimi.stanford.edu/datasets/chexpert-chest-x-rays) | ~224k radiographs (UNVERIFIED) | yes | radiologist-labelled validation/test; NLP labels on train | no | CXR | partial | **USE-WITH-LICENCE** | CXR image module if a commercial licence is bought |
| DS20 | [NIH ChestX-ray14](https://nihcc.app.box.com/v/ChestXray-NIHCC) | 112,120 images / 30,805 patients | yes (de-identified) | NLP-mined; expert subset gated | no | CXR | follow-ups | **USE** | CXR image interpretation suite (use the expert-labelled subset as reference; NLP labels are not ground truth) |
| DS21 | [RSNA Pneumonia Detection (2018)](https://www.rsna.org/rsnai/ai-image-challenge/RSNA-Pneumonia-Detection-Challenge-2018) | ~30k images (UNVERIFIED) | yes | radiologist annotations | no | CXR | no | **USE (download from RSNA, not Kaggle)** | localisation + pneumonia reference |
| DS22 | [ISIC Archive](https://www.isic-archive.com/) | UNVERIFIED (hundreds of thousands) | yes | histopathology-confirmed for many | no | dermoscopy | partial | **USE (CC0 / CC-BY subset only)** | dermatology image suite; filter by licence field |
| DS23 | [The Cancer Imaging Archive (TCIA)](https://www.cancerimagingarchive.net/) | many collections | yes | varies (some histopathology-confirmed) | some | CT/MRI/PET/WSI | varies | **USE (per-collection check)** | oncology imaging suite; record each collection's licence in provenance |
| DS24 | [Grand Challenge datasets](https://grand-challenge.org/) | varies | varies | challenge references | no | varies | varies | **REFERENCE-ONLY (per challenge)** | source of task designs; licence per dataset |
| DS25 | [NHANES](https://www.cdc.gov/nchs/nhanes/) | ~5-10k persons per cycle (UNVERIFIED) | survey (de-identified) | no | yes (extensive) | no | cycles (cross-sectional) | **USE (after confirmation)** | realistic lab value distributions and reference-interval sanity checks (Module B) |
| DS26 | [FDA labels (DailyMed)](https://dailymed.nlm.nih.gov/) | ~150k labels (UNVERIFIED) | n/a | n/a | n/a | n/a | n/a | **USE** | Module G contraindication and interaction reference (US); Indian CDSCO status recorded separately |
| DS27 | [ClinicalTrials.gov](https://clinicaltrials.gov/) | 500k+ studies (UNVERIFIED) | no | no | aggregate | no | no | **REFERENCE-ONLY** | evidence references for treatment items |
| DS28 | [SNOMED CT (India release)](https://www.nrces.in/standards/snomed-ct) | n/a | n/a | n/a | n/a | n/a | n/a | **USE-WITH-LICENCE** | diagnosis coding in Module D once licensed |
| DS29 | [ICD-10 / ICD-11](https://icd.who.int/) | n/a | n/a | n/a | n/a | n/a | n/a | **USE** | primary diagnosis code column; no crosswalk shipped |
| DS30 | [LOINC](https://loinc.org/) | n/a | n/a | n/a | n/a | n/a | n/a | **USE (after licence read)** | test_code column in Module B |
| DS31 | [RxNorm](https://www.nlm.nih.gov/research/umls/rxnorm/) | n/a | n/a | n/a | n/a | n/a | n/a | **USE** | generic drug coding; Indian brands mapped separately |
| DS32 | [UCUM](https://ucum.org/) | n/a | n/a | n/a | n/a | n/a | n/a | **USE** | unit column validation |
| DS33 | [Rohini Bench v0.1 synthetic set](ROHINI_BENCH/) | 1,414 scenarios; 6,183 tasks | no (synthetic) | AI-drafted, NOT clinician reviewed | yes | text reports only | yes (59 longitudinal) | **USE** | coverage, stress and safety-gate testing; never reported as clinical accuracy until reviewed |
| DS34 | [Prospective consented Indian cases (to be collected)](n/a) | target 300-1,000 | yes | two clinicians + adjudicator | yes | yes | yes | **USE (when collected)** | the only path to a clinically validated, India-representative locked test set |

## Licensing and access

| ID | Dataset | Access | Licence | Commercial use | Redistribution | Privacy | Verification | Evidence |
|---|---|---|---|---|---|---|---|---|
| DS01 | MIMIC-IV | credentialed (CITI training + DUA) | PhysioNet Credentialed Health Data License 1.5.0 | licence limits use to 'scientific research' (commercial product use UNVERIFIED; ask PhysioNet) | no (no sharing of access) | no re-identification; no sharing; data stays with licensee | PARTIAL | https://www.physionet.org/content/mimiciv/view-license/3.1/ |
| DS02 | MIMIC-III | credentialed | PhysioNet Credentialed Health Data License | as DS01 | no | as DS01 | PARTIAL | https://physionet.org/content/mimiciii/ |
| DS03 | eICU Collaborative Research Database | credentialed | PhysioNet Credentialed Health Data License (UNVERIFIED version) | UNVERIFIED | no | as DS01 | UNVERIFIED | https://physionet.org/content/eicu-crd/ |
| DS04 | AmsterdamUMCdb | training + access/end-user licence form (intensivist signature reported) | AmsterdamUMCdb End User License (non-commercial scientific research) | no | no | GDPR | PARTIAL | https://dans.knaw.nl/en/news/recently-added-to-easy-amsterdam-umc-provides-ic-data-for-research/ |
| DS05 | HiRID | credentialed (UNVERIFIED) | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | UNVERIFIED | search 2026-12-07 returned no licence text |
| DS06 | MIMIC-IV-ECG | sources conflict: ODbL (AWS registry) vs PhysioNet credentialed licence pages | CONFLICTING (ODbL v1.0 vs PhysioNet Credentialed 1.5.0) | UNVERIFIED | UNVERIFIED | no re-identification | PARTIAL | https://registry.opendata.aws/mimic-iv-ecg/ ; https://physionet.org/content/mimic-iv-ecg/view-license/0.3/ |
| DS07 | PTB-XL | open access | CC BY 4.0 (stated on secondary pages; PhysioNet page not readable from here) | yes if CC BY 4.0 confirmed | yes with attribution | de-identified | PARTIAL | https://registry.opendata.aws/ptb-xl/ |
| DS08 | Synthea | open | Apache-2.0 (UNVERIFIED this session) | yes if Apache-2.0 | yes | none (synthetic) | UNVERIFIED | https://github.com/synthetichealth/synthea |
| DS09 | HealthBench | open | MIT | yes | yes with notice | none | VERIFIED | https://raw.githubusercontent.com/openai/simple-evals/main/LICENSE (read 2026-12-02) |
| DS10 | DDXPlus | open | CC BY 4.0 | yes with attribution | yes with attribution | none | VERIFIED | https://github.com/mila-iqia/ddxplus README (read 2026-12-02) |
| DS11 | MedQA (USMLE) | open | UNKNOWN (HF card says unknown) | UNVERIFIED | UNVERIFIED | none | PARTIAL | https://huggingface.co/datasets/bigbio/med_qa |
| DS12 | MedMCQA / MedMCQA-Indic | open | Apache-2.0 per HF metadata / MIT per AIKosh listing; repo LICENSE not found | UNVERIFIED | UNVERIFIED | none | PARTIAL | https://aikosh.indiaai.gov.in/home/datasets/details/medmcqa_indic.html |
| DS13 | PubMedQA | open | MIT (UNVERIFIED this session) | UNVERIFIED | UNVERIFIED | none | UNVERIFIED | search 2026-12-07 found no licence |
| DS14 | BioASQ | registration | BioASQ terms (UNVERIFIED) | UNVERIFIED | UNVERIFIED | none | UNVERIFIED | search 2026-12-07 found no terms |
| DS15 | MedDialog | open download | UNVERIFIED | UNVERIFIED | UNVERIFIED | scraped personal health text | UNVERIFIED | search 2026-12-07 found no licence |
| DS16 | MedAgentBench | GitHub + FHIR server | code MIT; data 'custom' (secondary source) | UNVERIFIED | UNVERIFIED | UNVERIFIED | PARTIAL | https://stanfordmlgroup.github.io/projects/medagentbench |
| DS17 | HiMed (Hindi medical benchmark) | open | CC BY-NC-SA 4.0 (paper) | no | share-alike NC | none | PARTIAL | https://arxiv.org/html/2605.24635v1 |
| DS18 | MIMIC-CXR | credentialed | PhysioNet Credentialed Health Data License (UNVERIFIED version) | UNVERIFIED (research-only clause) | no | as DS01 | PARTIAL | https://physionet.org/content/mimic-cxr/ |
| DS19 | CheXpert / CheXpert Plus | registration; research use agreement | Stanford Dataset Research Use Agreement (non-commercial); paid annual commercial licence available | only via paid AIMI commercial licence | no | de-identified | VERIFIED | https://aimi.stanford.edu/datasets-commercial-use ; arXiv 2405.19538 |
| DS20 | NIH ChestX-ray14 | open download | no use restrictions; attribution required (link, CVPR 2017 citation, acknowledge NIH CC) | yes | yes with attribution | de-identified | PARTIAL | https://docs.cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest |
| DS21 | RSNA Pneumonia Detection (2018) | download | RSNA page: commercial and non-commercial use with attribution; Kaggle rules narrower | yes via RSNA terms (conflict with Kaggle rules) | attribution | de-identified | PARTIAL | https://www.rsna.org/rsnai/ai-image-challenge/RSNA-Pneumonia-Detection-Challenge-2018 |
| DS22 | ISIC Archive | open | per-image Creative Commons: CC0, CC BY, or CC BY-NC | only CC0 / CC BY images | per image licence | de-identified | VERIFIED | https://www.isic-archive.com/ FAQ (per-image licence) |
| DS23 | The Cancer Imaging Archive (TCIA) | open or limited per collection | default CC BY 3.0/4.0; some collections CC BY-NC; limited-access custom | yes for CC BY collections | with attribution + DOI | de-identified | PARTIAL | https://wiki.cancerimagingarchive.net/x/JIb7B (Data Usage Policy) |
| DS24 | Grand Challenge datasets | per challenge | per challenge (often non-commercial) | per challenge | per challenge | varies | UNVERIFIED | https://grand-challenge.org/ |
| DS25 | NHANES | open | US public-use data (public domain; UNVERIFIED this session) | yes if public domain | yes | public-use files | UNVERIFIED | https://www.cdc.gov/nchs/nhanes/ |
| DS26 | FDA labels (DailyMed) | open | US government work (label text public domain) | yes | yes | none | PARTIAL | https://dailymed.nlm.nih.gov/ |
| DS27 | ClinicalTrials.gov | open | US government (terms of use) | yes (terms) | yes (terms) | none | UNVERIFIED | https://clinicaltrials.gov/ |
| DS28 | SNOMED CT (India release) | affiliate licence via MLDS (free in India) | SNOMED CT Affiliate Licence | yes after affiliate licence | per licence | n/a | VERIFIED | https://www.nrces.in/standards/snomed-ct (2026-12-02) |
| DS29 | ICD-10 / ICD-11 | open | ICD-11: CC BY-ND 3.0 IGO; ICD-10 terms UNVERIFIED | codes as identifiers OK (ICD-11) | no adaptations (ICD-11) | n/a | PARTIAL | https://www.who.int/publications/m/item/icd-11-terms-of-use-and-license-agreement |
| DS30 | LOINC | free account | LOINC licence (free; terms UNVERIFIED this session) | UNVERIFIED (commonly free) | UNVERIFIED | n/a | UNVERIFIED | loinc.org (not read) |
| DS31 | RxNorm | free UMLS licence for full release | RxNorm names/codes public domain; full release includes restricted sources; attribution statement required | yes for NLM-created content | attribution | n/a | VERIFIED | https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html |
| DS32 | UCUM | open | UCUM licence v1.1 (royalty-free, revocable) | yes | yes | n/a | VERIFIED | https://ucum.org/license |
| DS33 | Rohini Bench v0.1 synthetic set | project-internal | project-owned | yes | project decision | none (synthetic) | VERIFIED | ROHINI_BENCH/10_RELEASES/FINAL_REPORT.md |
| DS34 | Prospective consented Indian cases (to be collected) | ethics-approved protocol | data-sharing agreement | yes under DSA | no | DPDP / SPDI, consent, India hosting | n/a | company/strategy/research-regulation.md |
