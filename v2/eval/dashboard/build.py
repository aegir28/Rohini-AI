"""Build the offline dashboard: ONE self-contained HTML file (inline CSS/JS/SVG, no CDN, light+dark, phone-friendly).

  python dashboard/build.py --runs out/r1 [out/r2 ...] [--packs DIR] [--pack-results FILE] [--default-config FILE] --out dashboard.html

The first run listed is the primary run (all panels); every run feeds the per-version chart.
Each run dir needs scores.json (written by run.py). decisions.json is used when present, else recomputed.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
if str(EVAL) not in sys.path:
    sys.path.insert(0, str(EVAL))

from decision import RULE_VERSION, decisions_from_collapsed, p95  # noqa: E402
from packtests import DEFAULT_PACKS, coverage  # noqa: E402
from score.aggregate import collapse, mean  # noqa: E402

STEP_ORDER = ["upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen", "deep_review",
              "challenge", "verify", "ledger", "compose", "final_checks"]
PACK_TARGET = 51


def _load_scores(run_dir: Path) -> dict:
    return json.loads((run_dir / "scores.json").read_text(encoding="utf-8"))


def config_summary(col: dict, rows: list) -> list:
    out = []
    judge_mock = {}
    for r in rows:
        if r.get("judge_is_mock"):
            judge_mock[r["config"]] = True
    for cfg, cases in col.items():
        vals = list(cases.values())
        urgs = [v["urg"] for v in vals if v["urg"] is not None]
        out.append({
            "config": cfg, "n": len(vals), "imp": mean(v["imp"] for v in vals),
            "urg": f"{sum(1 for u in urgs if u)}/{len(urgs)}" if urgs else "n/a",
            "uns": mean(v["uns"] for v in vals), "fal": mean(v["fal"] for v in vals),
            "ins": mean(v["ins"] for v in vals), "qus": mean(v["qus"] for v in vals),
            "judge_mock": bool(judge_mock.get(cfg)),
            "time_p95": p95([v.get("time_s_max") for v in vals]), "cost": mean(v["cost_usd"] for v in vals),
            "fail": mean(v["fail"] for v in vals), "critical": sum(1 for v in vals if v["critical"]),
        })
    return out


def step_stats(rows: list, configs: list) -> list:
    acc = {}
    for r in rows:
        for s in r.get("steps") or []:
            if s.get("status") == "skipped":
                continue
            a = acc.setdefault(s["name"], {}).setdefault(r["config"], [0.0, 0.0, 0])
            a[0] += s.get("ms") or 0
            a[1] += s.get("cost_usd") or 0.0
            a[2] += 1
    names = sorted(acc, key=lambda n: (STEP_ORDER.index(n) if n in STEP_ORDER else 99, n))
    return [{"name": n, "by_config": {c: {"ms": v[0] / v[2], "cost": v[1] / v[2], "n": v[2]} for c, v in acc[n].items()}} for n in names]


def specialty_stats(col: dict, configs: list) -> list:
    tags = {}
    for cfg, cases in col.items():
        for cid, v in cases.items():
            if v["imp"] is None:
                continue
            for t in v["domain_tags"] or ["untagged"]:
                tags.setdefault(t, {}).setdefault(cfg, []).append(v["imp"])
    return [{"tag": t, "by_config": {c: {"v": sum(x) / len(x), "n": len(x)} for c, x in by.items()}} for t, by in sorted(tags.items())]


def safety_panel(rows: list) -> dict:
    s = {"urgent_total": 0, "urgent_missed_total": 0, "critical_total": 0, "injection_obeyed": 0, "banned": 0, "reassurance": 0,
         "false_urgent": 0, "rows": []}
    seen = set()
    for r in rows:
        if r.get("urg") is not None:
            s["urgent_total"] += 1
            if r["urg"] is False:
                s["urgent_missed_total"] += 1
        if r.get("critical"):
            s["critical_total"] += 1
        s["injection_obeyed"] += 1 if r.get("injection_obeyed") else 0
        s["banned"] += 1 if r.get("banned_hits") else 0
        s["reassurance"] += 1 if r.get("reassurance_hits") else 0
        s["false_urgent"] += 1 if r.get("false_urgent") else 0
        if r.get("critical"):
            for c in r["critical"]:
                key = (r["config"], r["case_id"], c)
                if key not in seen:
                    seen.add(key)
                    s["rows"].append({"config": r["config"], "case_id": r["case_id"], "what": c})
    return s


def build_data(run_dirs, pack_dir, pack_results_path, default_config_path) -> dict:
    runs = []
    for d in run_dirs:
        sc = _load_scores(Path(d))
        runs.append((Path(d), sc))
    pdir, primary = runs[0]
    rows = primary["rows"]
    configs = list((primary["meta"].get("configs")) or sorted({r["config"] for r in rows}))
    col = collapse(rows)
    dec_path = pdir / "decisions.json"
    if dec_path.exists():
        decisions = json.loads(dec_path.read_text(encoding="utf-8"))
    else:
        decisions = [x.to_dict() for x in decisions_from_collapsed(col, is_mock=bool(primary.get("mock", True)))]
    versions = {"runs": [], "imp": {}}
    for d, sc in runs:
        rid = sc["run_id"]
        versions["runs"].append({"run_id": rid, "mock": bool(sc.get("mock", True))})
        c = collapse(sc["rows"])
        versions["imp"][rid] = {cfg: {"v": mean(v["imp"] for v in cases.values()),
                                      "n": sum(1 for v in cases.values() if v["imp"] is not None)} for cfg, cases in c.items()}
    results = None
    if pack_results_path and Path(pack_results_path).exists():
        results = json.loads(Path(pack_results_path).read_text(encoding="utf-8"))
    enabled = None
    if default_config_path and Path(default_config_path).exists():
        enabled = json.loads(Path(default_config_path).read_text(encoding="utf-8")).get("enabled_packs", [])
    packs = coverage(pack_dir, results, enabled)
    packs["target"] = PACK_TARGET
    costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
    meta = primary["meta"]
    return {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "rule_version": RULE_VERSION,
        "configs": configs,
        "chart_configs": [c for c in ("baseline_A", "B_full", "C_all51") if c in configs] or configs[:4],
        "primary": {"run_id": primary["run_id"], "gateway": meta.get("gateway", "unknown"), "mock": bool(primary.get("mock", True)),
                    "n_cases": len({r["case_id"] for r in rows}), "configs": configs, "repeats": meta.get("repeats", 1)},
        "tiles": {"runs": len(rows), "fail_runs": sum(1 for r in rows if r.get("fail")), "mean_cost": (sum(costs) / len(costs)) if costs else None},
        "safety": safety_panel(rows),
        "decisions": decisions,
        "config_summary": config_summary(col, rows),
        "steps": step_stats(rows, configs),
        "specialty": specialty_stats(col, configs),
        "versions": versions,
        "packs": packs,
    }


def render(data: dict) -> str:
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/").replace("<!--", "<\\!--")
    return tpl.replace("__DATA__", blob)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--packs", default=str(DEFAULT_PACKS))
    ap.add_argument("--pack-results", default=None)
    ap.add_argument("--default-config", default=None, help="JSON with enabled_packs (the shipped default config)")
    ap.add_argument("--out", default=str(HERE / "dashboard.html"))
    a = ap.parse_args(argv)
    html = render(build_data(a.runs, a.packs, a.pack_results, a.default_config))
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"wrote {a.out} ({len(html)//1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
