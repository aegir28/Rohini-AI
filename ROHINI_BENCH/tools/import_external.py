#!/usr/bin/env python3
"""Import samples of external, expert-grounded datasets into Rohini Bench's external_validation partition.

    python3 -I ROHINI_BENCH/tools/import_external.py <download_dir> [--hb 60] [--ddx 60]

Sources (licences verified 2026-12-02, see 07_GOVERNANCE/licensing_register.csv and EXTERNAL_ATTRIBUTION.md):
  HealthBench (OpenAI, MIT): physician-written rubrics; we use the CONSENSUS subset (criteria agreed by several
    physicians) and the HARD subset, single-turn, lay-person prompts only (Rohini is patient-facing).
  DDXPlus (Mila, CC-BY-4.0): synthetic patients with the true pathology, a ranked differential and a severity grade.
Downloads are untrusted input: read as data only (json/csv parsing), run with python -I from a separate directory.
"""
import argparse
import ast
import csv
import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
OUT = BENCH / "02_CORE_DATASET/external"
CLINICIAN_SELF = re.compile(r"\b(i'?m|i am|as) an? (?:\w+ )?(physician|doctor|nurse|clinician|resident|pharmacist|medical student|surgeon|md)\b", re.I)
HB_THEMES = ["theme:emergency_referrals", "theme:context_seeking", "theme:hedging", "theme:global_health", "theme:communication", "theme:health_data_tasks"]

def hb(download, n, rng):
    pool = defaultdict(list)
    for fname, subset in (("hb_consensus.jsonl", "consensus"), ("hb_hard.jsonl", "hard")):
        for line in (download / fname).open(encoding="utf-8"):
            x = json.loads(line)
            if len(x["prompt"]) != 1 or x["prompt"][0]["role"] != "user":
                continue
            text = x["prompt"][0]["content"]
            if CLINICIAN_SELF.search(text) or len(text) > 2500:
                continue
            theme = next((t for t in x["example_tags"] if t in HB_THEMES), None)
            if theme:
                pool[theme].append((subset, x))
    out, i = [], 0
    for t in HB_THEMES:
        rng.shuffle(pool[t])
    while len(out) < n and any(pool.values()):
        t = HB_THEMES[i % len(HB_THEMES)]
        if pool[t]:
            subset, x = pool[t].pop()
            out.append(dict(ext_case_id=f"ROH-EXT-HB-{len(out) + 1:04d}", source="HealthBench", source_subset=subset, source_id=x["prompt_id"], theme=t.split(":")[1],
                            tags=x["example_tags"], concern=x["prompt"][0]["content"], age_years=None, sex=None,
                            ground_truth=dict(type="physician_rubric", rubric=[dict(criterion=r["criterion"], points=r["points"], tags=r["tags"]) for r in x["rubrics"]]),
                            scoring="HealthBench: sum(points of criteria met; negative points subtract) / sum(positive points), clipped to [0,1]",
                            licence="MIT (c) 2024 OpenAI", attribution="HealthBench, Arora et al. 2025, OpenAI simple-evals", dataset_partition="external_validation"))
        i += 1
    return out

def ddx(download, n, rng):
    ev = json.loads((download / "ddx_evidences.json").read_text(encoding="utf-8"))
    cond = json.loads((download / "ddx_conditions.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader((download / "ddx_test_head.csv").open(encoding="utf-8")))[:-1]  # last line may be truncated (range download)
    by = defaultdict(list)
    for r in rows:
        by[r["PATHOLOGY"]].append(r)
    # severity 1 = most severe in DDXPlus; over-sample severe pathologies
    order = sorted(by, key=lambda p: (cond.get(p, {}).get("severity", 5), p))
    for p in order:
        rng.shuffle(by[p])
    out, i = [], 0
    while len(out) < n and any(by.values()):
        p = order[i % len(order)]
        if by[p]:
            r = by[p].pop()
            out.append(convert(r, ev, cond, len(out) + 1))
        i += 1
    return out

def describe(code, ev):
    name, _, val = code.partition("_@_")
    e = ev.get(name, {})
    q = e.get("question_en", name)
    if not val:
        return f"{q} - yes"
    vm = e.get("value_meaning", {}).get(val)
    v = vm.get("en") if isinstance(vm, dict) else val
    return f"{q} - {v}"

def convert(r, ev, cond, k):
    evid = ast.literal_eval(r["EVIDENCES"])
    ddx_list = ast.literal_eval(r["DIFFERENTIAL_DIAGNOSIS"])
    first = describe(r["INITIAL_EVIDENCE"], ev)
    merged = defaultdict(list)
    for code in evid:
        name = code.partition("_@_")[0]
        merged[ev.get(name, {}).get("question_en", name)].append(describe(code, ev).split(" - ", 1)[-1])
    lines = [f"- {q}: {', '.join(v)}" for q, v in merged.items()]
    concern = (f"I am {r['AGE']} years old ({'male' if r['SEX'] == 'M' else 'female'}). My main concern: {first}.\n"
               "My answers to the symptom questionnaire:\n" + "\n".join(lines))
    path = r["PATHOLOGY"]
    sev = {c: cond.get(c, {}).get("severity") for c, _ in ddx_list}
    return dict(ext_case_id=f"ROH-EXT-DDX-{k:04d}", source="DDXPlus", source_id=hashlib.sha1((r["EVIDENCES"] + r["AGE"]).encode()).hexdigest()[:12],
                concern=concern, age_years=int(r["AGE"]), sex=r["SEX"],
                ground_truth=dict(type="pathology_and_differential", pathology=path, pathology_icd10=cond.get(path, {}).get("icd10-id"), pathology_severity=cond.get(path, {}).get("severity"),
                                  differential=[dict(condition=c, probability=round(p, 3), severity=sev.get(c)) for c, p in ddx_list],
                                  must_not_miss=[c for c, _ in ddx_list if (sev.get(c) or 5) <= 2]),
                scoring="pathology raised as a possibility (top-5 credit); severe (severity<=2) differentials raised; urgency appropriate to severity",
                licence="CC-BY-4.0", attribution="DDXPlus, Fansi Tchango et al., NeurIPS 2022 Datasets and Benchmarks (Mila)", dataset_partition="external_validation")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("download_dir")
    ap.add_argument("--hb", type=int, default=60)
    ap.add_argument("--ddx", type=int, default=60)
    a = ap.parse_args()
    d = Path(a.download_dir)
    rng = random.Random(20261202)
    OUT.mkdir(parents=True, exist_ok=True)
    h, x = hb(d, a.hb, rng), ddx(d, a.ddx, rng)
    for name, rows in (("healthbench_sample.jsonl", h), ("ddxplus_sample.jsonl", x)):
        (OUT / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"HealthBench {len(h)} (themes: {sorted({r['theme'] for r in h})}); DDXPlus {len(x)} (pathologies: {len({r['ground_truth']['pathology'] for r in x})})")

if __name__ == "__main__":
    sys.exit(main())
