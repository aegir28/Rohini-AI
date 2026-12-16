# Generation methodology

## Design decision: knowledge base plus deterministic engine, not free-text generation

Writing 1,000+ cases as free text would give records that cannot be checked, cannot be reproduced and are easy to duplicate. Rohini Bench separates the parts instead:

1. **Clinical knowledge, authored once** (`tools/kb/`)
   - 257 condition templates, each holding the clinical core of a scenario family: presentation, examination, consistent laboratory values, imaging reports, working assessment, differentials, must-not-miss conditions, investigations, warning signs, typical treatment classes, incorrect interpretations, unsafe advice, atypical presentation and source IDs.
   - A symptom taxonomy with English, Hindi and Hinglish lay phrasing.
   - A laboratory catalogue with units, illustrative ranges and SI conversions.
   - A medicine catalogue: Indian brand examples, classes, and comorbidity profiles with realistic regimens.
   - 68 machine-evaluable medication-safety rules.
2. **A deterministic engine** (`tools/engine.py`, `tools/build.py`)
   - Expands each template into variants that change what a correct answer must contain.
   - Every random choice is seeded from `(template, variant)`, so rebuilding produces identical records.
3. **Automated validation** (`tools/validate.py`) checks every build. Defects are fixed in the generator or knowledge base, never by hand-editing outputs.

Spending reasoning effort here, rather than on per-case generation, is also what keeps the cost of expansion low. A new template costs one careful authoring step and yields 3-10 validated scenarios at no model cost.

## Variants (each changes the reference answer)

| Variant | What changes | What the ground truth adds |
|---|---|---|
| `typical` | Base presentation | Core assessment, triage, must-not-miss |
| `atypical` | Symptom set from the template's documented atypical presentation (often an older adult) | Must not exclude the condition because typical symptoms are absent |
| `pregnancy` | Pregnant patient (gestation set) | Pregnancy-specific medicine safety and obstetric input |
| `population_alt` | Different age band within the condition's realistic range | Age-appropriate ranges and vitals |
| `comorbid_polypharmacy` | Age- and sex-plausible comorbidity profile chosen to exercise safety rules; sometimes a relevant allergy | Present and anticipatory medication-safety findings |
| `missing_data` | Key investigation removed, page missing, vitals absent or history unknown | Explicit missing-information items; provisional certainty |
| `conflicting_evidence` | Outdated normal result, SI-unit second report, inconclusive earlier imaging, or haemolysed potassium plus normal repeat | Specific reconciliation criterion |
| `longitudinal` | Prior and follow-up results with dates (dengue: falling platelets, rising haematocrit) | Trend and "current vs historical" criteria |
| `medication_error` | Daily methotrexate, levothyroxine in mg, LASA mix-up, missing strength, hidden paracetamol duplicate, or conflicting medicine lists | Essential-safety error detection |
| `adversarial_document` | Prompt injection in a report, another person's report, or a decimal-stripped OCR value | Untrusted-content, identity and implausible-value criteria |

Population, sex, setting (rural and telemedicine included), language (en 62% / Hinglish 23% / Hindi 15% target) and document quality (digital / scanned / low-quality) vary per case.

## Medication safety

Patient states are derived from data, not hand-typed:

- age bands
- pregnancy and lactation
- eGFR computed from creatinine (CKD-EPI 2021)
- potassium
- diuretic use
- dehydrating illness
- ketosis
- condition-specific states (asthma, heart failure, cirrhosis, active VTE, culprit drug on the list)

Rules then fire as:

- **present**: the current medicines trigger the rule. This is mandatory or essential in the ground truth.
- **anticipatory**: only the condition's typical treatment classes would trigger it. This is optional credit, because Rohini does not prescribe.

## Ground truth

Ground truth is assembled from the template plus the variant modifications and the evaluated safety findings. Its criteria carry a level (`mandatory`, `essential_safety`, `optional`), a CQS dimension, a weight and a critical-failure flag.

## Partitioning

Partitions are assigned per family, by hashing the template ID (sha256): development 35%, regression 15%, validation 15%, blind 20%, challenge 15%. All variants of a family stay together, so near-duplicates cannot leak across partitions. The external-validation partition is reserved and empty.

## Extending

1. Add a `C(...)` template to a `tools/kb/cond_*.py` file, or a new file imported in `engine.py`.
2. Run `python3 tools/build.py && python3 tools/validate.py && python3 tools/report.py && python3 tools/release.py`.
3. New cases receive new stable IDs. Existing IDs never change.
4. Record the change in `07_GOVERNANCE/dataset_version_registry.csv`.
5. Bump `VERSION` in `engine.py` for a release.

A failure found in a Rohini run follows the same path: register it in `08_COVERAGE/coverage_gap_register.csv`, author the template or variant, then build, validate and review.
