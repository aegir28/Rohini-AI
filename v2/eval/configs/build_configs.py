"""Generate the cumulative staged configs (and final-design ablations) as JSON files.

  python configs/build_configs.py            # rewrites the JSON files next to this script

Staged plan (each stage adds ONE thing to the previous one; the pass/fail rule judges the added part vs the stage before):
  stage0_A  baseline_A (single agent + always-on safety)
  stage1_interim      + interim_doctor
  stage2_screen       + screen, enabled_packs = all 51 packs (explicit ids)
  stage3_planner_deep + planner + deep_review
  stage4_challenger   + challenger
  stage5_interviewer  + interviewer_model
  stage6_adjudicator  + adjudicator_model   (= final staged design, stage6_adjudicator)
Ablations of the final staged design: final_minus_<part>.json (everything on except one part).
Files use the backend's {"base": "<named config>"} form; explicit pack ids are written in full (not "*") so the plan
states exactly which packs are on. Estimates in stages.json are ASSUMPTIONS (doc 04 section 6), not measurements.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKS = HERE.parent.parent / "shared" / "skillpacks"

# pro-rata split of (B - A) per-case cost and calls by ASSUMED relative token weight of each added part
A_USD, B_USD, A_CALLS, B_CALLS = 0.04, 0.15, 8, 40
WEIGHT = {"interim_doctor": 0.10, "screen": 0.20, "planner+deep_review": 0.40, "challenger": 0.15, "interviewer_model": 0.10,
          "adjudicator_model": 0.05}
STAGES = [
    ("stage0_A", [], None),
    ("stage1_interim", ["interim_doctor"], "interim_doctor"),
    ("stage2_screen", ["screen"], "screen"),
    ("stage3_planner_deep", ["planner", "deep_review"], "planner+deep_review"),
    ("stage4_challenger", ["challenger"], "challenger"),
    ("stage5_interviewer", ["interviewer_model"], "interviewer_model"),
    ("stage6_adjudicator", ["adjudicator_model"], "adjudicator_model"),
]
PARTS = ["interviewer_model", "interim_doctor", "planner", "screen", "deep_review", "challenger", "adjudicator_model"]


def pack_ids():
    ids = []
    for p in sorted(PACKS.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and d.get("domain_id"):
            ids.append(d["domain_id"])
    return ids


def build():
    packs = pack_ids()
    files, flags, plan = {}, {}, []
    usd, calls = A_USD, A_CALLS
    for name, adds, wkey in STAGES:
        for a in adds:
            flags[a] = True
        if "screen" in adds:
            flags["enabled_packs"] = packs
        cfg = {"base": "baseline_A", "name": name, **flags}
        files[f"{name}.json"] = cfg
        if wkey:
            usd += (B_USD - A_USD) * WEIGHT[wkey]
            calls += (B_CALLS - A_CALLS) * WEIGHT[wkey]
        plan.append({"name": name, "adds": adds, "est_usd_per_case": round(usd, 4), "est_calls_per_case": round(calls)})
    full = {k: v for k, v in files["stage6_adjudicator.json"].items() if k not in ("base", "name")}
    for part in PARTS:
        cfg = {"base": "baseline_A", "name": f"final_minus_{part}", **full}
        cfg[part] = False
        if part == "screen":                       # deep reviews need the screen to select domains; keep packs list as is
            pass
        files[f"final_minus_{part}.json"] = cfg
    index = {"_note": "ESTIMATES are assumptions from 04-eval-cost-plan.md section 6 (A 0.04 USD, B 0.15 USD per case), split pro-rata by assumed "
                      "token weights; not measurements.",
             "stages": plan, "n_packs": len(packs), "final_minus": [f"final_minus_{p}" for p in PARTS],
             "final_minus_est_usd_per_case": 0.12, "final_minus_est_calls_per_case": 35}
    files["stages.json"] = index
    return files


def main():
    for fname, obj in build().items():
        (HERE / fname).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(build())} files to {HERE}")


if __name__ == "__main__":
    sys.exit(main())
