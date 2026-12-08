#!/usr/bin/env python3
"""Add `condition:` to ground-truth criteria that depend on a fact the case may not state (e.g. "Eclampsia if pregnant").

    python3 ROHINI_BENCH/tools/add_conditions.py [--file 04_GROUND_TRUTH/clinical_ground_truth.jsonl] [--check]

The scorer drops a criterion whose condition is not met by the case (benchlib.criterion_applies). The blind partition
is not touched here (it is converted by the next build.py run, which adds conditions as criteria are made).
"""
import argparse
import json
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchlib import add_conditions  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--file", default="04_GROUND_TRUTH/clinical_ground_truth.jsonl")
    p.add_argument("--check", action="store_true", help="exit 1 if any criterion still needs a condition; write nothing")
    a = p.parse_args()
    path = BENCH / a.file
    recs = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    n = add_conditions(recs)
    if a.check:
        print(f"{n} criteria need a condition")
        return 1 if n else 0
    if n:
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    print(f"added a condition to {n} criteria in {a.file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
