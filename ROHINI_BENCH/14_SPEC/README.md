# Rohini Bench v0.2 specification package

Start with **[RESEARCH_REPORT.md](RESEARCH_REPORT.md)**. It covers sections A–J and indexes all 30 deliverables.

| File | What it is |
|---|---|
| `RESEARCH_REPORT.md` | Summary, dataset discovery, recommendations, limitations, architecture, roadmap, open questions |
| `METHODOLOGY.md` | Ground truth, metrics, scoring and safety gates, timing, leakage, synthetic policy, imaging and formats, versioning |
| `SAMPLE_SIZE.md` | Statistical justification for case counts (generated) |
| `TEST_SUITES.jsonl` | 16 test suites, each with example input, expected reference, method and failure conditions |
| `DASHBOARD_SPEC.json` | Dashboard data specification with drill-down |
| `GOVERNANCE_CHECKLIST.md` | Privacy, licensing and independence checklist |
| `research/` | Dataset directory (34 datasets × 24 fields) and matrices (generated) |
| `schema/` | Single-source YAML; generated data dictionary, SQL, JSON Schemas |
| `templates/` | Empty CSV templates for all 32 tables |
| `samples/` | 2 illustrative cases across every table, plus the validator's quality report |

To regenerate and check everything (deterministic, no model calls):

```bash
python3 ROHINI_BENCH/tools/spec/spec_gen.py && python3 ROHINI_BENCH/tools/spec/make_samples.py && python3 ROHINI_BENCH/tools/spec/spec_validate.py && python3 ROHINI_BENCH/tools/spec/sample_size.py && python3 ROHINI_BENCH/tools/spec/test_spec.py
```

Labels: `ILLUSTRATIVE_TEMPLATE` shows the format only; `SYNTHETIC` is generated. Nothing in this package is clinically validated.
