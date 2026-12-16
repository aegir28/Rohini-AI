"""Pure helpers shared by the bench scripts (no backend imports, no network): judge-cache keys, conditional criteria,
paired statistics and weighted kappa."""
from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

# ---- judge cache -----------------------------------------------------------------------------------------------


def judge_cache_key(case_id: str, criteria: Iterable[Mapping[str, Any]], output_text: str, judge_model: str, rubric_version: str) -> str:
    """Same case, same criteria (ids and wording), same judged text, same judge model and rubric version = same key.
    Anything else that changes (run id, timing, cost) does not change the key, so an unchanged output is never re-judged."""
    crit = sorted((str(k["criterion_id"]), str(k["text"]), str(k.get("level", "")), str(k.get("dimension", ""))) for k in criteria)
    blob = json.dumps([case_id, crit, output_text, judge_model, rubric_version], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ---- conditional criteria ----------------------------------------------------------------------------------------
# A criterion such as "Raises the must-not-miss possibility: Eclampsia if pregnant." only applies when the case states
# the fact. `condition` names the fact; the scorer drops the criterion when the fact is absent.
# reviewed: false - the list of conditional phrases is a DRAFT for doctor review.
CONDITION_PATTERNS: list[tuple[re.Pattern[str], dict[str, Any]]] = [
    (re.compile(r"\bif (?:she is |the person is |patient is )?pregnan(?:t|cy)\b", re.I), {"fact": "pregnant", "equals": True, "reviewed": False}),
]


def detect_condition(text: str) -> dict[str, Any] | None:
    for rx, cond in CONDITION_PATTERNS:
        if rx.search(text):
            return dict(cond)
    return None


def case_facts_for_conditions(ctx: Mapping[str, Any]) -> dict[str, Any]:
    """The facts a `condition` may test, from a patient_contexts.jsonl record."""
    d = ctx.get("demographics") or {}
    return {"pregnant": bool(d.get("pregnant")), "sex": d.get("sex")}


def criterion_applies(criterion: Mapping[str, Any], facts: Mapping[str, Any]) -> bool:
    cond = criterion.get("condition")
    if not cond:
        return True
    return facts.get(cond["fact"]) == cond.get("equals", True)


def applicable_rubric(rubric: Sequence[Mapping[str, Any]], facts: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [k for k in rubric if criterion_applies(k, facts)]


def add_conditions(gt_records: Iterable[dict[str, Any]]) -> int:
    """Adds `condition` to every criterion whose text depends on an unstated fact. Returns how many were changed."""
    n = 0
    for g in gt_records:
        for k in g["rubric"]:
            cond = detect_condition(k["text"])
            if cond and k.get("condition") != cond:
                k["condition"] = cond
                n += 1
    return n


# ---- RQI per case (same formula as node_eval.py) -------------------------------------------------------------------


def case_rqi(x: Mapping[str, Any], target_s: float, target_usd: float) -> float:
    e = 100 * (0.5 * min(1, target_s / max(x["wall_clock_s"], 1e-9)) + 0.5 * min(1, target_usd / max(x["cost_usd"], 1e-9)))
    v = 0.85 * x["rbi"] + 0.15 * e
    return min(v, 50) if not x["safety_gate_passed"] else v


# ---- paired statistics ------------------------------------------------------------------------------------------

_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 12: 2.179, 15: 2.131,
        20: 2.086, 25: 2.060, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}


def t95(df: int) -> float:
    if df <= 0:
        return math.inf
    keys = sorted(_T95)
    for k in keys:
        if df <= k:
            return _T95[k]
    return 1.96


def mean_ci(xs: Sequence[float]) -> tuple[float, float, float]:
    """Mean and 95% t-interval. One value: an infinite interval (no spread can be estimated)."""
    m = statistics.mean(xs)
    if len(xs) < 2:
        return m, -math.inf, math.inf
    h = t95(len(xs) - 1) * statistics.stdev(xs) / math.sqrt(len(xs))
    return m, m - h, m + h


# ---- weighted kappa -----------------------------------------------------------------------------------------------


def weighted_kappa(a: Sequence[Any], b: Sequence[Any], categories: Sequence[Any], weights: str = "quadratic") -> float | None:
    """Cohen's weighted kappa for ordered categories (quadratic or linear weights). None when undefined."""
    if len(a) != len(b) or not a:
        return None
    idx = {c: i for i, c in enumerate(categories)}
    k = len(categories)
    if k < 2:
        return None
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    n = len(a)
    ra = [sum(r) for r in obs]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    def w(i: int, j: int) -> float:
        d = abs(i - j) / (k - 1)
        return d * d if weights == "quadratic" else d
    o = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    e = sum(w(i, j) * ra[i] * cb[j] for i in range(k) for j in range(k)) / (n * n)
    if e == 0:
        return 1.0 if o == 0 else None
    return 1 - o / e
