# Privacy, licensing and governance checklist

Legal facts here come from `company/strategy/research-regulation.md` (secondary sources; counsel to confirm). Items marked UNVERIFIED must not be relied on without counsel.

## Before any real patient data enters Rohini Bench

| # | Check | Requirement | Status |
|---|---|---|---|
| 1 | Lawful basis | Explicit, itemised consent naming benchmarking/evaluation as a purpose (DPDP Act s.5-6; SPDI Rules until about May 2027). Health data is sensitive personal data under SPDI (as reported) | ☐ |
| 2 | Ethics | Institutional Ethics Committee approval for collecting and using prospective cases (ICMR AI ethics guidelines 2023, advisory but expected by partners) | ☐ |
| 3 | Data-sharing agreement | Partner clinic/hospital DSA. Defines roles (fiduciary vs processor, DPDP s.8), retention and deletion | ☐ |
| 4 | De-identification | Remove direct identifiers. Shift dates per patient. Use age bands only (5-year bands, and 90+ grouped). Free-text scrub plus manual check. DICOM header and burned-in pixel text scrub. No re-identification attempts | ☐ |
| 5 | Children | Under-18 cases need verifiable parental consent (s.9). Don't assume the clinical-establishment exemption passes to Rohini (UNVERIFIED reading) | ☐ |
| 6 | Storage | Encrypted at rest. Access-controlled bucket for the locked set, with access logs. India hosting if partners require it | ☐ |
| 7 | Cross-border | DPDP negative-list model (transfer allowed unless a country is notified). Disclose model-provider processing abroad. Use a processor contract with the AI provider (counsel to confirm) | ☐ |
| 8 | Retention | Keep only for the stated evaluation purpose. Delete on withdrawal. Processing logs at least 1 year (Rule 8 as reported) | ☐ |
| 9 | Breach | Incident process: notify the Board and affected people, with a detailed report within 72 h (as reported) | ☐ |
| 10 | GDPR / HIPAA | Only if EU residents' data or US covered-entity data is used. Not planned. If it changes: GDPR Art. 9 basis plus DPIA; HIPAA de-identification (Safe Harbor or Expert Determination) and a BAA | ☐ (n/a now) |
| 11 | Model provider | Synthetic-only today (provider not zero-retention verified, per `registry/models.yaml`). Real data needs a verified provider and the privacy gate in `app/ai/privacy_gate.py` | ☐ |

## Every external dataset (from `research/dataset_directory.csv`)

| # | Check |
|---|---|
| 1 | Licence read at the official source, with the access date recorded (`verification = VERIFIED`). Downloadable is not the same as commercially reusable |
| 2 | Commercial-use and redistribution terms recorded. Non-commercial data (CheXpert without a paid licence, AmsterdamUMCdb, ISIC CC-BY-NC images, TCIA NC collections, HiMed) is excluded from any commercial artefact |
| 3 | Credentialed data (MIMIC, eICU, MIMIC-CXR) stays with the named credentialed person, is never copied into this repository or shared, and is used only within its licence purpose ("scientific research"; commercial use to be confirmed with PhysioNet) |
| 4 | Attribution notices carried with copies (HealthBench MIT notice; DDXPlus, NIH CXR, RSNA and TCIA citations) |
| 5 | Terminologies: SNOMED CT only after NRCeS affiliate licence; ICD-11 codes as identifiers only (CC BY-ND, no crosswalk shipped); RxNorm attribution statement; UCUM licence notice; LOINC licence read first |
| 6 | Provenance row per imported record (`dataset_provenance`: dataset, source record ref, licence, transformation, date) |

## Evaluation independence

- ☐ Locked-test references stored outside every repository and CI that Rohini's code or development agents can read. (`_restricted_blind/` from v0.1 still needs moving.)
- ☐ The judge version is recorded, and re-scoring is done before comparing versions.
- ☐ No locked case content goes into prompts, tickets or commits; only aggregates are shared.
- ☐ Synthetic and real results are reported separately.
- ☐ No accuracy figure is published without denominator, CI, version and composition, and never as "clinically validated" until clinician-reviewed real cases support it.
