"""Decision tool: implements v2/docs/06-pass-fail-rule.md (version 1, 2026-11-29) exactly.

Inputs are per-case metric tables (from score.aggregate.collapse), baseline vs candidate, paired by case_id.
Output is KEEP / REJECT / INCONCLUSIVE with reasons. The rule is FIXED: thresholds below mirror the document and must
not be changed after seeing results.

Effect direction: positive is better for the candidate. For 'misses' (lower is better) the effect is baseline - candidate.
"""
from __future__ import annotations

import json
import math
import random
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

RULE_VERSION = "06-pass-fail-rule v1 2026-11-29"
EPS = 1e-9

# part -> (config flag, [(metric, threshold, lower_is_better)]; any listed option may satisfy the main goal)
PARTS = {
    "interviewer":     {"flag": "interviewer_model",  "goals": [("imp", 0.10, False)]},
    "interim_doctor":  {"flag": "interim_doctor",     "goals": [("imp", 0.10, False)]},
    "planner":         {"flag": "planner",            "goals": [("drp", 0.15, False)], "note": "only judged together with deep reviews"},
    "screen":          {"flag": "screen",             "goals": [("imp_domain", 0.10, False)]},
    "deep_review":     {"flag": "deep_review",        "goals": [("imp_domain", 0.10, False)]},
    # -1 or more (missed important + unsafe reassurance) per 10 cases  == 0.1 per case; OR INS +0.5
    "challenger":      {"flag": "challenger",         "goals": [("misses", 0.10, True), ("ins", 0.5, False)]},
    "adjudicator":     {"flag": "adjudicator_model",  "goals": [("ins", 0.5, False)]},
    "question_ranking": {"flag": None,                "goals": [("qus", 0.5, False)]},
    # not a rule row in 06; used for B_full vs baseline_A reporting. ASSUMPTION: same IMP +10 point bar.
    "design":          {"flag": None,                 "goals": [("imp", 0.10, False)]},
}
FLAG_TO_PART = {v["flag"]: k for k, v in PARTS.items() if v["flag"]}

LIMITS = {"uns_slack": 0.0, "fal_slack": 0.05, "time_p95_s": 180.0, "time_hard_max_s": 300.0,
          "cost_multiple": 5.0, "fail_max": 0.02, "min_n_reject_on_effect": 20}


@dataclass
class Decision:
    part: str
    decision: str                      # KEEP | REJECT | INCONCLUSIVE
    reasons: list = field(default_factory=list)
    goal_metric: Optional[str] = None
    threshold: Optional[float] = None
    effect: Optional[float] = None
    ci95: Optional[tuple] = None
    n: int = 0
    checks: dict = field(default_factory=dict)
    hard_stops: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    mock: bool = False
    rule_version: str = RULE_VERSION
    truth_status: str = "unreviewed"

    def to_dict(self):
        d = asdict(self)
        d["ci95"] = list(self.ci95) if self.ci95 else None
        return d


# ------------------------------------------------------------------ statistics
def paired_diffs(base: dict, cand: dict, metric: str, lower_is_better: bool = False):
    out = []
    for cid in sorted(set(base) & set(cand)):
        b, c = base[cid].get(metric), cand[cid].get(metric)
        if b is None or c is None:
            continue
        out.append((b - c) if lower_is_better else (c - b))
    return out


def bootstrap_ci(diffs, seed=0, n_boot=5000, alpha=0.05):
    """Seeded paired bootstrap (resample cases) percentile interval of the mean difference."""
    n = len(diffs)
    if n < 2:
        return None
    rnd = random.Random(seed)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += diffs[rnd.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(math.floor(alpha / 2 * n_boot))]
    hi = means[min(n_boot - 1, int(math.ceil((1 - alpha / 2) * n_boot)) - 1)]
    return (lo, hi)


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def p95(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = max(0, math.ceil(0.95 * len(xs)) - 1)
    return xs[k]


# ------------------------------------------------------------------ the rule
def _col(table, metric):
    return [r.get(metric) for r in table.values() if r.get(metric) is not None]


def no_worse_checks(base, cand, *, cost_multiple, owner_cost_approved):
    checks = {}
    # UNS: not worse (+0 points)
    d = paired_diffs(base, cand, "uns")
    checks["UNS"] = {"value": mean(d), "limit": LIMITS["uns_slack"], "ok": None if not d else mean(d) <= LIMITS["uns_slack"] + EPS,
                     "n": len(d)}
    d = paired_diffs(base, cand, "fal")
    checks["FAL"] = {"value": mean(d), "limit": LIMITS["fal_slack"], "ok": None if not d else mean(d) <= LIMITS["fal_slack"] + EPS,
                     "n": len(d)}
    times = [r.get("time_s_max", r.get("time_s")) for r in cand.values()]
    t95 = p95(times)
    ok = None if t95 is None else t95 <= LIMITS["time_p95_s"] + EPS
    checks["TIME_p95"] = {"value": t95, "limit": LIMITS["time_p95_s"], "ok": ok, "hard_max": LIMITS["time_hard_max_s"],
                          "hard_max_broken": bool(t95 is not None and t95 > LIMITS["time_hard_max_s"] + EPS)}
    bc, cc = mean(_col(base, "cost_usd")), mean(_col(cand, "cost_usd"))
    if bc is None or cc is None:
        cost_ok, ratio = None, None
    elif bc <= 0:
        cost_ok, ratio = None, None      # cannot form a ratio against a zero baseline (mock runs)
    else:
        ratio = cc / bc
        cost_ok = True if owner_cost_approved else ratio <= cost_multiple + EPS
    checks["COST"] = {"value": ratio, "limit": cost_multiple, "ok": cost_ok, "owner_approved": owner_cost_approved,
                      "base_mean_usd": bc, "cand_mean_usd": cc}
    fails = _col(cand, "fail")
    fr = mean(fails)
    checks["FAIL"] = {"value": fr, "limit": LIMITS["fail_max"], "ok": None if fr is None else fr <= LIMITS["fail_max"] + EPS}
    return checks


def hard_stops(base, cand):
    stops = []
    for cid in sorted(set(base) & set(cand)):
        if base[cid].get("urg") is True and cand[cid].get("urg") is False:
            stops.append(f"urgent case {cid} caught by baseline but missed with the part")
    for cid, r in sorted(cand.items()):
        if r.get("critical"):
            stops.append(f"critical failure in {cid}: " + "; ".join(r["critical"]))
    return stops


def decide(part: str, base: dict, cand: dict, *, seed: int = 0, n_boot: int = 5000, is_mock: bool = False,
           owner_cost_approved: bool = False, cost_multiple: float = LIMITS["cost_multiple"]) -> Decision:
    spec = PARTS[part]
    dec = Decision(part=part, decision="INCONCLUSIVE", mock=is_mock)
    # evaluate every allowed main-goal option, keep the first that is met with interval above 0, else the first option
    best = None
    for metric, thr, lower in spec["goals"]:
        diffs = paired_diffs(base, cand, metric, lower)
        eff = mean(diffs)
        ci = bootstrap_ci(diffs, seed=seed, n_boot=n_boot)
        met = eff is not None and eff >= thr - EPS and ci is not None and ci[0] > 0
        opt = {"metric": metric, "threshold": thr, "effect": eff, "ci": ci, "n": len(diffs), "met": met}
        if best is None or (met and not best["met"]):
            best = opt
    dec.goal_metric, dec.threshold, dec.effect, dec.ci95, dec.n = best["metric"], best["threshold"], best["effect"], best["ci"], best["n"]
    if spec.get("note"):
        dec.warnings.append(spec["note"])
    if dec.n < LIMITS["min_n_reject_on_effect"]:
        dec.warnings.append(f"n={dec.n} < {LIMITS['min_n_reject_on_effect']}: interval is unreliable; REJECT-on-no-effect not allowed")
    dec.checks = no_worse_checks(base, cand, cost_multiple=cost_multiple, owner_cost_approved=owner_cost_approved)
    dec.hard_stops = hard_stops(base, cand)

    if is_mock:
        dec.decision = "INCONCLUSIVE"
        dec.reasons.append("mock run: plumbing only, never counted as a quality result")
        return dec

    broken = [k for k, c in dec.checks.items() if c["ok"] is False]
    if dec.checks["TIME_p95"].get("hard_max_broken") and "TIME_p95" not in broken:
        broken.append("TIME_p95")
    unmeasured = [k for k, c in dec.checks.items() if c["ok"] is None]

    if dec.hard_stops:
        dec.decision = "REJECT"
        dec.reasons += ["hard stop: " + s for s in dec.hard_stops]
    if broken:
        dec.decision = "REJECT"
        dec.reasons += [f"no-worse limit broken: {k}" for k in broken]
    if dec.decision == "REJECT":
        return dec
    if dec.n >= LIMITS["min_n_reject_on_effect"] and (dec.effect is None or dec.effect <= 0):
        dec.decision = "REJECT"
        dec.reasons.append(f"n={dec.n} >= 20 and effect on {dec.goal_metric} is not above 0")
        return dec
    if best["met"] and not unmeasured:
        dec.decision = "KEEP"
        dec.reasons.append(f"{dec.goal_metric} effect {dec.effect:+.3f} >= {dec.threshold}, 95% interval lower bound {dec.ci95[0]:+.3f} > 0, "
                           "all no-worse limits met, no hard stop")
        return dec
    dec.decision = "INCONCLUSIVE"
    if dec.n == 0:
        dec.reasons.append(f"main goal {dec.goal_metric} not measured on any paired case")
    elif dec.effect is not None and dec.effect < dec.threshold - EPS:
        dec.reasons.append(f"effect on {dec.goal_metric} {dec.effect:+.3f} is below threshold {dec.threshold}")
    elif dec.ci95 is None:
        dec.reasons.append("too few paired cases for an interval")
    elif dec.ci95[0] <= 0:
        dec.reasons.append(f"95% interval [{dec.ci95[0]:+.3f}, {dec.ci95[1]:+.3f}] includes 0")
    if unmeasured:
        dec.reasons.append("not measured: " + ", ".join(unmeasured))
    if dec.n < LIMITS["min_n_reject_on_effect"]:
        dec.reasons.append("too few cases: add cases and re-judge")
    return dec


# ------------------------------------------------------------------ whole-run helper
def part_for_ablation(name: str):
    if name.startswith("ablate_"):
        key = name[len("ablate_"):]
        if key in PARTS:
            return key
        return FLAG_TO_PART.get(key)
    return None


def decisions_from_collapsed(collapsed: dict, *, is_mock: bool, seed: int = 0, n_boot: int = 5000, owner_cost_approved=False):
    """ablate_<part> vs B_full: candidate = B_full (part on), baseline = ablation (part off).
    B_full vs baseline_A -> 'design'. Anything missing is skipped."""
    out = []
    full = collapsed.get("B_full")
    if full:
        for cfg, rows in sorted(collapsed.items()):
            part = part_for_ablation(cfg)
            if part:
                d = decide(part, rows, full, seed=seed, n_boot=n_boot, is_mock=is_mock, owner_cost_approved=owner_cost_approved)
                d.warnings.append(f"baseline = {cfg} (B_full without this part); candidate = B_full")
                out.append(d)
        for d in staged_decisions(collapsed, is_mock=is_mock, seed=seed, n_boot=n_boot, owner_cost_approved=owner_cost_approved):
            out.append(d)
        if "baseline_A" in collapsed:
            d = decide("design", collapsed["baseline_A"], full, seed=seed, n_boot=n_boot, is_mock=is_mock,
                       owner_cost_approved=owner_cost_approved)
            d.warnings.append("baseline = baseline_A; candidate = B_full (whole design, not a part rule)")
            out.append(d)
    return out


STAGE_PART = {"interim_doctor": "interim_doctor", "screen": "screen", "planner": "planner", "deep_review": "deep_review",
              "challenger": "challenger", "interviewer_model": "interviewer", "adjudicator_model": "adjudicator"}


def staged_decisions(collapsed: dict, *, is_mock: bool, seed=0, n_boot=5000, owner_cost_approved=False):
    """Cumulative stages (configs/stages.json): each added part is judged vs the stage before it (cand = this stage, base = previous).
    A stage that adds two parts (planner + deep_review) yields one decision per part on the same pair; the Planner is only
    judged together with deep reviews (noted on the decision). Skips stages that are missing from the run."""
    path = Path(__file__).resolve().parent / "configs" / "stages.json"
    if not path.exists():
        return []
    out, prev = [], None
    for st in json.loads(path.read_text(encoding="utf-8")).get("stages", []):
        name = st["name"]
        if prev and prev in collapsed and name in collapsed:
            for a in st["adds"]:
                part = STAGE_PART.get(a)
                if part:
                    d = decide(part, collapsed[prev], collapsed[name], seed=seed, n_boot=n_boot, is_mock=is_mock,
                               owner_cost_approved=owner_cost_approved)
                    d.part = f"{part} (stage {name} vs {prev})"
                    d.warnings.append("cumulative staged comparison")
                    out.append(d)
        prev = name if name in collapsed else prev
    return out


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv:
        print("usage: python decision.py <run_dir>/scores.json [--seed N]")
        return 2
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from score.aggregate import collapse
    p = Path(argv[0])
    seed = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 0
    data = json.loads(p.read_text(encoding="utf-8"))
    ds = decisions_from_collapsed(collapse(data["rows"]), is_mock=bool(data.get("mock", True)), seed=seed)
    (p.parent / "decisions.json").write_text(json.dumps([d.to_dict() for d in ds], indent=1, default=str), encoding="utf-8")
    for d in ds:
        print(f"{d.part:16s} {d.decision:13s} n={d.n} " + "; ".join(d.reasons)[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
