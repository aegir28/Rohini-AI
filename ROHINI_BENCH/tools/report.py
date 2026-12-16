#!/usr/bin/env python3
"""Generate 10_RELEASES/FINAL_REPORT.md from the built statistics (no hand-typed numbers)."""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def tbl(d, h=("Value", "Cases"), top=None):
    items = sorted(d.items(), key=lambda kv: -kv[1])[:top] if top else sorted(d.items(), key=lambda kv: -kv[1])
    return "\n".join([f"| {h[0]} | {h[1]} |", "|---|---:|"] + [f"| {k} | {v} |" for k, v in items])

def main():
    s = json.loads((ROOT / "10_RELEASES/dataset_statistics.json").read_text())
    cov = json.loads((ROOT / "08_COVERAGE/coverage_matrix.json").read_text())
    val = (ROOT / "10_RELEASES/validation_report.md").read_text()
    result = "PASS" if "**Result: PASS**" in val else "FAIL"
    gaps = list(csv.DictReader((ROOT / "08_COVERAGE/coverage_gap_register.csv").open()))
    rev = list(csv.DictReader((ROOT / "07_GOVERNANCE/clinical_review_register.csv").open()))
    q = json.loads((ROOT / "08_COVERAGE/expansion_queue.json").read_text())["queue"]
    spec = cov["dimensions"]["specialty"]
    L = [
        "# Rohini Bench v" + s["version"] + " - release report", "",
        "> **Status: engineering release with DRAFT ground truth.** Every scenario is synthetic and AI-drafted. No clinician has reviewed any record, "
        "so no record is CLINICALLY_APPROVED and no score on this benchmark may be presented as medical accuracy.", "",
        "## 1-2. Size", "",
        f"| Measure | Count |", "|---|---:|",
        f"| Distinct clinical scenarios (`ROH-CLIN-*`) | {s['distinct_clinical_scenarios']} |",
        f"| Evaluation tasks (`ROH-TASK-*`) | {s['evaluation_tasks']} |",
        f"| Condition templates (scenario families) | {s['condition_templates']} |",
        f"| Synthetic documents / assets | {s['documents']} / {s['synthetic_assets']} |",
        f"| Laboratory results / imaging & diagnostic reports | {s['lab_results']} / {s['imaging_reports']} |",
        f"| Ground-truth records / rubric criteria | {s['ground_truth_records']} / {s['rubric_criteria']} |",
        f"| Medication-safety rules | {s['safety_rules']} |", "",
        "How 'distinct' is defined: a scenario is one (condition template, variant) pair with its own demographics, history, documents and reference answer. "
        "Variants of one template share a clinical core (they are a *family*, kept in one partition). Families, not scenarios, are the honest count of distinct clinical problems: "
        f"**{s['scenario_families']}**.", "",
        "## 3. Specialty distribution", "", "| Specialty | Cases | Families | Status |", "|---|---:|---:|---|"]
    L += [f"| {k} | {v['cases']} | {v['families']} | {v['status']} |" for k, v in sorted(spec.items(), key=lambda kv: -kv[1]["cases"])]
    L += ["", f"Specialty coverage status: {s['coverage_status_specialty']}. Subspecialty status: {s['coverage_status_subspecialty']}.", "",
          "## 4. Condition distribution", "", f"{s['condition_templates']} condition templates; each yields 3-10 variants. Full per-condition counts: `10_RELEASES/dataset_statistics.json` (`by_condition`). "
          f"Rare-condition scenarios: {s['rare_condition_cases']}.", "", tbl(s["by_disease_category"], ("Disease category", "Cases")), "",
          "## 5. Population coverage", "", tbl(s["by_population"], ("Population", "Cases")), "", tbl(s["pregnancy_context"], ("Pregnancy context", "Cases")), "",
          "## 6. Complexity", "", tbl(s["by_complexity"], ("Complexity", "Cases")), "", tbl(s["by_variant"], ("Variant", "Cases")), "",
          "## 7. Risk and triage", "", tbl(s["by_risk"], ("Risk", "Cases")), "", tbl(s["by_triage"], ("Triage", "Cases")), "",
          "## 8. Modalities", "", tbl(s["by_modality"], ("Modality / panel", "Cases")), "",
          "Imaging, ECG, endoscopy and histology appear as **text reports only**; there are no pixel images in v0.1.", "",
          "## 9. Edge cases", "", tbl(s["edge_cases"], ("Edge-case index (05_EDGE_CASES)", "Cases")), "", tbl(s["by_task_type"], ("Task type", "Tasks")), "",
          f"Medication-safety findings: {s['medication_safety_findings']}.", "",
          "## 10-11. Sources and licensing", "", f"{s['sources']} sources registered, {s['datasets_assessed']} external datasets assessed (none imported).", "",
          tbl(s["source_licence_classes"], ("Licence class", "Sources")), "", tbl(s["source_verification"], ("Bibliographic verification", "Sources")), "",
          "Classes: A permitted; B permitted with conditions; C reference only; D permission required (e.g. ESC and NICE content is cited, never encoded); E rights unclear. "
          "No guideline text is reproduced: cases are independently authored and cite sources by ID.", "",
          "## 12-13. Ground-truth validation and review queue", "", tbl(s["validation_status"], ("Validation status", "Records")), "",
          tbl(dict(Counter(r["priority"] for r in rev)), ("Review priority (P1 = critical risk)", "Records")), "",
          "P1/P2 records need a specialist plus an independent adjudicator; records with medication findings also need a clinical pharmacist "
          "(`07_GOVERNANCE/clinical_review_register.csv`).", "",
          "## 14. Automated validation", "", f"Result: **{result}** - see `10_RELEASES/validation_report.md`.", "",
          "## 15. Remaining gaps", "", f"{len(gaps)} open gaps in `08_COVERAGE/coverage_gap_register.csv`. Highest-importance items:", ""]
    L += [f"- **{g['gap_id']}** ({g['clinical_importance']}): {g['description']}" for g in gaps if g["clinical_importance"] in ("critical",)][:10]
    L += ["", "## 16. Resource consumption", "", "Model token/credit usage is not exposed in this environment and is not estimated. 16 standard web searches were used for source verification. "
          "Generation and validation are deterministic code (seconds), so re-builds cost no model calls. See `11_PROJECT_STATE/RESOURCE_USAGE_LOG.csv`.", "",
          "## 17. Next expansion priorities", ""]
    L += [f"{i['rank']}. {i['why']} -> {i['action']}" for i in q[:12]]
    L += ["", "## Not claimed", "", "- No claim of complete medical coverage.", "- No claim of clinical validity or clinician approval.",
          "- Scores on this set measure consistency with AI-drafted reference answers until clinician review is complete."]
    (ROOT / "10_RELEASES/FINAL_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
