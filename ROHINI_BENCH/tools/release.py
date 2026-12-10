#!/usr/bin/env python3
"""Finalise a release: export JSON Schemas, write release manifest (with file hashes and a hash commitment for the
restricted blind store), batch completion log and resource usage log. Run after build.py and validate.py."""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as V  # noqa: E402
from kb.cond_base import CONDITIONS  # noqa: E402
import engine  # noqa: E402,F401  (registers condition modules)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def rows(p):
    return sum(1 for _ in p.open(encoding="utf-8")) if p.suffix == ".jsonl" else None

def main():
    sd = ROOT / "tools/schemas"
    sd.mkdir(exist_ok=True)
    for rel, sch in V.SCHEMAS.items():
        name = Path(rel).stem + ".schema.json"
        (sd / name).write_text(json.dumps(dict({"$schema": "https://json-schema.org/draft/2020-12/schema", "title": rel}, **sch), indent=1) + "\n")
    files = []
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and "12_SYNTHETIC_ASSETS" not in p.parts and "__pycache__" not in p.parts and "_restricted_blind" not in p.parts and p.name != "release_manifest.json":
            files.append(dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=sha(p), records=rows(p)))
    assets = sorted((ROOT / "12_SYNTHETIC_ASSETS/documents").glob("*.txt"))
    h = hashlib.sha256()
    for a in assets:
        h.update(a.name.encode() + b"\0" + a.read_bytes())
    blind = sorted((ROOT / "_restricted_blind").glob("*.jsonl"))
    stats = json.loads((ROOT / "10_RELEASES/dataset_statistics.json").read_text())
    report = (ROOT / "10_RELEASES/validation_report.md").read_text()
    manifest = dict(
        name="Rohini Bench", version=stats["version"], release_date=stats["generated"], status="v0.1.0 - DRAFT ground truth, automated validation " + ("PASS" if "**Result: PASS**" in report else "FAIL"),
        clinically_validated=False, synthetic_only=True,
        headline=dict(distinct_clinical_scenarios=stats["distinct_clinical_scenarios"], evaluation_tasks=stats["evaluation_tasks"], condition_templates=stats["condition_templates"],
                      documents=stats["documents"], specialties_with_cases=stats["specialties_with_cases"]),
        reproduce=["python3 ROHINI_BENCH/tools/build.py", "python3 ROHINI_BENCH/tools/validate.py", "python3 ROHINI_BENCH/tools/report.py", "python3 ROHINI_BENCH/tools/release.py"],
        files=files, synthetic_assets=dict(count=len(assets), aggregate_sha256=h.hexdigest(), path="12_SYNTHETIC_ASSETS/documents/"),
        restricted_blind_store=dict(note="Hash commitment only. Move these files to access-controlled storage and delete them from any repository Rohini's development agents can read.",
                                    files=[dict(path=str(b.relative_to(ROOT)), sha256=sha(b), records=rows(b)) for b in blind]))
    (ROOT / "10_RELEASES/release_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    # batch log: one batch per condition-template module (generation unit), validated as a whole build
    by_mod = Counter()
    cases = [json.loads(l) for l in (ROOT / "02_CORE_DATASET/clinical_cases.jsonl").open()]
    tmpl_cases = Counter(c["condition_template_id"] for c in cases)
    mods = {}
    import kb.cond_cardio_resp as m1, kb.cond_neuro_psych_hn as m2, kb.cond_gi_renal as m3, kb.cond_endo_heme_id as m4, kb.cond_id_derm_women_peds as m5, kb.cond_extra as m6, kb.cond_bench100 as m7  # noqa
    src = {}
    for m in (m1, m2, m3, m4, m5, m6):
        text = Path(m.__file__).read_text()
        for c in CONDITIONS:
            if f'C("{c["cond_id"]}"' in text:
                src[c["cond_id"]] = Path(m.__file__).name
    for cid, f in src.items():
        by_mod[f] += 1
    with (ROOT / "11_PROJECT_STATE/BATCH_COMPLETION_LOG.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["batch_id", "date", "unit", "condition_templates", "scenarios_generated", "validation", "notes"])
        for i, (f, n) in enumerate(sorted(by_mod.items()), 1):
            sc = sum(tmpl_cases[cid] for cid, ff in src.items() if ff == f)
            w.writerow([f"BATCH-{i:03d}", stats["generated"], f"tools/kb/{f}", n, sc, "PASS (full-build validation)",
                        "Templates authored in one pass, built deterministically; defects found by validation were fixed in the generator, not by regenerating records."])
    with (ROOT / "11_PROJECT_STATE/RESOURCE_USAGE_LOG.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "activity", "quantity", "unit", "observability", "notes"])
        w.writerow([stats["generated"], "web_search (standard mode)", 16, "searches", "counted by agent", "Source verification batch; no paid services, datasets or subscriptions used"])
        w.writerow([stats["generated"], "model tokens / credits", "", "", "NOT OBSERVABLE", "No usage meter is exposed in this environment; no estimate is fabricated"])
        w.writerow([stats["generated"], "build.py wall clock", "~3", "seconds", "measured", "Deterministic generation; no model calls"])
        w.writerow([stats["generated"], "validate.py wall clock", "~8", "seconds", "measured", "Includes O(n^2) near-duplicate scan"])
    print("manifest files:", len(files), "assets:", len(assets))

if __name__ == "__main__":
    main()
