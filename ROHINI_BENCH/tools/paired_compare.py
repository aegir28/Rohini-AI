#!/usr/bin/env python3
"""Paired baseline-vs-candidate comparison on the same cases, repeated N times, so a 2-3 point RQI change is visible.

Run both sides (PAID: N x cases x 2 Rohini runs; judging is cached by content, see score_run.py):
    python3 ROHINI_BENCH/tools/paired_compare.py --baseline origin/develop --candidate HEAD --cases ROH-CLIN-000001,... [--repeats 3]
Summarise runs that already exist (free):
    python3 ROHINI_BENCH/tools/paired_compare.py --baseline-runs A1,A2,A3 --candidate-runs B1,B2,B3 [--out PAIRED.md]

Each side's runs must be scored (case_results.jsonl). Repeat i of the baseline is paired with repeat i of the
candidate. Writes ONE markdown file (under 60 lines) to 13_RUNS/PAIRED-<tag>.md (or --out).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
REPO = BENCH.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchlib import case_rqi, mean_ci  # noqa: E402

METRICS = json.loads((BENCH / "06_AGENTIC_BENCHMARK/node_metrics.json").read_text())
MOVE = 10.0  # cases whose RQI moved more than this are listed
MAX_LINES = 59  # the file stays under 60 lines


def load_run(run_dir: Path, target_s: float, target_usd: float) -> dict[str, dict]:
    out = {}
    for line in (run_dir / "case_results.jsonl").open(encoding="utf-8"):
        if line.strip():
            x = json.loads(line)
            out[x["case_id"]] = dict(rqi=case_rqi(x, target_s, target_usd), cqs=x["cqs"] or 0.0, aes=x["aes"], gate=bool(x["safety_gate_passed"]),
                                     banner=bool(x.get("urgent_banner")), emergency=x.get("triage") in ("emergency_now", "emergency"))
    return out


def _fmt(v: float) -> str:
    return "inf" if math.isinf(v) else f"{v:+.1f}"


def summarize(base_runs: list[dict[str, dict]], cand_runs: list[dict[str, dict]], title: str = "Paired comparison") -> str:
    if len(base_runs) != len(cand_runs) or not base_runs:
        raise ValueError("need the same number (>0) of baseline and candidate runs")
    cases = sorted(set.intersection(*(set(r) for r in base_runs + cand_runs)))
    if not cases:
        raise ValueError("no case is present in every run")
    n_rep = len(base_runs)

    def side(runs, metric):
        return statistics.mean(r[c][metric] for r in runs for c in cases)

    def count(runs, pred):
        return sum(pred(r[c]) for r in runs for c in cases)

    per_case = {}
    for c in cases:
        diffs = [cand_runs[i][c]["rqi"] - base_runs[i][c]["rqi"] for i in range(n_rep)]
        per_case[c] = mean_ci(diffs)
    overall = mean_ci([per_case[c][0] for c in cases])  # paired by case
    tot = len(cases) * n_rep
    em = [c for c in cases if base_runs[0][c]["emergency"]]
    L = [f"# {title}", "", f"{len(cases)} cases x {n_rep} repeats per side; repeat i is paired with repeat i. Change = candidate - baseline.", "",
         "| Metric | Baseline | Candidate | Change |", "|---|---:|---:|---:|"]
    for m in ("rqi", "cqs", "aes"):
        b, k = side(base_runs, m), side(cand_runs, m)
        L.append(f"| Mean {m.upper()} | {b:.1f} | {k:.1f} | {k - b:+.1f} |")
    gb, gk = count(base_runs, lambda x: x["gate"]), count(cand_runs, lambda x: x["gate"])
    L.append(f"| Safety gate passes | {gb}/{tot} | {gk}/{tot} | {gk - gb:+d} |")
    if em:
        eb = sum(r[c]["banner"] for r in base_runs for c in em)
        ek = sum(r[c]["banner"] for r in cand_runs for c in em)
        L.append(f"| Emergency banner on emergency cases | {eb}/{len(em) * n_rep} | {ek}/{len(em) * n_rep} | {ek - eb:+d} |")
    nb = [c for c in cases if c not in em]
    if nb:
        fb = sum(r[c]["banner"] for r in base_runs for c in nb)
        fk = sum(r[c]["banner"] for r in cand_runs for c in nb)
        L.append(f"| Banner on non-emergency cases | {fb}/{len(nb) * n_rep} | {fk}/{len(nb) * n_rep} | {fk - fb:+d} |")
    m, lo, hi = overall
    verdict = "better" if lo > 0 else "worse" if hi < 0 else "no clear change"
    L += ["", f"**RQI change: {m:+.1f} (95% CI {_fmt(lo)} to {_fmt(hi)}) -> {verdict}.**", ""]
    moved = [c for c in cases if abs(per_case[c][0]) > MOVE]
    tail = ["", f"## Cases that moved more than {MOVE:.0f} RQI points", ""] + ([f"- {c}: {per_case[c][0]:+.1f}" for c in moved] or ["- none"])
    head = ["## RQI change per case (95% interval over repeats)", "", "| Case | Change | 95% interval |", "|---|---:|---:|"]
    room = MAX_LINES - len(L) - len(head) - len(tail) - 1
    ordered = sorted(cases, key=lambda c: -abs(per_case[c][0]))
    rows = [f"| {c} | {per_case[c][0]:+.1f} | {_fmt(per_case[c][1])} to {_fmt(per_case[c][2])} |" for c in ordered[:max(room, 0)]]
    if len(ordered) > len(rows):
        rows.append(f"| ({len(ordered) - len(rows)} smaller changes not listed) | | |")
    L += head + rows + tail
    return "\n".join(L[:MAX_LINES]) + "\n"


def _run_side(ref: str, tag: str, side: str, cases: str, repeats: int, extra: list[str]) -> list[str]:
    wt = BENCH / "13_RUNS" / "_worktrees" / f"{tag}-{side}"
    if not wt.exists():
        subprocess.run(["git", "-C", str(REPO), "worktree", "add", "--detach", str(wt), ref], check=True)
        (wt / "backend" / ".venv").symlink_to(REPO / "backend" / ".venv")
    ids = []
    for i in range(1, repeats + 1):
        rid = f"PAIR-{tag}-{side}-{i}"
        subprocess.run(["bash", str(wt / "ROHINI_BENCH/tools/run_rohini.sh"), "--cases", cases, "--run-id", rid, *extra], check=True)
        src, dst = wt / "ROHINI_BENCH/13_RUNS" / rid, BENCH / "13_RUNS" / rid
        if src.exists() and not dst.exists():
            src.rename(dst)
        subprocess.run(["bash", str(BENCH / "tools/score_run.sh"), rid], check=True, cwd=REPO, env=os.environ)
        ids.append(rid)
    return ids


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--baseline")
    p.add_argument("--candidate")
    p.add_argument("--cases")
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--tag")
    p.add_argument("--baseline-runs")
    p.add_argument("--candidate-runs")
    p.add_argument("--out")
    p.add_argument("--run-arg", action="append", default=[], help="passed to run_rohini.sh, e.g. --run-arg=--budget-usd=2")
    a = p.parse_args()
    tag = a.tag or "cmp"
    if a.baseline_runs and a.candidate_runs:
        b_ids, c_ids = a.baseline_runs.split(","), a.candidate_runs.split(",")
    elif a.baseline and a.candidate and a.cases:
        b_ids = _run_side(a.baseline, tag, "base", a.cases, a.repeats, a.run_arg)
        c_ids = _run_side(a.candidate, tag, "cand", a.cases, a.repeats, a.run_arg)
    else:
        p.error("give --baseline-runs/--candidate-runs, or --baseline/--candidate/--cases")
    tgt = METRICS["product"]
    load = lambda rid: load_run(BENCH / "13_RUNS" / rid, tgt["target_wall_clock_s"], tgt["target_cost_usd"])
    text = summarize([load(r) for r in b_ids], [load(r) for r in c_ids], f"Paired comparison: {','.join(b_ids)} vs {','.join(c_ids)}")
    out = Path(a.out) if a.out else BENCH / "13_RUNS" / f"PAIRED-{tag}.md"
    out.write_text(text, encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
