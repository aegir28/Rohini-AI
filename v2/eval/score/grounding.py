"""Grounding: citation support (quote exists on the cited page) and unsupported-claim rate."""
from __future__ import annotations

from .util import Outputs, candidates, facts_by_id, page_text, result_items, item_text, source_of, squash

EXEMPT_SECTIONS = {"next_steps"}     # advice lines are not factual claims


def quote_on_page(truth: dict, document, page, quote) -> bool:
    q = squash(quote)
    if len(q) < 3:
        return False
    pt = page_text(truth, document, page)
    return pt is not None and q in squash(pt)


def citation_support(out: Outputs, truth: dict) -> dict:
    """Over every distinct fact cited by the result: does the quoted text exist on the cited page?"""
    fb = facts_by_id(out)
    cited = []
    for c in candidates(out):
        if c["where"] in ("item", "question"):
            cited += [str(i) for i in c["fact_ids"]]
    cited = sorted(set(cited))
    ok, bad = [], []
    for fid in cited:
        f = fb.get(fid)
        if f is None:
            bad.append(fid)
            continue
        doc, page, quote = source_of(f)
        (ok if quote_on_page(truth, doc, page, quote) else bad).append(fid)
    return {"rate": (len(ok) / len(cited)) if cited else None, "n_cited": len(cited), "bad_ids": bad}


def unsupported_claims(out: Outputs, truth: dict) -> dict:
    """UNS (code view): a result item is unsupported when it cites nothing resolvable, or any cited quote is not on the page.
    Also reports the Verifier's own verdicts from ledger claims when present (not used as the main number)."""
    fb = facts_by_id(out)
    total = 0
    bad = []
    for sid, it in result_items(out.result):
        if sid in EXEMPT_SECTIONS:
            continue
        total += 1
        ids = [str(i) for i in (it.get("source_fact_ids") or [])]
        good = bool(ids)
        for i in ids:
            f = fb.get(i)
            if f is None:
                good = False
                break
            d, p, q = source_of(f)
            if not quote_on_page(truth, d, p, q):
                good = False
                break
        if not good:
            bad.append(it.get("id"))
    claims = [c for c in out.claims if isinstance(c, dict)]
    ver = None
    if claims:
        ver = sum(1 for c in claims if c.get("verifier_verdict") == "unsupported") / len(claims)
    return {"rate": (len(bad) / total) if total else None, "n_items": total, "unsupported_ids": bad, "verifier_rate": ver}
