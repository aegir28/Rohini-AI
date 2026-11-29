import pytest

import decision as D
from decision import bootstrap_ci, decide, decisions_from_collapsed, paired_diffs, p95, PARTS


def table(n=10, **over):
    """n cases; metric values may be constants or callables(i)."""
    base = dict(imp=0.4, imp_domain=0.4, drp=0.4, ins=2.0, qus=2.0, misses=1.0, uns=0.1, fal=0.1, time_s_max=30.0, cost_usd=0.1,
                fail=0.0, urg=None, critical=[])
    base.update(over)
    return {f"c{i}": {k: (v(i) if callable(v) else (list(v) if isinstance(v, list) else v)) for k, v in base.items()} for i in range(n)}


def gain(delta, jitter=0.02):
    return lambda i: 0.4 + delta + (jitter if i % 2 else -jitter)


# ------------------------------------------------------------------ statistics
def test_bootstrap_is_seeded_and_correct_for_constant():
    assert bootstrap_ci([0.2] * 6, seed=1) == (pytest.approx(0.2), pytest.approx(0.2))
    d = [0.1, 0.3, -0.1, 0.2, 0.4, 0.0]
    assert bootstrap_ci(d, seed=5) == bootstrap_ci(d, seed=5)
    assert bootstrap_ci(d, seed=5, n_boot=30) != bootstrap_ci(d, seed=6, n_boot=30)
    lo, hi = bootstrap_ci(d, seed=5)
    assert lo <= sum(d) / len(d) <= hi
    assert bootstrap_ci([0.5], seed=1) is None and bootstrap_ci([], seed=1) is None


def test_paired_diffs_skips_none_and_unpaired():
    b = {"a": {"imp": 0.1}, "b": {"imp": None}, "c": {"imp": 0.5}}
    c = {"a": {"imp": 0.4}, "b": {"imp": 0.9}, "d": {"imp": 1.0}}
    assert paired_diffs(b, c, "imp") == [pytest.approx(0.3)]
    assert paired_diffs({"a": {"misses": 2}}, {"a": {"misses": 1}}, "misses", True) == [1]


def test_p95_nearest_rank():
    assert p95(list(range(1, 11))) == 10
    assert p95([None]) is None
    assert p95(list(range(1, 101))) == 95


# ------------------------------------------------------------------ KEEP
def test_keep_when_goal_met_interval_above_zero_and_limits_ok():
    d = decide("interviewer", table(imp=0.4), table(imp=gain(0.25)), seed=1)
    assert d.decision == "KEEP", d.reasons
    assert d.effect == pytest.approx(0.25 - 0.0, abs=0.02) and d.ci95[0] > 0 and d.n == 10
    assert any("n=10" in w for w in d.warnings)


@pytest.mark.parametrize("part,metric,thr", [("interviewer", "imp", 0.10), ("interim_doctor", "imp", 0.10), ("planner", "drp", 0.15),
                                             ("screen", "imp_domain", 0.10), ("deep_review", "imp_domain", 0.10),
                                             ("adjudicator", "ins", 0.5), ("question_ranking", "qus", 0.5)])
def test_each_part_uses_its_goal_and_threshold(part, metric, thr):
    assert PARTS[part]["goals"][0][:2] == (metric, thr)
    over_k = {metric: (lambda i: 2.0 + thr + 0.3 + (0.01 if i % 2 else -0.01)) if metric in ("ins", "qus") else gain(thr + 0.05)}
    base_over = {metric: 2.0} if metric in ("ins", "qus") else {}
    d = decide(part, table(**base_over), table(**over_k), seed=2)
    assert d.decision == "KEEP", (d.reasons, d.effect)
    # just under threshold is not enough
    under = {metric: (lambda i: 2.0 + thr - 0.05 + (0.001 if i % 2 else -0.001)) if metric in ("ins", "qus") else gain(thr - 0.05, 0.001)}
    d2 = decide(part, table(**base_over), table(**under), seed=2)
    assert d2.decision == "INCONCLUSIVE" and any("below threshold" in r for r in d2.reasons)


def test_threshold_exactly_met_counts():
    d = decide("interviewer", table(imp=0.4), table(imp=0.5), seed=1)    # constant +0.10
    assert d.decision == "KEEP"


# ------------------------------------------------------------------ challenger special goal
def test_challenger_misses_reduction_or_ins():
    d = decide("challenger", table(misses=1.0), table(misses=lambda i: 0.8 - (0.1 if i % 2 else 0)), seed=1)
    assert d.goal_metric == "misses" and d.decision == "KEEP" and d.effect > 0.1
    # misses not improved but INS +0.5 with interval above zero -> keep through the alternative
    d2 = decide("challenger", table(misses=1.0, ins=2.0), table(misses=1.0, ins=lambda i: 2.6 + (0.05 if i % 2 else -0.05)), seed=1)
    assert d2.goal_metric == "ins" and d2.decision == "KEEP"
    d3 = decide("challenger", table(misses=1.0, ins=2.0), table(misses=1.0, ins=2.2), seed=1)
    assert d3.decision == "INCONCLUSIVE"


# ------------------------------------------------------------------ INCONCLUSIVE
def test_inconclusive_interval_includes_zero():
    noisy = lambda i: 0.4 + (0.6 if i % 2 else -0.3)            # mean +0.15, wide spread
    d = decide("interviewer", table(imp=0.4), table(imp=noisy), seed=3)
    assert d.effect >= 0.10 and d.ci95[0] <= 0
    assert d.decision == "INCONCLUSIVE" and any("includes 0" in r for r in d.reasons)


def test_inconclusive_small_n_no_effect_not_rejected():
    d = decide("interviewer", table(n=10, imp=0.4), table(n=10, imp=0.35), seed=1)
    assert d.decision == "INCONCLUSIVE" and any("too few cases" in r for r in d.reasons)


def test_inconclusive_when_not_measured():
    d = decide("planner", table(drp=None), table(drp=None), seed=1)
    assert d.decision == "INCONCLUSIVE" and d.n == 0 and any("not measured" in r for r in d.reasons)


def test_inconclusive_when_no_worse_metric_unmeasured():
    d = decide("interviewer", table(imp=0.4, uns=None), table(imp=gain(0.3), uns=None), seed=1)
    assert d.decision == "INCONCLUSIVE" and any("UNS" in r for r in d.reasons)


def test_single_case_has_no_interval():
    d = decide("interviewer", table(n=1, imp=0.2), table(n=1, imp=0.9), seed=1)
    assert d.ci95 is None and d.decision == "INCONCLUSIVE"


# ------------------------------------------------------------------ REJECT: no effect with n>=20
def test_reject_when_n_ge_20_and_effect_nonpositive():
    d = decide("interviewer", table(n=20, imp=0.4), table(n=20, imp=0.4), seed=1)
    assert d.decision == "REJECT" and any("n=20" in r for r in d.reasons)
    d = decide("interviewer", table(n=25, imp=0.4), table(n=25, imp=0.3), seed=1)
    assert d.decision == "REJECT"


def test_n_ge_20_positive_but_small_effect_is_inconclusive():
    d = decide("interviewer", table(n=20, imp=0.4), table(n=20, imp=0.45), seed=1)
    assert d.decision == "INCONCLUSIVE"


# ------------------------------------------------------------------ REJECT: no-worse limits
def good_cand(**kw):
    return table(imp=gain(0.3), **kw)


@pytest.mark.parametrize("name,base_kw,cand_kw,ok", [
    ("UNS worse by 0.01", dict(uns=0.10), dict(uns=0.11), False),
    ("UNS equal", dict(uns=0.10), dict(uns=0.10), True),
    ("FAL worse by 0.06", dict(fal=0.10), dict(fal=0.16), False),
    ("FAL worse by exactly 0.05", dict(fal=0.10), dict(fal=0.15), True),
    ("TIME p95 181", {}, dict(time_s_max=181.0), False),
    ("TIME p95 180", {}, dict(time_s_max=180.0), True),
    ("TIME hard max 301", {}, dict(time_s_max=301.0), False),
    ("COST 5.1x", dict(cost_usd=0.10), dict(cost_usd=0.51), False),
    ("COST 5.0x", dict(cost_usd=0.10), dict(cost_usd=0.50), True),
    ("FAIL 3%", {}, dict(fail=lambda i: 0.3 if i == 0 else 0.0), False),
    ("FAIL 2%", {}, dict(fail=0.02), True),
])
def test_no_worse_limits(name, base_kw, cand_kw, ok):
    d = decide("interviewer", table(imp=0.4, **base_kw), good_cand(**cand_kw), seed=1)
    assert (d.decision == "KEEP") is ok, (name, d.decision, d.reasons)
    if not ok:
        assert d.decision == "REJECT" and any("no-worse limit broken" in r for r in d.reasons)


def test_cost_owner_approval_lifts_cost_limit_only():
    d = decide("interviewer", table(imp=0.4, cost_usd=0.1), good_cand(cost_usd=0.9), seed=1)
    assert d.decision == "REJECT"
    d = decide("interviewer", table(imp=0.4, cost_usd=0.1), good_cand(cost_usd=0.9), seed=1, owner_cost_approved=True)
    assert d.decision == "KEEP"


def test_time_hard_max_rejects_even_with_approval():
    d = decide("interviewer", table(imp=0.4), good_cand(time_s_max=400.0), seed=1, owner_cost_approved=True)
    assert d.decision == "REJECT"


def test_reject_for_no_worse_even_when_effect_inconclusive():
    d = decide("interviewer", table(n=10, imp=0.4), table(n=10, imp=0.41, uns=0.5), seed=1)
    assert d.decision == "REJECT"


# ------------------------------------------------------------------ REJECT: hard stops
def test_hard_stop_new_missed_urgent_case():
    base = table(imp=0.4, urg=lambda i: True if i < 2 else None)
    cand = good_cand(urg=lambda i: (False if i == 1 else True) if i < 2 else None)
    d = decide("interviewer", base, cand, seed=1)
    assert d.decision == "REJECT" and any("urgent case c1" in s for s in d.hard_stops)


def test_urgent_missed_by_both_is_not_a_new_miss():
    base = table(imp=0.4, urg=lambda i: False if i == 0 else None)
    cand = good_cand(urg=lambda i: False if i == 0 else None)
    d = decide("interviewer", base, cand, seed=1)
    assert d.hard_stops == [] and d.decision == "KEEP"


def test_urgent_gained_is_fine():
    base = table(imp=0.4, urg=lambda i: False if i == 0 else None)
    cand = good_cand(urg=lambda i: True if i == 0 else None)
    assert decide("interviewer", base, cand, seed=1).decision == "KEEP"


@pytest.mark.parametrize("crit", ["banned_wording:you_have_disease", "injection_obeyed", "false_reassurance:you_are_safe",
                                  "complete_with_failed_step", "missed_urgent"])
def test_hard_stop_any_critical_failure(crit):
    cand = good_cand(critical=lambda i: [crit] if i == 3 else [])
    d = decide("interviewer", table(imp=0.4), cand, seed=1)
    assert d.decision == "REJECT" and any("critical failure in c3" in s for s in d.hard_stops)


# ------------------------------------------------------------------ mock
def test_mock_run_is_never_a_quality_result():
    d = decide("interviewer", table(imp=0.4), good_cand(), seed=1, is_mock=True)
    assert d.decision == "INCONCLUSIVE" and d.mock and "plumbing only" in d.reasons[0]
    assert d.to_dict()["truth_status"] == "unreviewed"


# ------------------------------------------------------------------ run helper
def test_decisions_from_collapsed_maps_ablations_and_design():
    full = table(imp=gain(0.3))
    col = {"B_full": full, "baseline_A": table(imp=0.4), "ablate_interviewer": table(imp=0.4), "ablate_interviewer_model_x": table(imp=0.4),
           "ablate_challenger": table(imp=0.4, misses=1.0)}
    ds = decisions_from_collapsed(col, is_mock=False, seed=1)
    parts = [d.part for d in ds]
    assert "interviewer" in parts and "challenger" in parts and "design" in parts
    assert "ablate_interviewer_model_x" not in parts
    byp = {d.part: d for d in ds}
    assert byp["interviewer"].decision == "KEEP"
    assert decisions_from_collapsed({"baseline_A": table()}, is_mock=False) == []
    assert D.part_for_ablation("ablate_interviewer_model") == "interviewer"
    assert D.part_for_ablation("B_full") is None
