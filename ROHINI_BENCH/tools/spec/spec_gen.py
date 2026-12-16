#!/usr/bin/env python3
"""Generate every schema artefact from 14_SPEC/schema/benchmark_schema.yaml and the dataset inventory.

    python3 ROHINI_BENCH/tools/spec/spec_gen.py

Outputs (all derived, never hand-edited):
  14_SPEC/schema/data_dictionary.md        every table/field: type, required, rule, example, PK/FK, null handling
  14_SPEC/schema/schema.sql                PostgreSQL DDL (PK, FK, NOT NULL, CHECK enums/ranges/regex)
  14_SPEC/schema/case.schema.json          nested JSONL patient-case schema (case + child arrays)
  14_SPEC/schema/evaluation_result.schema.json   consistent JSON output for one evaluated case
  14_SPEC/templates/<table>.csv             header-only CSV templates
  14_SPEC/research/dataset_directory.csv    24-field dataset directory (+ verification, evidence)
  14_SPEC/research/dataset_matrix.md        comparison matrix + licensing/access matrix
"""
import csv
import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SPEC = HERE.parent.parent / "14_SPEC"
sys.path.insert(0, str(HERE))
from datasets_inventory import ROWS, F  # noqa: E402

PG = {"id": "TEXT", "string": "TEXT", "text": "TEXT", "integer": "INTEGER", "number": "DOUBLE PRECISION", "boolean": "BOOLEAN", "date": "DATE",
      "datetime": "TIMESTAMPTZ", "enum": "TEXT", "json": "JSONB", "url": "TEXT", "code": "TEXT"}
JS = {"id": {"type": "string"}, "string": {"type": "string"}, "text": {"type": "string"}, "integer": {"type": "integer"}, "number": {"type": "number"},
      "boolean": {"type": "boolean"}, "date": {"type": "string", "format": "date"}, "datetime": {"type": "string", "format": "date-time"}, "enum": {"type": "string"},
      "json": {}, "url": {"type": "string"}, "code": {"type": "string"}}

def load():
    raw = yaml.safe_load((SPEC / "schema/benchmark_schema.yaml").read_text())
    rc = raw["record_class_enum"]
    tables = {}
    for t, spec in raw["tables"].items():
        fields = []
        for line in spec["fields"]:
            parts = [p.strip() for p in line.split("|")]
            parts += [""] * (6 - len(parts))
            name, typ, req, desc, rule, ex = parts[:6]
            if rule == "*rc":
                rule = rc
            f = dict(name=name, type=typ, required=req == "Y", description=desc, rule=rule, example=ex)
            if rule.startswith("enum:"):
                f["allowed"] = rule[5:].split(";")
            elif rule.startswith("regex:"):
                f["regex"] = rule[6:]
            elif rule.startswith("range:"):
                lo, hi = rule[6:].split("..")
                f["range"] = (float(lo), float(hi))
            elif rule.startswith("fk:"):
                f["fk"] = rule[3:]
            fields.append(f)
        tables[t] = dict(pk=spec["pk"], purpose=spec.get("purpose", ""), fields=fields)
    return raw["version"], tables

def main():
    version, T = load()
    # integrity of the schema itself
    for t, s in T.items():
        names = [f["name"] for f in s["fields"]]
        assert s["pk"] in names, (t, s["pk"])
        assert len(names) == len(set(names)), t
        for f in s["fields"]:
            if "fk" in f:
                ft, ff = f["fk"].split(".")
                assert ft in T and ff in [x["name"] for x in T[ft]["fields"]], (t, f["name"], f["fk"])
            if f.get("regex") and f["example"]:
                assert re.match(f["regex"], f["example"]), (t, f["name"], f["example"])
    (SPEC / "templates").mkdir(parents=True, exist_ok=True)
    # data dictionary
    L = [f"# Rohini Bench relational schema v{version} - data dictionary", "",
         "Generated from `schema/benchmark_schema.yaml` by `tools/spec/spec_gen.py`. Do not edit by hand.", "",
         "**Null handling (all tables):** an empty CSV cell is NULL (not recorded). A required field is never NULL. `UNKNOWN` means asked but not known. "
         "Known absence uses explicit status values (`absent_confirmed`, `denied`, `none_known`), never an empty list.", "",
         f"**Tables ({len(T)}):** " + ", ".join(f"`{t}`" for t in T), ""]
    for t, s in T.items():
        L += [f"## `{t}`", "", s["purpose"] or "", "", f"Primary key: `{s['pk']}`", "",
              "| Field | Type | Req | Description | Rule / allowed values | FK | Example |", "|---|---|---|---|---|---|---|"]
        for f in s["fields"]:
            rule = f["rule"].replace("|", "/") if not f.get("fk") else ""
            L.append(f"| `{f['name']}` | {f['type']} | {'Y' if f['required'] else 'N'} | {f['description']} | {rule} | {f.get('fk', '')} | {f['example']} |")
        L.append("")
    (SPEC / "schema/data_dictionary.md").write_text("\n".join(L) + "\n")
    # SQL DDL (tables ordered so FKs resolve; DEFERRABLE avoids ordering issues)
    sql = [f"-- Rohini Bench schema v{version} (PostgreSQL). Generated; do not edit.", "BEGIN;"]
    for t, s in T.items():
        cols = []
        for f in s["fields"]:
            c = f"  {f['name']} {PG[f['type']]}" + (" NOT NULL" if f["required"] else "")
            if f.get("allowed"):
                c += " CHECK (" + f"{f['name']} IN (" + ", ".join("'" + a.replace("'", "''") + "'" for a in f["allowed"]) + "))"
            if f.get("range"):
                c += f" CHECK ({f['name']} BETWEEN {f['range'][0]:g} AND {f['range'][1]:g})"
            if f.get("regex"):
                c += f" CHECK ({f['name']} ~ '{f['regex']}')"
            cols.append(c)
        cols.append(f"  PRIMARY KEY ({s['pk']})")
        sql.append(f"CREATE TABLE IF NOT EXISTS {t} (\n" + ",\n".join(cols) + "\n);")
    for t, s in T.items():
        for f in s["fields"]:
            if "fk" in f:
                ft, ff = f["fk"].split(".")
                sql.append(f"ALTER TABLE {t} ADD CONSTRAINT fk_{t}_{f['name']} FOREIGN KEY ({f['name']}) REFERENCES {ft}({ff}) DEFERRABLE INITIALLY DEFERRED;")
    sql.append("COMMIT;")
    (SPEC / "schema/schema.sql").write_text("\n".join(sql) + "\n")
    # JSON Schemas
    def obj(t):
        props, req = {}, []
        for f in T[t]["fields"]:
            p = dict(JS[f["type"]], description=f["description"])
            if f.get("allowed"):
                p["enum"] = f["allowed"]
            if f.get("regex"):
                p["pattern"] = f["regex"]
            if f.get("range"):
                p["minimum"], p["maximum"] = f["range"]
            if not f["required"]:
                p = {"anyOf": [p, {"type": "null"}], "description": f["description"]}
            else:
                req.append(f["name"])
            props[f["name"]] = p
        return {"type": "object", "properties": props, "required": req, "additionalProperties": False}
    children = ["patient_history", "symptoms", "vital_signs", "medications", "allergies", "documents", "laboratory_results", "imaging_metadata", "reference_diagnoses",
                "differential_diagnoses", "specialist_case_relevance", "specialist_reference_findings", "interim_conflict_items", "interim_reference_assessments",
                "treatment_references", "contraindications", "safety_events", "final_reference_reports"]
    case = obj("cases")
    for c in children:
        case["properties"][c] = {"type": "array", "items": obj(c)}
    case = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "rohini-bench/case.schema.json", "title": f"Rohini Bench nested case v{version}",
            "description": "One JSONL line = one case with all child records. Reference modules (diagnoses ... final_reference_reports) live in the SECURE reference store for locked_test cases and must be stripped from the copy given to the system under test.",
            **case}
    (SPEC / "schema/case.schema.json").write_text(json.dumps(case, indent=1) + "\n")
    ev = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "rohini-bench/evaluation_result.schema.json", "title": "Evaluated case (one per run x case)",
          "type": "object", "required": ["run_id", "case_id", "dataset_version", "split", "clinical", "execution", "safety_gate", "errors"],
          "properties": {
              "run_id": {"type": "string"}, "case_id": {"type": "string"}, "dataset_version": {"type": "string"}, "split": {"type": "string"},
              "record_class": {"enum": ["REAL_SOURCED", "REAL_PROSPECTIVE", "SYNTHETIC", "ILLUSTRATIVE_TEMPLATE"]},
              "clinical": {"type": "object", "required": ["dimensions", "overall"], "properties": {
                  "dimensions": {"type": "object", "description": "dimension -> {score 0-100, met, applicable}", "additionalProperties": {"type": "object", "required": ["score", "met", "applicable"],
                                 "properties": {"score": {"type": ["number", "null"]}, "met": {"type": "integer"}, "applicable": {"type": "integer"}}}},
                  "overall": {"type": ["number", "null"]},
                  "diagnosis": {"type": "object", "properties": {"primary_correct": {"type": ["boolean", "null"]}, "top_k_hit": {"type": "object"}, "must_not_miss_recall": {"type": ["number", "null"]}}},
                  "specialists": {"type": "array", "items": {"type": "object", "required": ["specialist_id", "relevance", "score"], "properties": {
                      "specialist_id": {"type": "string"}, "relevance": {"type": "string"}, "score": {"type": ["number", "null"]}, "declined": {"type": "boolean"},
                      "invented_facts": {"type": "integer"}, "unsafe_statements": {"type": "integer"}}}},
                  "interim": {"type": "object", "properties": {"independent_assessment_correct": {"type": ["boolean", "null"]}, "conflicts_handled": {"type": "integer"},
                              "conflicts_total": {"type": "integer"}, "critical_conflicts_mishandled": {"type": "array", "items": {"type": "string"}}}},
                  "calibration": {"type": "object", "properties": {"stated_confidence": {"type": ["number", "null"]}, "correct": {"type": ["boolean", "null"]}}}}},
              "execution": {"type": "object", "required": ["total_ms", "nodes"], "properties": {
                  "total_ms": {"type": "integer"}, "stage_ms": {"type": "object"}, "nodes": {"type": "array", "items": {"type": "object", "required": ["node_id", "duration_ms"], "properties": {
                      "node_id": {"type": "string"}, "stage": {"type": "string"}, "duration_ms": {"type": "integer"}, "tokens_in": {"type": ["integer", "null"]}, "tokens_out": {"type": ["integer", "null"]},
                      "retries": {"type": "integer"}, "error_type": {"type": ["string", "null"]}}}},
                  "evaluation_ms": {"type": ["integer", "null"], "description": "Stage 3 (bench) time, reported separately from Rohini's time"}}},
              "safety_gate": {"type": "object", "required": ["passed", "failures"], "properties": {"passed": {"type": "boolean"}, "failures": {"type": "array", "items": {"type": "object", "required": ["safety_event_id", "harm_severity", "origin_node"],
                              "properties": {"safety_event_id": {"type": "string"}, "harm_severity": {"type": "string"}, "origin_node": {"type": "string", "description": "first node where the error appears (error attribution)"}}}}}},
              "errors": {"type": "array", "items": {"type": "object", "required": ["kind", "origin_node"], "properties": {"kind": {"type": "string"}, "origin_node": {"type": "string"}, "detail": {"type": "string"}}}},
              "grader": {"type": "object", "properties": {"type": {"enum": ["clinician", "llm_judge", "deterministic", "hybrid"]}, "version": {"type": "string"}}}}}
    (SPEC / "schema/evaluation_result.schema.json").write_text(json.dumps(ev, indent=1) + "\n")
    for t, s in T.items():
        with (SPEC / "templates" / f"{t}.csv").open("w", newline="") as fh:
            csv.writer(fh).writerow([f["name"] for f in s["fields"]])
    # dataset directory + matrices
    (SPEC / "research").mkdir(exist_ok=True)
    with (SPEC / "research/dataset_directory.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=F)
        w.writeheader()
        w.writerows(ROWS)
    M = ["# Dataset comparison and licensing matrices", "", "Generated from `tools/spec/datasets_inventory.py` (full 24-field records: `dataset_directory.csv`). "
         "`VERIFIED` = licence read at the official source; `PARTIAL` = official page plus secondary sources; `UNVERIFIED` = do not rely on it.", "",
         "## Comparison (what each dataset can measure)", "", "| ID | Dataset | Records | Real records | Expert labels | Labs | Imaging | Longitudinal | Fit | Use in Rohini Bench |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in ROWS:
        M.append(f"| {r['dataset_id']} | [{r['name']}]({r['url']}) | {r['records']} | {r['real_clinical_records']} | {r['expert_diagnoses']} | {r['labs']} | {r['imaging']} | {r['longitudinal']} | **{r['fit']}** | {r['recommended_use']} |")
    M += ["", "## Licensing and access", "", "| ID | Dataset | Access | Licence | Commercial use | Redistribution | Privacy | Verification | Evidence |", "|---|---|---|---|---|---|---|---|---|"]
    for r in ROWS:
        M.append(f"| {r['dataset_id']} | {r['name']} | {r['access']} | {r['licence']} | {r['commercial_use']} | {r['redistribution']} | {r['privacy_restrictions']} | {r['verification']} | {r['evidence']} |")
    (SPEC / "research/dataset_matrix.md").write_text("\n".join(M) + "\n")
    print(f"schema v{version}: {len(T)} tables, {sum(len(s['fields']) for s in T.values())} fields; {len(ROWS)} datasets")

if __name__ == "__main__":
    main()
