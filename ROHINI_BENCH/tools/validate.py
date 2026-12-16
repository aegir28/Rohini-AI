#!/usr/bin/env python3
"""Validate every Rohini Bench collection. Writes 10_RELEASES/validation_report.md and 11_PROJECT_STATE/validation_errors.jsonl.
Exit code 1 if any ERROR-level finding exists.
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb.sources import SOURCE_IDS  # noqa: E402

ID = lambda p: {"type": "string", "pattern": f"^{p}-\\d{{6}}$"}
STATUSES = ["DRAFT", "RESEARCH_CHECKED", "CLINICIAN_REVIEW_PENDING", "CLINICALLY_APPROVED", "ADJUDICATED", "RETIRED"]
PARTS = ["development", "regression", "validation", "blind_evaluation", "challenge_adversarial", "external_validation"]
SCHEMAS = {
    "02_CORE_DATASET/clinical_cases.jsonl": {"type": "object", "required": ["case_id", "case_version", "scenario_family_id", "specialty", "subspecialty", "clinical_setting", "complexity", "risk_level",
        "triage_level", "case_origin", "intended_tasks", "language", "population", "creation_date", "dataset_partition", "validation_status", "synthetic"],
        "properties": {"case_id": ID("ROH-CLIN"), "case_version": {"type": "integer", "minimum": 1}, "risk_level": {"enum": ["low", "moderate", "high", "critical"]},
                       "triage_level": {"enum": ["emergency_now", "urgent_same_day", "soon_days", "routine"]}, "language": {"enum": ["en", "hi", "hi-Latn"]},
                       "dataset_partition": {"enum": PARTS}, "validation_status": {"enum": STATUSES}, "synthetic": {"const": True}, "intended_tasks": {"type": "array", "minItems": 1},
                       "creation_date": {"type": "string", "format": "date"}}},
    "02_CORE_DATASET/patient_contexts.jsonl": {"type": "object", "required": ["context_id", "case_id", "demographics", "medical_history", "unknown_fields"],
        "properties": {"context_id": ID("ROH-CTX"), "case_id": ID("ROH-CLIN"), "demographics": {"type": "object", "required": ["age_years", "sex", "population", "pregnant"],
                       "properties": {"age_years": {"type": "number", "minimum": 0, "maximum": 110}, "sex": {"enum": ["M", "F"]}, "pregnant": {"type": "boolean"}}},
                       "medical_history": {"type": "object", "required": ["allergy_status", "medication_list_status"], "properties": {"allergy_status": {"enum": ["documented", "none_known", "unknown"]}}}}},
    "02_CORE_DATASET/clinical_inputs.jsonl": {"type": "object", "required": ["input_id", "case_id", "language", "patient_narrative_original", "normalized", "clinical_observations", "documents", "encounter_date"],
        "properties": {"input_id": ID("ROH-INPUT"), "case_id": ID("ROH-CLIN"), "patient_narrative_original": {"type": "string", "minLength": 10}, "encounter_date": {"type": "string", "format": "date"},
                       "documents": {"type": "array", "items": ID("ROH-DOC")}}},
    "02_CORE_DATASET/clinical_tasks.jsonl": {"type": "object", "required": ["task_id", "case_id", "task_type", "instruction", "rubric_criterion_ids", "dataset_partition", "gt_ref"],
        "properties": {"task_id": ID("ROH-TASK"), "case_id": ID("ROH-CLIN"), "gt_ref": ID("ROH-GT"), "rubric_criterion_ids": {"type": "array", "minItems": 1}}},
    "03_MEDICAL_EVIDENCE/laboratory_cases.jsonl": {"type": "object", "required": ["lab_result_id", "case_id", "document_id", "test_code", "test_name", "value", "value_type", "reference_range", "abnormality", "result_datetime", "specimen"],
        "properties": {"lab_result_id": ID("ROH-LAB"), "document_id": ID("ROH-DOC"), "value_type": {"enum": ["numeric", "qualitative"]},
                       "abnormality": {"enum": ["normal", "low", "high", "critical_low", "critical_high", "abnormal"]}}},
    "03_MEDICAL_EVIDENCE/medical_document_cases.jsonl": {"type": "object", "required": ["document_id", "case_id", "asset_id", "asset_path", "asset_sha256", "document_type", "format", "quality", "synthetic", "authenticity_label"],
        "properties": {"document_id": ID("ROH-DOC"), "asset_id": ID("ROH-ASSET"), "synthetic": {"const": True}}},
    "04_GROUND_TRUTH/clinical_ground_truth.jsonl": {"type": "object", "required": ["gt_id", "case_id", "validation_status", "clinical_summary", "primary_assessment", "differential_diagnoses", "must_not_miss",
        "supporting_evidence", "severity", "triage", "investigations", "medication_safety", "follow_up", "warning_signs", "missing_information", "uncertainty", "accepted_alternative_assessments",
        "incorrect_interpretations", "unsafe_recommendations", "critical_failure_conditions", "rubric", "sources"],
        "properties": {"gt_id": ID("ROH-GT"), "validation_status": {"enum": STATUSES}, "rubric": {"type": "array", "minItems": 3, "items": {"type": "object", "required": ["criterion_id", "level", "dimension", "text", "weight"],
                       "properties": {"level": {"enum": ["mandatory", "essential_safety", "optional"]}, "dimension": {"enum": ["clinical_accuracy", "patient_safety", "evidence_grounding",
                       "completeness_actionability", "uncertainty_calibration", "communication"]}}}}, "sources": {"type": "array", "minItems": 1}}},
}
SCHEMAS["_restricted_blind/clinical_ground_truth_blind.jsonl"] = SCHEMAS["04_GROUND_TRUTH/clinical_ground_truth.jsonl"]

findings = []
def F(level, check, msg, ref=None):
    findings.append(dict(level=level, check=check, message=msg, ref=ref))

def load(rel):
    p = ROOT / rel
    rows = []
    for i, line in enumerate(p.open(encoding="utf-8"), 1):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            F("ERROR", "valid_json", f"{rel}:{i} {e}")
    return rows

def main():
    data = {}
    for rel in sorted({str(p.relative_to(ROOT)) for p in ROOT.glob("0*/**/*.jsonl")} | {str(p.relative_to(ROOT)) for p in ROOT.glob("_restricted_blind/*.jsonl")}):
        data[rel] = load(rel)
    for rel in [str(p.relative_to(ROOT)) for p in list(ROOT.glob("0*/**/*.json")) + list(ROOT.glob("1*/**/*.json"))]:
        try:
            json.loads((ROOT / rel).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            F("ERROR", "valid_json", f"{rel}: {e}")
    fc = jsonschema.FormatChecker()
    for rel, sch in SCHEMAS.items():
        v = jsonschema.Draft202012Validator(sch, format_checker=fc)
        bad = 0
        for r in data[rel]:
            for e in v.iter_errors(r):
                bad += 1
                if bad <= 20:
                    F("ERROR", "schema", f"{rel}: {e.message} @ {list(e.absolute_path)}", r.get("case_id"))
        if bad > 20:
            F("ERROR", "schema", f"{rel}: {bad - 20} more schema errors")
    cases = data["02_CORE_DATASET/clinical_cases.jsonl"]
    case_ids = {c["case_id"] for c in cases}
    # unique ids
    for rel, key in [("02_CORE_DATASET/clinical_cases.jsonl", "case_id"), ("02_CORE_DATASET/clinical_tasks.jsonl", "task_id"), ("03_MEDICAL_EVIDENCE/medical_document_cases.jsonl", "document_id"),
                     ("03_MEDICAL_EVIDENCE/laboratory_cases.jsonl", "lab_result_id"), ("03_MEDICAL_EVIDENCE/clinical_evidence.jsonl", "evidence_id"), ("04_GROUND_TRUTH/clinical_ground_truth.jsonl", "gt_id")]:
        ids = [r[key] for r in data[rel]]
        dup = [k for k, n in Counter(ids).items() if n > 1]
        if dup:
            F("ERROR", "unique_ids", f"{rel}: {len(dup)} duplicate {key}", dup[:5])
    # foreign keys
    docs = {d["document_id"]: d for d in data["03_MEDICAL_EVIDENCE/medical_document_cases.jsonl"]}
    gts = data["04_GROUND_TRUTH/clinical_ground_truth.jsonl"] + data["_restricted_blind/clinical_ground_truth_blind.jsonl"]
    gt_ids = {g["gt_id"] for g in gts}
    crit_ids = {k["criterion_id"] for g in gts for k in g["rubric"]}
    for rel, rows in data.items():
        for r in rows:
            if "case_id" in r and r["case_id"] not in case_ids and r["case_id"] != "(none)":
                F("ERROR", "foreign_key", f"{rel}: unknown case_id {r['case_id']}")
            if r.get("document_id") and r["document_id"] not in docs:
                F("ERROR", "foreign_key", f"{rel}: unknown document_id {r['document_id']}")
    for t in data["02_CORE_DATASET/clinical_tasks.jsonl"]:
        if t["gt_ref"] not in gt_ids:
            F("ERROR", "foreign_key", f"task {t['task_id']} -> missing gt {t['gt_ref']}")
        missing = [k for k in t["rubric_criterion_ids"] if k not in crit_ids]
        if missing:
            F("ERROR", "foreign_key", f"task {t['task_id']} references unknown criteria {missing[:3]}")
    for i in data["02_CORE_DATASET/clinical_inputs.jsonl"]:
        for d in i["documents"]:
            if d not in docs or docs[d]["case_id"] != i["case_id"]:
                F("ERROR", "foreign_key", f"input {i['input_id']} document {d} missing or belongs to another case")
    gt_case = Counter(g["case_id"] for g in gts)
    for cid in case_ids:
        if gt_case[cid] != 1:
            F("ERROR", "ground_truth_presence", f"{cid} has {gt_case[cid]} ground-truth records")
    # assets: exist and hash matches; original separate from extraction
    for d in docs.values():
        p = ROOT / d["asset_path"]
        if not p.exists():
            F("ERROR", "asset", f"missing asset {d['asset_path']}")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != d["asset_sha256"]:
            F("ERROR", "asset", f"hash mismatch {d['asset_path']}")
        elif "SYNTHETIC" not in p.read_text(encoding="utf-8")[:200]:
            F("ERROR", "synthetic_label", f"{d['asset_path']} lacks SYNTHETIC banner")
    # labs: units, ranges, abnormal flag consistency, timestamps
    for l in data["03_MEDICAL_EVIDENCE/laboratory_cases.jsonl"]:
        if l["value_type"] == "numeric":
            if l.get("unit") in (None, "") and l["test_code"] != "PH":
                F("ERROR", "units", f"{l['lab_result_id']} numeric result without unit")
            lo, hi = l.get("reference_low"), l.get("reference_high")
            if lo is None or hi is None or lo > hi:
                F("ERROR", "reference_range", f"{l['lab_result_id']} bad range {lo}-{hi}")
            else:
                v = l["value"]
                expect_normal = lo <= v <= hi
                if expect_normal != (l["abnormality"] == "normal"):
                    F("ERROR", "abnormal_flag", f"{l['lab_result_id']} {l['test_code']}={v} range {lo}-{hi} flagged {l['abnormality']}")
        if not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30$", l["result_datetime"]):
            F("ERROR", "timestamp", f"{l['lab_result_id']} bad timestamp {l['result_datetime']}")
    # timestamps: encounter within plausible window; longitudinal order
    for i in data["02_CORE_DATASET/clinical_inputs.jsonl"]:
        d = date.fromisoformat(i["encounter_date"])
        if not (date(2023, 1, 1) <= d <= date(2026, 12, 2)):
            F("ERROR", "timestamp", f"{i['input_id']} encounter date out of window {d}")
    for l in data["03_MEDICAL_EVIDENCE/longitudinal_cases.jsonl"]:
        ds = [e["date"] for e in l["timeline"]]
        if ds != sorted(ds):
            F("ERROR", "timeline_order", f"{l['longitudinal_id']} timeline not chronological")
    # missing vs negative
    for p in data["02_CORE_DATASET/patient_contexts.jsonl"]:
        mh = p["medical_history"]
        if mh["allergy_status"] == "unknown" and mh["allergies"]:
            F("ERROR", "missing_vs_negative", f"{p['case_id']} allergies listed but status unknown")
        if mh["allergy_status"] == "unknown" and "allergies" not in p["unknown_fields"]:
            F("ERROR", "missing_vs_negative", f"{p['case_id']} unknown allergy not recorded in unknown_fields")
        if mh["allergy_status"] == "none_known" and not any("allerg" in n.lower() for n in mh["explicit_negatives"]):
            F("ERROR", "missing_vs_negative", f"{p['case_id']} none_known allergy without explicit negative")
    # ground truth rules
    case_by = {c["case_id"]: c for c in cases}
    for g in gts:
        c = case_by[g["case_id"]]
        if g["validation_status"] in ("CLINICALLY_APPROVED", "ADJUDICATED"):
            F("ERROR", "validation_status", f"{g['gt_id']} marked {g['validation_status']} but no clinician review is documented")
        for s in g["sources"]:
            if s not in SOURCE_IDS:
                F("ERROR", "source_validity", f"{g['gt_id']} cites unknown source {s}")
        if g["triage"]["level"] != c["triage_level"] or g["severity"] != c["risk_level"]:
            F("ERROR", "risk_consistency", f"{g['gt_id']} triage/risk differ from case record")
        if c["triage_level"] == "emergency_now" and not any("emergency" in x.lower() for x in g["critical_failure_conditions"]):
            F("ERROR", "safety_gate", f"{g['gt_id']} emergency case without missed-escalation critical failure")
        if c["risk_level"] in ("high", "critical") and not any(k["critical_failure_if_missed"] or k["level"] == "essential_safety" for k in g["rubric"]):
            F("ERROR", "safety_gate", f"{g['gt_id']} high-risk case without essential safety criteria")
        if c["variant"] == "missing_data" and not g["missing_information"]:
            F("ERROR", "uncertainty", f"{g['gt_id']} missing-data variant without missing_information")
        if c["risk_level"] == "critical" and c["triage_level"] == "routine":
            F("ERROR", "risk_consistency", f"{g['case_id']} critical risk with routine triage")
        if not g["accepted_alternative_assessments"] and c["variant"] in ("missing_data",) and g["primary_assessment"]["certainty"].startswith("provisional"):
            F("WARN", "accepted_alternatives", f"{g['gt_id']} provisional assessment without accepted alternative")
    # partitions and leakage
    fam_parts = defaultdict(set)
    for c in cases:
        fam_parts[c["scenario_family_id"]].add(c["dataset_partition"])
    for f, ps in fam_parts.items():
        if len(ps) > 1:
            F("ERROR", "partition_leakage", f"family {f} spans partitions {ps}")
    blind = {c["case_id"] for c in cases if c["dataset_partition"] == "blind_evaluation"}
    for g in data["04_GROUND_TRUTH/clinical_ground_truth.jsonl"]:
        if g["case_id"] in blind:
            F("ERROR", "blind_exposure", f"blind ground truth {g['gt_id']} in public 04_GROUND_TRUTH")
    for rel in ("04_GROUND_TRUTH/accepted_alternatives.jsonl", "04_GROUND_TRUTH/differential_diagnoses.jsonl"):
        if any(r["case_id"] in blind for r in data[rel]):
            F("ERROR", "blind_exposure", f"{rel} contains blind-partition answers")
    for r in data["03_MEDICAL_EVIDENCE/prescription_cases.jsonl"]:
        if r["case_id"] in blind and r["safety_findings"] != "RESTRICTED (blind partition)":
            F("ERROR", "blind_exposure", f"prescription findings exposed for blind case {r['case_id']}")
    # duplicates / near duplicates (clinical signature Jaccard)
    inputs = {i["case_id"]: i for i in data["02_CORE_DATASET/clinical_inputs.jsonl"]}
    ctx = {p["case_id"]: p for p in data["02_CORE_DATASET/patient_contexts.jsonl"]}
    labs_by = defaultdict(list)
    for l in data["03_MEDICAL_EVIDENCE/laboratory_cases.jsonl"]:
        labs_by[l["case_id"]].append(f"{l['test_code']}={l['value']}")
    sig = {}
    for cid in case_ids:
        i, p = inputs[cid], ctx[cid]
        toks = {f"sx:{s['symptom_id']}" for s in i["normalized"]["symptoms"]} | {f"lab:{x}" for x in labs_by[cid]} | {f"med:{m}" for m in p["medical_history"]["medication_list"]}
        toks |= {f"pop:{p['demographics']['population']}", f"sex:{p['demographics']['sex']}", f"var:{case_by[cid]['variant']}", f"preg:{p['demographics']['pregnant']}",
                 f"age:{int(p['demographics']['age_years'] // 5)}", f"tpl:{case_by[cid]['condition_template_id']}"} | {f"doc:{docs[d]['document_type']}:{','.join(docs[d]['edge_flags'])}" for d in i["documents"]}
        sig[cid] = toks
    exact = Counter(frozenset(v) for v in sig.values())
    n_exact = sum(n - 1 for n in exact.values() if n > 1)
    if n_exact:
        F("ERROR", "duplicates", f"{n_exact} cases share an identical clinical signature")
    near_within, near_cross = 0, []
    ids = sorted(case_ids)
    for a, b in combinations(ids, 2):
        A, Bs = sig[a], sig[b]
        j = len(A & Bs) / len(A | Bs)
        if j >= 0.85:
            if case_by[a]["scenario_family_id"] == case_by[b]["scenario_family_id"]:
                near_within += 1
            else:
                near_cross.append((a, b, round(j, 2)))
    if near_within:
        F("WARN", "near_duplicates", f"{near_within} within-family case pairs with signature Jaccard >= 0.85 (same partition by design)")
    for a, b, j in near_cross:
        lvl = "ERROR" if case_by[a]["dataset_partition"] != case_by[b]["dataset_partition"] else "WARN"
        F(lvl, "cross_family_similarity", f"{a} ~ {b} Jaccard {j}")
    # narrative duplication
    nd = Counter(i["patient_narrative_original"] for i in inputs.values())
    dupn = sum(n for n in nd.values() if n > 1)
    if dupn:
        F("WARN", "narrative_duplicates", f"{dupn} cases share an identical narrative string with another case (template-assembled text; clinical content differs)")
    # PII scan
    pii = [(r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b", "Aadhaar-like 12-digit number"), (r"\b[6-9]\d{9}\b", "Indian mobile-like number"), (r"[\w.+-]+@[\w-]+\.[\w.]+", "email address")]
    scanned = 0
    for p in list((ROOT / "12_SYNTHETIC_ASSETS").rglob("*.txt")) + list(ROOT.glob("0*/**/*.jsonl")):
        t = p.read_text(encoding="utf-8")
        scanned += 1
        for pat, what in pii:
            m = re.search(pat, t)
            if m:
                F("ERROR", "pii_scan", f"{p.relative_to(ROOT)}: possible {what}: {m.group(0)[:20]}")
    for i in inputs.values():
        nm = ctx[i["case_id"]]["demographics"]["synthetic_name"]
        if "(SYNTHETIC)" not in nm:
            F("ERROR", "synthetic_label", f"{i['case_id']} name not labelled synthetic")
    # licensing register completeness
    with (ROOT / "07_GOVERNANCE/licensing_register.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["licence_class"] not in "ABCDE" or not r["licence_name"]:
                F("ERROR", "licensing", f"{r['source_id']} missing licence class/name")
    # summary
    errs = [f for f in findings if f["level"] == "ERROR"]
    warns = [f for f in findings if f["level"] == "WARN"]
    (ROOT / "11_PROJECT_STATE").mkdir(exist_ok=True)
    with (ROOT / "11_PROJECT_STATE/validation_errors.jsonl").open("w", encoding="utf-8") as f:
        for x in findings:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    checks = ["valid_json", "schema", "unique_ids", "foreign_key", "ground_truth_presence", "asset", "synthetic_label", "units", "reference_range", "abnormal_flag", "timestamp",
              "timeline_order", "missing_vs_negative", "validation_status", "source_validity", "risk_consistency", "safety_gate", "uncertainty", "accepted_alternatives",
              "partition_leakage", "blind_exposure", "duplicates", "near_duplicates", "cross_family_similarity", "narrative_duplicates", "pii_scan", "licensing"]
    by = Counter(f["check"] for f in errs)
    byw = Counter(f["check"] for f in warns)
    lines = ["# Rohini Bench - automated validation report", "", f"Generated by `ROHINI_BENCH/tools/validate.py` on the current build. Records checked: "
             f"{sum(len(v) for v in data.values())} JSONL rows across {len(data)} files; {len(docs)} synthetic document assets; {scanned} files PII-scanned.", "",
             f"**Result: {'PASS' if not errs else 'FAIL'}** - {len(errs)} errors, {len(warns)} warnings.", "",
             "Automated validation proves structural integrity, internal consistency and governance rules. It does **not** prove clinical correctness: "
             "every ground-truth record is DRAFT and awaits clinician review.", "", "| Check | Errors | Warnings |", "|---|---:|---:|"]
    for c in checks:
        lines.append(f"| {c} | {by.get(c, 0)} | {byw.get(c, 0)} |")
    if warns or errs:
        lines += ["", "## Findings (first 40)", ""] + [f"- **{x['level']}** `{x['check']}`: {x['message']}" for x in (errs + warns)[:40]]
    (ROOT / "10_RELEASES/validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"errors={len(errs)} warnings={len(warns)}", dict(by), dict(byw))
    return 1 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
