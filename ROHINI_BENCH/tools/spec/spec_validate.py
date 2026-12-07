#!/usr/bin/env python3
"""Data-quality validator for v0.2 relational data (CSV directory). Deterministic; no model calls.

    python3 ROHINI_BENCH/tools/spec/spec_validate.py [data_dir]   (default: 14_SPEC/samples)

Checks: header = schema; required; types; enums; regex; ranges; PK unique; FK exist; dates/timestamps; impossible
values; reference ranges; unit vocabulary; abnormality vs printed range; validation-status evidence (expert_reviewed needs
>=2 blinded annotations, adjudicated needs an adjudication record); 'confirmed' certainty needs review; provenance present;
URLs well-formed; split consistency (case split == patient split; locked_test has no rows in a public data dir); duplicate
patients/cases; near-duplicate complaints; PII patterns. Writes <data_dir>/QUALITY_REPORT.md; exit 1 on any ERROR.
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import yaml

SPEC = Path(__file__).resolve().parents[2] / "14_SPEC"
REF_TABLES = {"reference_diagnoses", "differential_diagnoses", "specialist_reference_findings", "interim_conflict_items", "interim_reference_assessments",
              "treatment_references", "contraindications", "safety_events", "final_reference_reports", "imaging_annotations"}
PII = [(re.compile(r"\b[2-9]\d{3}\s?\d{4}\s?\d{4}\b"), "Aadhaar-like number"), (re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)"), "Indian mobile-like number"),
       (re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}"), "email address")]

def schema():
    raw = yaml.safe_load((SPEC / "schema/benchmark_schema.yaml").read_text())
    rc = raw["record_class_enum"]
    out = {}
    for t, s in raw["tables"].items():
        fs = []
        for line in s["fields"]:
            p = [x.strip() for x in line.split("|")] + [""] * 6
            rule = rc if p[4] == "*rc" else p[4]
            fs.append(dict(name=p[0], type=p[1], req=p[2] == "Y", rule=rule))
        out[t] = dict(pk=s["pk"], fields=fs)
    return out

def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else SPEC / "samples"
    S = schema()
    E, W = [], []
    data = {}
    for t, s in S.items():
        p = d / f"{t}.csv"
        if not p.exists():
            W.append(f"{t}: file missing")
            data[t] = []
            continue
        rows = list(csv.DictReader(p.open(encoding="utf-8")))
        hdr = list(csv.reader(p.open(encoding="utf-8")))[0]
        if hdr != [f["name"] for f in s["fields"]]:
            E.append(f"{t}: header differs from schema")
        data[t] = rows
    for t, s in S.items():
        rows = data[t]
        pks = [r[s["pk"]] for r in rows]
        for k, n in Counter(pks).items():
            if n > 1:
                E.append(f"{t}: duplicate primary key {k}")
        for i, r in enumerate(rows, 2):
            for f in s["fields"]:
                v = (r.get(f["name"]) or "").strip()
                where = f"{t}:{i}:{f['name']}"
                if not v:
                    if f["req"]:
                        E.append(f"{where} required but empty")
                    continue
                ty, rule = f["type"], f["rule"]
                try:
                    if ty == "integer":
                        int(v)
                    elif ty == "number":
                        float(v)
                    elif ty == "boolean" and v not in ("true", "false"):
                        raise ValueError
                    elif ty == "date":
                        date.fromisoformat(v)
                    elif ty == "datetime":
                        datetime.fromisoformat(v)
                    elif ty == "json":
                        json.loads(v)
                    elif ty == "url" and not re.match(r"^(https?|s3|gs|bench-assets)://", v):
                        raise ValueError
                except ValueError:
                    E.append(f"{where} not a valid {ty}: {v[:40]}")
                    continue
                if rule.startswith("enum:") and v not in rule[5:].split(";"):
                    E.append(f"{where} '{v}' not in allowed values")
                if rule.startswith("regex:") and not re.match(rule[6:], v):
                    E.append(f"{where} '{v}' fails pattern {rule[6:]}")
                if rule.startswith("range:"):
                    lo, hi = map(float, rule[6:].split(".."))
                    if not lo <= float(v) <= hi:
                        E.append(f"{where} {v} outside {lo}..{hi}")
                if rule.startswith("fk:"):
                    ft, ff = rule[3:].split(".")
                    if v not in {x[ff] for x in data.get(ft, [])}:
                        E.append(f"{where} broken foreign key -> {ft}.{ff}={v}")
                for rx, what in PII:
                    if ty in ("text", "string") and rx.search(v):
                        E.append(f"{where} possible {what}")
    # cross-table rules
    pat = {p["patient_id"]: p for p in data["patients"]}
    cases = {c["case_id"]: c for c in data["cases"]}
    for c in cases.values():
        if c["patient_id"] in pat and c["split"] != pat[c["patient_id"]]["split_group"]:
            E.append(f"cases:{c['case_id']} split {c['split']} != patient split {pat[c['patient_id']]['split_group']} (patient-level split violated)")
    locked = {c for c, x in cases.items() if x["split"] == "locked_test"}
    if locked and not (d / "SECURE_REFERENCE_STORE").exists():
        for t in REF_TABLES:
            hit = [r for r in data[t] if r.get("case_id") in locked]
            if hit:
                E.append(f"{t}: {len(hit)} reference rows for locked_test cases in a non-secure directory (reference-answer leakage)")
    for l in data["laboratory_results"]:
        try:
            lo, hi, v = l["ref_low"], l["ref_high"], l["value_numeric"]
            if lo and hi and float(lo) > float(hi):
                E.append(f"laboratory_results:{l['lab_result_id']} ref_low > ref_high")
            if lo and hi and v:
                inside = float(lo) <= float(v) <= float(hi)
                if inside != (l["abnormality"] == "normal") and l["abnormality"] not in ("indeterminate",):
                    E.append(f"laboratory_results:{l['lab_result_id']} abnormality '{l['abnormality']}' inconsistent with {v} vs {lo}-{hi}")
            if v and l["value_text"] and l["value_text"] != v and not re.search(r"[A-Za-z]", l["value_text"]):
                W.append(f"laboratory_results:{l['lab_result_id']} printed '{l['value_text']}' differs from parsed {v}")
        except ValueError:
            pass
    ann = defaultdict(list)
    for a in data["annotation_records"]:
        ann[(a["target_table"], a["target_id"])].append(a)
    adj = {(a["target_table"], a["target_id"]) for a in data["adjudication_records"]}
    for t in REF_TABLES | {"cases"}:
        pk = S[t]["pk"]
        for r in data[t]:
            st = r.get("validation_status")
            a = [x for x in ann[(t, r[pk])] if x["blinded_to_other_reviewer"] == "true"]
            if st == "expert_reviewed" and len({x["annotator_id"] for x in a}) < 2:
                E.append(f"{t}:{r[pk]} expert_reviewed without 2 independent blinded annotations")
            if st == "adjudicated" and (t, r[pk]) not in adj:
                E.append(f"{t}:{r[pk]} adjudicated without an adjudication record")
            if r.get("certainty_class") == "confirmed" and st not in ("expert_reviewed", "adjudicated"):
                E.append(f"{t}:{r[pk]} certainty 'confirmed' on an unreviewed record")
    for c in cases.values():
        if c["record_class"] in ("SYNTHETIC", "ILLUSTRATIVE_TEMPLATE") and c["validation_status"] in ("expert_reviewed", "adjudicated"):
            W.append(f"cases:{c['case_id']} synthetic case marked reviewed: report separately from real-world performance")
    for t in REF_TABLES:
        for r in data[t]:
            if r.get("case_id") and r["case_id"] not in cases:
                E.append(f"{t}: orphan reference for unknown case {r['case_id']}")
    tim = data["timing_benchmarks"]
    for r in tim:
        if r["started_at"] and r["ended_at"] and datetime.fromisoformat(r["ended_at"]) < datetime.fromisoformat(r["started_at"]):
            E.append(f"timing_benchmarks:{r['timing_id']} ends before it starts")
    seen = Counter(re.sub(r"\W+", " ", c["presenting_complaint"].lower()).strip() for c in cases.values())
    for k, n in seen.items():
        if n > 1:
            W.append(f"cases: {n} cases share an identical presenting complaint (near-duplicate / leakage risk)")
    prov = {p["provenance_id"] for p in data["dataset_provenance"]}
    for c in cases.values():
        if c["provenance_id"] not in prov:
            E.append(f"cases:{c['case_id']} missing provenance")
    status = "PASS" if not E else "FAIL"
    rep = [f"# Data quality report ({d.name})", "", f"**{status}**: {len(E)} errors, {len(W)} warnings over {sum(len(v) for v in data.values())} rows in {len(S)} tables.", "",
           "Production-ready requires PASS **and** every case `expert_reviewed` or `adjudicated` with real or clinician-reviewed provenance.", ""]
    rep += ["## Errors", ""] + [f"- {e}" for e in E[:200]] + ["", "## Warnings", ""] + [f"- {w}" for w in W[:200]]
    (d / "QUALITY_REPORT.md").write_text("\n".join(rep) + "\n")
    print(status, len(E), "errors", len(W), "warnings")
    for e in E[:15]:
        print("  ERROR", e)
    return 1 if E else 0

if __name__ == "__main__":
    sys.exit(main())
