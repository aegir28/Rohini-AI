# Privacy and licensing policy

## Privacy

- **Every record is synthetic.** No real, de-identified or adapted patient data was used. Names carry the suffix `(SYNTHETIC)` and every document begins with `*** SYNTHETIC TEST DOCUMENT - NOT A REAL MEDICAL RECORD ***`. Any resemblance to a real person is coincidental, because the names are common Indian names.
- `tools/validate.py` scans every asset and collection for Aadhaar-like numbers, mobile numbers and email addresses, and fails the build if it finds one.
- Using real cases (including de-identified ones) requires all of the following before anything is added:
  - explicit consent
  - a documented purpose
  - DPDP Act / Rules compliance
  - legal sign-off
  - an access-controlled store

  Re-identifying de-identified data is prohibited.
- No credentials, tokens or API keys are stored in any Rohini Bench file.
- Synthetic documents must never be presented as authentic records: the banner may not be removed from any asset.

## Labelling

| Label | Meaning |
|---|---|
| `case_origin = synthetic_ai_drafted_from_condition_template` | All v0.1 records |
| `sourced` / `adapted` / `clinician_authored` | Reserved for future records; must carry provenance and licence |

AI-generated clinical content is never represented as independently validated evidence (see `clinical_validation_protocol.md`).

## Licensing

| Class | Rule applied in Rohini Bench |
|---|---|
| A | Free to use, e.g. US FDA labels (US government work) and project-authored content |
| B | Use with conditions. ICD-11 is CC BY-ND 3.0 IGO: codes are used as identifiers only, and no crosswalk is shipped because mappings need a WHO agreement. The MHRA Drug Safety Update is under the Open Government Licence |
| C | Reference only: ADA, KDIGO, GINA, GOLD, AHA/ACC, AGS Beers, journal articles. Cited by ID; no text, tables or algorithms copied |
| D | Permission required. **ESC** guidelines may not be used in AI/software tools without a licence. **NICE** content needs permission outside the UK. **SNOMED CT** needs an affiliate licence via NRCeS/MLDS. All are cited only, or not used |
| E | Rights unclear (most Indian government PDFs, WHO items not yet confirmed). Cited only, pending verification |

Free accessibility is never read as permission for commercial use. External datasets that were assessed, including MIMIC-IV, Synthea, HealthBench, MedMCQA and the in-repo `evals/gold`, were **not imported**. The reasons are in `07_GOVERNANCE/licensing_register.csv`.

Brand names of Indian medicines are trademarks of their owners and appear only to make synthetic prescriptions realistic.

## Access control

`_restricted_blind/` holds the blind-partition answers. It is in the repository only because this environment has no other persistent store. **Before any Rohini development agent or prompt-tuning process can read this repository, the owner must move it to access-controlled storage.** Only the hash commitment in `10_RELEASES/release_manifest.json` stays behind.

## Retention

Synthetic data has no personal-data retention limit. Version history is kept in git and `dataset_version_registry.csv`. Retired records are kept, marked `RETIRED`, for lineage.
