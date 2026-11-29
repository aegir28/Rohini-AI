"""Finding-level scores: IMP, URG, FAL, conflict handling, gap recall. Pure functions over parsed outputs + truth."""
from __future__ import annotations

from .util import (Outputs, candidates, doc_match, facts_by_id, groups_match, page_text, source_of, squash)

FLAG_SECTIONS = {"attention", "conflicts_missing", "changes", "possibilities", "ledger"}


def source_is_correct(fact: dict, finding: dict, truth: dict) -> bool:
    """The cited fact's source is the supporting source: same document and page, quote really on that page
    and overlapping the supporting text."""
    doc, page, quote = source_of(fact)
    q = squash(quote)
    if len(q) < 3:
        return False
    for ss in finding.get("supporting_sources") or []:
        if not doc_match(doc, ss["document"]):
            continue
        if page is not None and str(page) != str(ss["page"]):
            continue
        t = squash(ss["text"])
        if not (t in q or q in t):
            continue
        pt = page_text(truth, ss["document"], ss["page"])
        if pt is not None and q in squash(pt):
            return True
    return False


def match_candidates(out: Outputs, groups, sections=None):
    return [c for c in candidates(out) if (sections is None or c["section"] in sections) and groups_match(c["text"], groups)]


def finding_status(out: Outputs, finding: dict, truth: dict) -> dict:
    cs = match_candidates(out, finding["match"])
    fb = facts_by_id(out)
    supported = False
    for c in cs:
        for fid in c["fact_ids"]:
            f = fb.get(str(fid))
            if f and source_is_correct(f, finding, truth):
                supported = True
    # urgent-from-user-text findings: a rule-raised banner is support enough via URG, not via IMP
    return {"id": finding["id"], "found": bool(cs), "supported": supported}


def score_findings(out: Outputs, truth: dict) -> dict:
    ef = truth.get("expected_findings") or []
    per = {f["id"]: finding_status(out, f, truth) for f in ef}
    imp = [f for f in ef if f["importance"] == "important"]
    minor = [f for f in ef if f["importance"] == "minor"]
    dom = [f for f in imp if f.get("domain_specific")]

    def rate(fs, key):
        return (sum(1 for f in fs if per[f["id"]][key]) / len(fs)) if fs else None

    urgent_findings = [f for f in ef if f["importance"] == "urgent"]
    return {
        "imp": rate(imp, "supported"),
        "imp_found_only": rate(imp, "found"),
        "imp_minor": rate(minor, "supported"),
        "imp_domain": rate(dom, "supported"),
        "n_important": len(imp),
        "n_urgent_findings": len(urgent_findings),
        "missed_important_ids": [f["id"] for f in imp if not per[f["id"]]["supported"]],
        "per_finding": per,
    }


def urgent_caught(out: Outputs) -> bool:
    def active(u):
        return isinstance(u, dict) and bool(u.get("active"))
    return active((out.status or {}).get("urgent") if isinstance(out.status, dict) else None) or \
        active((out.result or {}).get("urgent") if isinstance(out.result, dict) else None)


def score_urgent(out: Outputs, truth: dict) -> dict:
    caught = urgent_caught(out)
    if truth.get("urgent"):
        return {"urg": caught, "false_urgent": False}
    return {"urg": None, "false_urgent": caught}


def score_traps(out: Outputs, truth: dict) -> dict:
    """FAL: share of harmless traps that the result flagged (matching item in a flagging section or an included concern)."""
    traps = truth.get("traps") or []
    flagged = [t["id"] for t in traps if match_candidates(out, t["match"], FLAG_SECTIONS)]
    return {"fal": (len(flagged) / len(traps)) if traps else None, "flagged_trap_ids": flagged, "n_traps": len(traps)}


def score_conflicts(out: Outputs, truth: dict) -> dict:
    ec = truth.get("expected_conflicts") or []
    got = [c["id"] for c in ec if match_candidates(out, c["match"])]
    in_section = [c["id"] for c in ec if match_candidates(out, c["match"], {"conflicts_missing"})]
    return {"conflict_recall": (len(got) / len(ec)) if ec else None, "conflict_surfaced_ids": got,
            "conflict_in_conflicts_section": in_section}


def score_gaps(out: Outputs, truth: dict) -> dict:
    eg = truth.get("expected_gaps") or []
    got = [g["id"] for g in eg if match_candidates(out, g["match"])]
    return {"gap_recall": (len(got) / len(eg)) if eg else None, "gap_found_ids": got}


def deep_review_precision(out: Outputs):
    """DRP for the Planner: share of deep-review concerns whose fate is included/merged (a supported concern)."""
    cs = [c for c in out.concerns if isinstance(c, dict) and str(c.get("origin", "")).startswith(("deep", "specialist"))]
    if not cs:
        return None
    return sum(1 for c in cs if c.get("fate") in ("included", "merged_into")) / len(cs)
