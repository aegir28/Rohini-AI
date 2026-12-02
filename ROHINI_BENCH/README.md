# Rohini Bench

Rohini Bench is the clinical ground-truth and evaluation set for Rohini AI. It measures whether Rohini:

- understands a person's medical situation
- recognises danger
- handles medicines safely
- copes with missing, conflicting or adversarial records
- executes its agent graph reliably

> **v0.1.0 status: DRAFT ground truth.** Every record is synthetic and AI-drafted, and no clinician has reviewed any of it. Scores measure agreement with an unreviewed reference, **not medical accuracy**. Never present them as clinical validation. Read `09_DOCUMENTATION/dataset_limitations.md` first.

The current counts, distributions, gaps and validation result are in [`10_RELEASES/FINAL_REPORT.md`](10_RELEASES/FINAL_REPORT.md). That file is generated from the data, so its numbers stay current.

## Layout

| Folder | Contents |
|---|---|
| `01_TAXONOMY/` | Specialties (50) with subspecialties, condition templates, symptoms (en/hi/Hinglish), tasks and controlled vocabularies |
| `02_CORE_DATASET/` | Cases, patient contexts, original narratives and normalised inputs, tasks |
| `03_MEDICAL_EVIDENCE/` | Documents, laboratory results, imaging/diagnostic reports, prescriptions with safety findings, longitudinal timelines, evidence index |
| `04_GROUND_TRUTH/` | Reference answers with rubrics (non-blind partitions), alternatives, differentials, safety-rule library, source links |
| `05_EDGE_CASES/` | Indexes: emergency, rare, medication safety, multimorbidity, incomplete, conflicting, adversarial |
| `06_AGENTIC_BENCHMARK/` | Per-case agent constraints, event and run schemas, failure taxonomy, scoring methodology (CQS / AES / RBI and safety gates) |
| `07_GOVERNANCE/` | Source registry, licensing register, clinician-review queue, versions, partition registry |
| `08_COVERAGE/` | Coverage matrix, gap register, summary, expansion queue |
| `09_DOCUMENTATION/` | Preflight, data dictionary, generation and benchmark methodology, validation protocol, privacy/licensing, limitations |
| `10_RELEASES/` | Final report, statistics, validation report, manifest with hashes |
| `11_PROJECT_STATE/` | Manifest, progress, batch and resource logs, stable ID registry, validation error log |
| `12_SYNTHETIC_ASSETS/documents/` | Original synthetic document renderings (`ROH-ASSET-*.txt`), linked from `medical_document_cases.jsonl` |
| `_restricted_blind/` | **Blind-partition answers. Move to access-controlled storage before Rohini agents can read this repo.** |
| `13_RUNS/` | Live runs of Rohini on the benchmark: outputs, judgements, per-case/per-task results, report |
| `tools/` | Knowledge base (`kb/`), generator, validator, release and report scripts, JSON Schemas |

## Rebuild and check

```bash
python3 ROHINI_BENCH/tools/build.py
```

```bash
python3 ROHINI_BENCH/tools/validate.py
```

```bash
python3 ROHINI_BENCH/tools/report.py && python3 ROHINI_BENCH/tools/release.py
```

The build is deterministic. Case IDs are stable through `11_PROJECT_STATE/id_registry.json`. The validator needs the `jsonschema` package.

## Run it against Rohini

```bash
ROHINI_BENCH/tools/run_rohini.sh --n 30 --run-id MY-RUN
```

```bash
ROHINI_BENCH/tools/score_run.sh MY-RUN
```

This runs Rohini's real pipeline under hard budget caps, then grades it. Results go to `13_RUNS/<run>/REPORT.md`. See `09_DOCUMENTATION/running_against_rohini.md`.

## Free checks of Rohini's code (no model calls)

```bash
backend/.venv/bin/python ROHINI_BENCH/tools/audit.py
```

This tests Rohini's emergency red-flag detector and lab reader on every benchmark case, and audits the benchmark itself. It writes `08_COVERAGE/quality_audit.json`. The fix list is in `10_RELEASES/ROHINI_IMPROVEMENT_PLAN.md`.

## Expand

Add a condition template in `tools/kb/cond_*.py`, then rebuild and validate. See `09_DOCUMENTATION/generation_methodology.md`.
