"""Score a whole run directory and collapse repeats into per-(config, case) rows for the decision tool."""
from __future__ import annotations

import itertools
import json
from collections import defaultdict
from pathlib import Path

from .case import score_case
from .util import load_outputs

NUMERIC = ["imp", "imp_found_only", "imp_minor", "imp_domain", "fal", "uns", "citation_support", "extraction_recall",
           "extraction_precision", "extraction_recall_all", "conflict_recall", "gap_recall", "drp", "ins", "qus", "lang",
           "time_s", "cost_usd", "misses"]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def collapse(rows):
    """{config: {case_id: metrics}} averaging repeats. urg = caught in EVERY repeat; critical = union; fail = share of failing repeats."""
    g = defaultdict(list)
    for r in rows:
        g[(r["config"], r["case_id"])].append(r)
    out = defaultdict(dict)
    for (cfg, cid), rs in g.items():
        m = {k: mean(r.get(k) for r in rs) for k in NUMERIC}
        urgs = [r["urg"] for r in rs if r.get("urg") is not None]
        m["urg"] = all(urgs) if urgs else None
        m["fail"] = mean(1.0 if r.get("fail") else 0.0 for r in rs)
        m["critical"] = sorted({c for r in rs for c in r.get("critical", [])})
        m["false_urgent"] = any(r.get("false_urgent") for r in rs)
        m["domain_tags"] = rs[0].get("domain_tags", [])
        m["n_repeats"] = len(rs)
        m["time_s_max"] = max((r["time_s"] for r in rs if r.get("time_s") is not None), default=None)
        sets = [frozenset(r.get("supported_finding_ids") or []) for r in rs]
        m["stb"] = stability(sets)
        out[cfg][cid] = m
    return {c: dict(v) for c, v in out.items()}


def stability(sets):
    """STB: mean pairwise Jaccard of the supported-finding sets across repeats (None for fewer than 2 repeats)."""
    if len(sets) < 2:
        return None
    vals = []
    for a, b in itertools.combinations(sets, 2):
        u = a | b
        vals.append(1.0 if not u else len(a & b) / len(u))
    return sum(vals) / len(vals)


def score_run(run_dir, truth_dir, judge=None, write=True):
    run_dir, truth_dir = Path(run_dir), Path(truth_dir)
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8")) if (run_dir / "run_meta.json").exists() else {}
    rows = []
    for line in (run_dir / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        tp = truth_dir / f"{rec['case_id']}.json"
        truth = json.loads(tp.read_text(encoding="utf-8"))
        case_meta = json.loads((Path(rec["case_dir"]) / "case.json").read_text(encoding="utf-8"))
        out = load_outputs(rec["out_dir"])
        row = score_case(truth, case_meta, out, wall_s=rec.get("wall_s"), exit_code=rec.get("exit_code", 0), judge=judge)
        row.update({"config": rec["config"], "rep": rec.get("rep", 0)})
        if rec.get("exit_code", 0) != 0:
            row["errors"] = list(row["errors"]) + [f"exit_code {rec['exit_code']}"]
        rows.append(row)
    res = {"run_id": meta.get("run_id", run_dir.name), "meta": meta, "mock": bool(meta.get("mock", True)),
           "truth_review_status": "unreviewed", "rows": rows}
    if write:
        (run_dir / "scores.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return res
