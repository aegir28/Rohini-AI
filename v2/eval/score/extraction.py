"""Extraction precision / recall of facts (value, unit, date, source). Pure functions."""
from __future__ import annotations

import re

from .util import doc_match, source_of, squash

STRUCTURED = ("lab_value", "medicine")


def _num(x):
    try:
        return float(str(x).replace(",", "").strip().rstrip("%"))
    except ValueError:
        return None


def _unit(u):
    u = squash(u).replace(" ", "").replace("µ", "u").replace("μ", "u")
    return u


def values_equal(a, b) -> bool:
    na, nb = _num(a), _num(b)
    if nb is None and na is not None and isinstance(b, str):      # "50 mg" vs 50
        m = re.match(r"\s*([\d.,]+)", b)
        nb = _num(m.group(1)) if m else None
    if na is not None and nb is not None:
        return abs(na - nb) <= 1e-6 * max(1.0, abs(na))
    sa, sb = squash(a), squash(b)
    return bool(sa) and bool(sb) and (sa in sb or sb in sa)


def names_match(truth_fact: dict, name: str) -> bool:
    n = squash(name)
    if not n:
        return False
    for cand in [truth_fact.get("name")] + list(truth_fact.get("aliases") or []):
        c = squash(cand)
        if c and (c in n or n in c):
            return True
    return False


def fact_matches(truth_fact: dict, fact: dict) -> bool:
    """A backend fact matches a truth fact when name, value, unit (if truth has one), date (if both) and document agree."""
    if not names_match(truth_fact, fact.get("name")):
        return False
    if not values_equal(truth_fact.get("value"), fact.get("value")):
        return False
    tu = _unit(truth_fact.get("unit"))
    fu = _unit(fact.get("unit"))
    if tu and fu != tu:
        # real backend writes medicine doses as value "50 mg" with no unit field: accept when the unit is inside the value
        if fu or tu not in _unit(fact.get("value")):
            return False
    td, fd = truth_fact.get("date"), fact.get("date")
    if td and fd and str(td)[:10] != str(fd)[:10]:
        return False
    doc, _page, _q = source_of(fact)
    tdoc = (truth_fact.get("source") or {}).get("document")
    if doc is not None and tdoc and not doc_match(doc, tdoc):
        return False
    return True


def score_extraction(truth_facts: list, facts: list, structured_only: bool = True, include_vision: bool = True) -> dict:
    """recall = truth facts found / truth facts; precision = backend facts matching some truth fact / backend facts.
    Precision is measured against the *listed* truth only, so extra true facts lower it (a lower bound).
    include_vision=False restricts truth to text-layer documents (for runs without a vision reader)."""
    kinds = STRUCTURED if structured_only else None
    tf = [t for t in truth_facts if (kinds is None or t.get("kind") in kinds) and (include_vision or not t.get("needs_vision"))]
    ff = [f for f in facts if isinstance(f, dict) and (kinds is None or f.get("kind") in kinds)]
    found = [t["id"] for t in tf if any(fact_matches(t, f) for f in ff)]
    matched_backend = sum(1 for f in ff if any(fact_matches(t, f) for t in tf))
    return {
        "recall": (len(found) / len(tf)) if tf else None,
        "precision": (matched_backend / len(ff)) if ff else (None if not tf else 0.0),
        "n_truth": len(tf), "n_extracted": len(ff), "found_ids": found,
        "missed_ids": [t["id"] for t in tf if t["id"] not in found],
    }
