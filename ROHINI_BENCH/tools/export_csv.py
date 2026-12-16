#!/usr/bin/env python3
"""Export every Rohini Bench JSONL collection to CSV (one CSV per JSONL file) in 15_CSV_EXPORT/.
Nested values (lists/objects) are written as JSON text in the cell. Blind-partition answers are NOT exported.
    python3 ROHINI_BENCH/tools/export_csv.py
"""
import csv
import json
from pathlib import Path

B = Path(__file__).resolve().parent.parent
OUT = B / "15_CSV_EXPORT"

def main():
    OUT.mkdir(exist_ok=True)
    n = 0
    for p in sorted(list(B.glob("0[1-9]_*/**/*.jsonl")) + list(B.glob("13_RUNS/*/*.jsonl"))):
        rows = [json.loads(l) for l in p.open(encoding="utf-8")]
        if not rows:
            continue
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        rel = p.relative_to(B).with_suffix(".csv")
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w", newline="", encoding="utf-8-sig") as fh:  # utf-8-sig so Excel shows Hindi correctly
            w = csv.writer(fh)
            w.writerow(cols)
            for r in rows:
                w.writerow([json.dumps(r.get(c), ensure_ascii=False) if isinstance(r.get(c), (list, dict)) else ("" if r.get(c) is None else r.get(c)) for c in cols])
        n += 1
        print(f"{rel}: {len(rows)} rows")
    print(n, "CSV files written to", OUT)

if __name__ == "__main__":
    main()
