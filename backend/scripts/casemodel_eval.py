"""Run the case-model evaluation: `python scripts/casemodel_eval.py [--json out.json] [--md out.md]`.

Exits 1 when a gate fails."""

import argparse
import json
import sys
from pathlib import Path

from app.casemodel.evaluate import markdown, run

ROOT = Path(__file__).resolve().parents[2] / "evals" / "casemodel"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    ap.add_argument("--md", type=Path)
    args = ap.parse_args()
    result = run(ROOT)
    md = markdown(result)
    print(md)
    for p in result["per_case"]:
        flag = "" if not p["false_alarms"] and p["charts_ok"] else f"  <-- {p['false_alarms']} {p['notes']}"
        line = (
            f"{p['case_id']:<20} planted {p['planted']:<5} relevance {p['relevance']:<5} guard {p['guard']}"
        )
        print(line + flag)
    if args.json:
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
    if args.md:
        args.md.write_text(md + "\n", encoding="utf-8")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
