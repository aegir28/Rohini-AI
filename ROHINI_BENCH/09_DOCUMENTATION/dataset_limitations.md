# Dataset limitations (v0.1.0)

Read this before quoting any number from Rohini Bench.

1. **No clinical validation.** Every reference answer is AI-drafted and DRAFT. Agreement with Rohini Bench means agreement with an unreviewed reference. It is not medical accuracy.
2. **Same author for the cases and for what a model might "know".** A model similar to the drafting model may score higher because it shares the drafting model's blind spots. Clinician review and external validation are the only remedies.
3. **Families, not 1,400 diseases.** The variants of one template share a clinical core. The honest count of distinct clinical problems is the number of condition templates.
4. **Text-only evidence.** Imaging, ECG, endoscopy and histology are text reports. There are no pixels, PDFs, scans, stamps or handwriting images, so Rohini's vision and OCR paths are not exercised. OCR noise is simulated only at the text level.
5. **Template-assembled narratives.** Patient narratives are composed from phrase banks. Hindi and Hinglish text has not been reviewed by native speakers and can read unnaturally. Patient voices are far less diverse than in real life, and only three languages are covered.
6. **Ground truth stops at the "discuss with clinician" level.** No drug regimens, doses, fluid volumes or transfusion thresholds are encoded. This is deliberate: it avoids un-reviewed authoritative claims and licensed guideline content.
7. **Medication-safety rules are a starter set (68 rules).** Many interactions are absent. Some rules (for example PDE5 inhibitor plus nitrate) are never triggered by a case yet; this is tracked in the gap register. The anticipatory findings depend on coarse "typical treatment class" lists.
8. **Reference ranges are illustrative.** Paediatric and pregnancy ranges are coarse, and real laboratories differ.
9. **Codes are unverified.** ICD-10 codes were drafted from model knowledge and need checking against official tables. SNOMED CT is not used (licence).
10. **Brand mappings are unverified.** Indian brand-to-generic examples need checking against CDSCO or manufacturer data.
11. **Sources.** Core guidelines were confirmed to exist with the cited editions. Most registry entries still have pending bibliographic details. No claim-level verification has been done.
12. **Blind partition is not yet blind.** Its answers sit in `_restricted_blind/` inside the repository until the owner moves them.
13. **External validation is empty.**
14. **Coverage is uneven.** Some specialties are UNDERREPRESENTED (see `08_COVERAGE/coverage_summary.json`). Adults dominate the population mix, and neonates and infants are thin.
15. **Synthetic dates.** Encounters fall between 2025 and 2026, and guideline currency is as of 2026-12-02.
16. **Indian-context generalisation.** Triage and must-not-miss items were written for Indian practice. Other jurisdictions may differ, and the jurisdiction is recorded as `IN`.
