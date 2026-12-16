#!/usr/bin/env python3
"""How well does the LLM judge agree with doctors? Weighted kappa per CQS dimension.

    python3 ROHINI_BENCH/tools/doctor_agreement.py ratings.csv --run RERUN5-2026-12-07 [--scale 1-5] [--weights quadratic]

ratings.csv columns: case_id, dimension, doctor_rating[, judge_rating]
- doctor_rating: an integer on the scale (default 1-5).
- judge_rating: optional; when absent it is taken from the run's case_results.jsonl (cqs_dimensions, 0-1) mapped
  linearly onto the same scale (0 -> lowest, 1 -> highest).
Several doctors may rate the same case/dimension: each row is one pair. Prints a markdown table (n, exact agreement,
weighted kappa) per dimension and overall. Kappa: <0.2 poor, 0.2-0.4 fair, 0.4-0.6 moderate, 0.6-0.8 good, >0.8 very good.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchlib import weighted_kappa  # noqa: E402


def to_scale(score: float, lo: int, hi: int) -> int:
    return int(min(hi, max(lo, round(lo + score * (hi - lo)))))


def agreement(rows: list[dict[str, str]], judge_scores: dict[tuple[str, str], float], lo: int, hi: int, weights: str = "quadratic") -> str:
    pairs: dict[str, list[tuple[int, int]]] = defaultdict(list)
    skipped = 0
    for r in rows:
        key = (r["case_id"].strip(), r["dimension"].strip())
        if r.get("judge_rating", "").strip():
            j = int(r["judge_rating"])
        elif judge_scores.get(key) is not None:
            j = to_scale(judge_scores[key], lo, hi)
        else:
            skipped += 1
            continue
        pairs[key[1]].append((int(r["doctor_rating"]), j))
    cats = list(range(lo, hi + 1))
    L = [f"# Judge vs doctor agreement ({weights}-weighted kappa, scale {lo}-{hi})", "", "| Dimension | n | Exact agreement | Weighted kappa |", "|---|---:|---:|---:|"]
    everything: list[tuple[int, int]] = []
    for dim in sorted(pairs):
        p = pairs[dim]
        everything += p
        k = weighted_kappa([d for d, _ in p], [j for _, j in p], cats, weights)
        L.append(f"| {dim} | {len(p)} | {100 * sum(d == j for d, j in p) / len(p):.0f}% | {'n/a' if k is None else f'{k:.2f}'} |")
    if everything:
        k = weighted_kappa([d for d, _ in everything], [j for _, j in everything], cats, weights)
        L.append(f"| **all** | {len(everything)} | {100 * sum(d == j for d, j in everything) / len(everything):.0f}% | {'n/a' if k is None else f'{k:.2f}'} |")
    if skipped:
        L += ["", f"{skipped} rows skipped: no judge rating in the CSV or the run."]
    return "\n".join(L) + "\n"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--run", help="13_RUNS/<run_id> whose case_results.jsonl supplies judge scores")
    p.add_argument("--scale", default="1-5")
    p.add_argument("--weights", choices=["quadratic", "linear"], default="quadratic")
    a = p.parse_args()
    lo, hi = (int(x) for x in a.scale.split("-"))
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    scores: dict[tuple[str, str], float] = {}
    if a.run:
        for line in (BENCH / "13_RUNS" / a.run / "case_results.jsonl").open(encoding="utf-8"):
            if line.strip():
                x = json.loads(line)
                for dim, s in (x.get("cqs_dimensions") or {}).items():
                    if s is not None:
                        scores[(x["case_id"], dim)] = s
    print(agreement(rows, scores, lo, hi, a.weights), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
