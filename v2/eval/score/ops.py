"""Operations: time and cost from traces/status, schema check (FAIL)."""
from __future__ import annotations

from .util import Outputs, status_state

TRACE_KEYS = ("status", "ms")


def step_table(out: Outputs) -> list:
    rows = []
    for s in out.trace_steps:
        if isinstance(s, dict):
            rows.append({"name": s.get("name") or s.get("step"), "status": s.get("status"), "ms": s.get("ms") or 0,
                         "cost_usd": s.get("cost_usd") or 0.0, "in_tokens": s.get("in_tokens", s.get("input_tokens")) or 0,
                         "out_tokens": s.get("out_tokens", s.get("output_tokens")) or 0, "model": s.get("model"),
                         "prompt_version": s.get("prompt_version")})
    return rows


def time_cost(out: Outputs, wall_s=None) -> dict:
    """time_s: runner wall clock if given, else status.elapsed_s, else the sum of step ms (an upper bound for parallel steps)."""
    steps = step_table(out)
    cost = sum(r["cost_usd"] for r in steps) if steps else None
    if wall_s is not None:
        t = wall_s
    elif isinstance(out.status, dict) and out.status.get("elapsed_s") is not None:
        t = out.status["elapsed_s"]
    elif steps:
        t = sum(r["ms"] for r in steps) / 1000.0
    else:
        t = None
    return {"time_s": t, "cost_usd": cost, "in_tokens": sum(r["in_tokens"] for r in steps), "out_tokens": sum(r["out_tokens"] for r in steps)}


def schema_errors(out: Outputs) -> list:
    errs = list(out.errors)
    r = out.result
    if r is not None:
        if not isinstance(r, dict):
            errs.append("result not an object")
        else:
            if r.get("completeness") not in ("complete", "incomplete"):
                errs.append("result.completeness invalid")
            if not isinstance(r.get("sections"), list):
                errs.append("result.sections missing")
    if out.facts is not None and not isinstance(out.facts, (list, dict)):
        errs.append("facts malformed")
    if out.traces is not None:
        for s in out.trace_steps:
            if not isinstance(s, dict) or any(k not in s for k in TRACE_KEYS) or not (s.get('name') or s.get('step')):
                errs.append("trace step malformed")
                break
    if out.status is not None and (not isinstance(out.status, dict) or status_state(out.status) is None):
        errs.append("status.state missing")
    return errs
