---
id: sevoai-medical-knowledge-index
version: 0.1.0
status: draft            # nothing here is approved for patient use until a clinician signs off (see "Validation")
created: 2026-10-14
language: en
audience: Agent Jenny specialists, Interim Doctor, report builder, auditor (retrieval-augmented)
---

# Agent Jenny Medical Knowledge Base — Index

A structured, cited, **draft** knowledge base that Agent Jenny's 51 specialists and the Interim Doctor can retrieve from
while reviewing a case. It complements (does not replace) what already exists in the repo:

| Already in the repo | What it is | Gap this knowledge base fills |
|---|---|---|
| `registry/specialists/<specialty>/pack.yaml` (52 packs) | ~20 short checklist/pitfall/question lines per specialty, cited by source key | Condition-level detail: presentations, differentials, test caveats, red flags, time course, treatment-response patterns |
| `registry/rulepacks/*.yaml` (10) | Code rules for a few case types (fever in children, chest pain, diabetes, kidney, thyroid, pregnancy, fracture, neuro, derm) | Syndrome-level reasoning for the commonest Indian adult presentations (prolonged fever, cough ≥ 2 weeks, jaundice, breathlessness…) |
| `registry/evidence_library.yaml` | **Synthetic** demo passages (explicitly not real guidance) | Real, source-attributed background passages |
| `registry/lab_ranges.yaml`, `units.yaml`, `medicines.yaml`, `interactions.yaml`, `red_flags.yaml` | Code-level facts | Interpretation caveats, Indian fixed-dose combinations, duplicate-ingredient patterns |
| `registry/sources.yaml` | Trusted source keys (who, icmr, ncdc, ntep, nice, kdigo, gina, gold, ada, rssdi, esc, acc_aha, …) | Reused here: every item cites one or more of these keys |

## Files

| # | File | Contents |
|---|---|---|
| 01 | [01-clinical-reasoning-for-case-review.md](01-clinical-reasoning-for-case-review.md) | How to reason over uploaded records: timelines, treatment response, reconciling documents, certainty levels, bias traps, missing information, report language |
| 02 | [02-symptom-syndromes-india.md](02-symptom-syndromes-india.md) | Syndrome-first approach to the commonest presentations in India, each with red flags, differentials and first tests |
| 03 | [03-infectious-diseases.md](03-infectious-diseases.md) | Tropical/acute fevers, TB, respiratory, GI, UTI, sepsis, HIV/hepatitis, STIs, fungal/parasitic |
| 04 | [04-cardiometabolic-renal.md](04-cardiometabolic-renal.md) | Hypertension, ACS, heart failure, arrhythmia, VTE, stroke risk, diabetes and complications, thyroid, lipids, CKD/AKI, electrolytes |
| 05 | [05-respiratory-gi-liver-neuro.md](05-respiratory-gi-liver-neuro.md) | Asthma, COPD, ILD, pleural disease; GI bleed, acid disease, pancreatitis, hepatitis, cirrhosis, IBD; stroke, seizures, headache, neuropathy |
| 06 | [06-emergencies-trauma-toxicology-environment.md](06-emergencies-trauma-toxicology-environment.md) | Triage, sepsis, shock, anaphylaxis, trauma/RTA, head and spine injury, fractures, burns, poisoning (incl. Indian toxidromes), snakebite, heat illness, drowning, electrical injury |
| 07 | [07-women-children-mental-health-other-systems.md](07-women-children-mental-health-other-systems.md) | Pregnancy and obstetric emergencies, gynaecology, neonates and children, mental health, haematology, oncology red flags, rheumatology/MSK, skin, eye, ENT, dental, geriatrics, palliative care |
| 08 | [08-medication-safety-india.md](08-medication-safety-india.md) | High-risk medicines, Indian fixed-dose combinations, duplicate ingredients, interactions, antibiotic stewardship, adverse reactions, special populations |
| 09 | [09-labs-vitals-imaging-interpretation.md](09-labs-vitals-imaging-interpretation.md) | Vital-sign thresholds, early-warning scores, lab interpretation caveats (units, timing, pre-analytic errors), imaging report language |
| 10 | [10-accuracy-and-evaluation.md](10-accuracy-and-evaluation.md) | What "95–99% accuracy" can mean per task, metrics, critical-error weighting, benchmarks, data governance, validation plan |
| 11 | [11-sources.md](11-sources.md) | Source list with publisher, document, version/year, and confidence notes |

## Entry format (machine-retrievable)

Every condition entry in files 03–07 uses the same block so the chunker can split on `### ` headings and keep each
entry self-contained (one entry ≈ one retrieval chunk, 150–450 words):

```
### <ID> · <Standard name>
- **Also called:** synonyms, abbreviations, common Indian/Hinglish terms · **ICD-10:** code (ICD-11 to be mapped)
- **What it is:** one-line definition / mechanism
- **Who / risk:** risk factors, populations, India relevance
- **Presents with:** typical → atypical
- **Course / severity:** stages, timing, expected response to treatment
- **Mimics (differentials):** …
- **Tests & caveats:** first tests; timing; false negatives / positives
- **Red flags:** findings that need urgent care
- **Treatment principles:** high level only (Agent Jenny never advises starting/stopping medicines)
- **Report hooks:** what Agent Jenny should check, flag or ask the doctor
- **Evidence:** [source keys] · strength: established | guideline-consensus | emerging | uncertain
```

IDs are stable (`INF-TB-PULM`, `CVS-ACS`, …) so rule packs, the auditor and specialists can cite them, e.g.
`kb:INF-TB-PULM#red_flags`.

## Rules for using this knowledge (non-negotiable)

1. **Background, not a diagnosis.** Entries describe conditions in general. A patient's facts come only from the Fact Ledger.
2. **Cite or drop.** A specialist finding that relies on this file cites the entry ID; the Interim Doctor drops uncited knowledge claims.
3. **Never advise treatment changes.** Treatment principles exist so Agent Jenny can spot *questions to ask* (e.g. an antibiotic course that ended without improvement), never to tell a person what to take.
4. **India first, international second.** Where Indian programme guidance exists (NTEP, NCVBDC/NCDC, ICMR STWs, IAP, RSSDI, ISH), it is listed first; international guidance (WHO, NICE, KDIGO, GINA, GOLD, ESC, ADA) next.
5. **Draft until approved.** All entries are `status: draft`. Strong wording in reports is allowed only for entries approved by a clinician of that specialty in `/admin/clinical-review`.

## How to integrate with the existing retrieval (RAG) pipeline

Current path: `registry/evidence_library.yaml` → `app/evidence/library.py` (`load_library`) → embeddings →
`reference_chunks` (pgvector, `upsert_reference_chunk`) → `search_reference_chunks` → specialists cite `source_id#chunk`.

Recommended steps (small, reversible):
1. Add a loader `app/evidence/markdown_kb.py` that parses these files: front-matter → library version; each `### ID · Name` block → one source (`id = kb:<ID>`, `title = name`, `section = file`), each bullet → one passage. Keep `publisher` = the cited source keys, `licence = sevoai-authored-summary`, `status = draft`.
2. Merge it with `evidence_library.yaml` in `load_library(packs=True)`; keep the synthetic library only for tests.
3. Tag chunks with `specialties` (from the file's section headings) so each of the 51 specialists retrieves within its scope first, then general.
4. Re-embed on version change; record `library_version` in every run's trace.
5. Add a test that every entry has ≥ 1 valid source key from `registry/sources.yaml` and no forbidden directive wording ("start", "stop", "increase dose" addressed to the patient).
6. Feed `Report hooks` lines into `registry/clinical_rules.yaml` (see the accuracy plan `sevoai-accuracy-all-cases.md`, Phase 4) as reviewed, testable rules.

## Coverage map and known gaps

- **Covered (summary level):** the conditions and syndromes that make up most real uploads in Indian outpatient and emergency practice, plus emergencies whose miss would be dangerous.
- **Not covered in detail (gaps):** rare/orphan and genetic diseases (only the recognition pattern "consider rare disease when…" is given; Orphanet is the reference), detailed oncology staging, paediatric dosing, ICU management, dental/oral pathology detail, transplant medicine, detailed radiology pattern libraries, ICD-11 codes (to be mapped from the WHO ICD-11 browser, not guessed).
- **Needs verification before approval:** every guideline version/year marked `verify` in `11-sources.md`; all numeric thresholds against the current edition of the cited guideline.

## Validation needed before relying on it for patients

1. Specialty-wise clinician review of each entry (approve / edit / reject) in `/admin/clinical-review`.
2. Source check: each cited guideline opened, edition confirmed, thresholds matched.
3. Retrieval tests: for each gold case, the expected entries are retrieved in the top results for the relevant specialists.
4. Outcome tests: gold set + live sample scored per `10-accuracy-and-evaluation.md`; no increase in critical errors.
5. Re-review cycle: at least yearly, and whenever a cited guideline is updated.

## Integration status (done; everything still `draft`)

Steps 1-5 above are implemented; step 6 (rule hooks) is not.

| Step | Where |
|---|---|
| 1 Loader | `backend/app/evidence/markdown_kb.py`: files 01-09, each `### ID · Name` block = one source `kb.<id>` (for example `kb.inf-dengue`), each bullet / paragraph / table row = one passage (cited as `kb.inf-dengue#7`), `licence = sevoai-authored-summary`, publisher text says "draft, pending doctor review" and lists the cited source keys |
| 2 Merge | `load_library(packs=True)` adds them to the specialist packs and the synthetic library; library version gets `+kb<version>` (recorded on every run's `reference_evidence` artifact); the pgvector sync embeds new/changed chunks at the next start (idempotent) |
| 3 Scopes | the entry-ID prefix is the scope (`INF` -> `kb_inf`); `registry/kb_scopes.yaml` lists which scopes each of the 51 specialists (and the Interim Doctor) searches first |
| 4 Per-run | `evidence_retrieval` also searches each specialist's scopes with the case's own wording and stores the 3 best passages per specialist (`specialist_references`); they appear only in that specialist's prompt, after the shared case text (prompt-cache friendly), can be cited as `external_evidence`, and are verified like any reference (always "background", never "supported") |
| 5 Tests | `tests/unit/test_medical_kb.py` (every entry has passages and valid source keys, unique ids, draft, no directive wording to the person, every specialist has existing scopes, a specialist finds its own area) and `tests/unit/test_medical_kb_in_review.py` (the pipeline) |
| Sources | the 155 keys this knowledge base cites that were not yet in `registry/sources.yaml` were added from `11-sources.md` by `backend/scripts/sync_kb_sources.py` (rerun it after adding entries) |
| Deploy | the backend image now copies `knowledge/` (`COPY knowledge /knowledge`) |

Not done: step 6 (turning `Report hooks` into reviewed `clinical_rules.yaml` rules), clinician review of entries in
`/admin/clinical-review` (they stay `draft`), the Interim Doctor does not search per-run (it keeps its own pack).
