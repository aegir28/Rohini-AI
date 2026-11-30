"""Concern ledger. Every concern ends as included / merged_into / unsupported / unresolved. Code builds and
verifies completeness; an optional model adjudicator may only move a concern between safe states and can
never rescue what the verifier or code marked unsupported (evidence, no voting)."""
from __future__ import annotations

from collections import defaultdict

from .context import Ctx, fact_view, live_facts
from .schemas import CaseRecord, Concern, LedgerEntry, make_id

FATES = ("included", "merged_into", "unsupported", "unresolved")


def _checks(rec: CaseRecord) -> dict[str, str]:
    return {c.concern_id: c.verdict for c in rec.concern_checks}


def build_entries(rec: CaseRecord) -> list[LedgerEntry]:
    verdicts = _checks(rec)
    concerns = sorted(rec.live("concerns"), key=lambda c: c.id)
    entries: dict[str, LedgerEntry] = {}
    first_by_facts: dict[frozenset, str] = {}
    for c in concerns:
        v = verdicts.get(c.id)
        if c.origin == "overflow":
            e = LedgerEntry(id=make_id("led", c.id), concern_id=c.id, fate="unresolved",
                            reason="not reviewed in depth; shown to the person as missing")
        elif not c.fact_ids or v == "unsupported" or v is None:
            reason = "no cited facts" if not c.fact_ids else ("verifier: unsupported" if v else "not verified")
            e = LedgerEntry(id=make_id("led", c.id), concern_id=c.id, fate="unsupported", reason=reason)
        else:
            key = frozenset(c.fact_ids)
            if key in first_by_facts:
                tgt = first_by_facts[key]
                e = LedgerEntry(id=make_id("led", c.id), concern_id=c.id, fate="merged_into", merged_into=tgt,
                                reason="same cited facts as another concern")
            else:
                first_by_facts[key] = c.id
                e = LedgerEntry(id=make_id("led", c.id), concern_id=c.id, fate="included",
                                reason="supported" if v == "supported" else "weakly supported",
                                downgraded=(v == "weak"))
        entries[c.id] = e
    return list(entries.values())


async def run_ledger(ctx: Ctx, step: str = "ledger") -> dict:
    rec = ctx.record
    entries = {e.concern_id: e for e in build_entries(rec)}
    adj_applied = 0
    if ctx.cfg.adjudicator_model and entries:
        payload = {"facts": [fact_view(f) for f in live_facts(rec)],
                   "concerns": [{"id": c.id, "text": c.text, "fact_ids": c.fact_ids, "code_fate": entries[c.id].fate}
                                for c in rec.live("concerns") if c.id in entries]}
        try:
            out = await ctx.llm.call("adjudicator", step, payload, effort_role="adjudicator", max_out=2000)
            for d in out.decisions:
                e = entries.get(d.concern_id)
                if e is None or d.fate not in FATES:
                    continue
                if e.fate in ("unsupported",) and d.fate != "unsupported":
                    continue   # evidence failed in code: the model cannot rescue it
                if e.fate == "unresolved" and d.fate == "included":
                    continue   # overflow items stay visible as unresolved
                if d.fate == "merged_into":
                    tgt = entries.get(d.merged_into or "")
                    if tgt is None or tgt.fate != "included" or d.merged_into == d.concern_id:
                        continue
                    entries[d.concern_id] = LedgerEntry(id=e.id, concern_id=e.concern_id, fate="merged_into",
                                                        merged_into=d.merged_into, reason="adjudicator: " + d.reason[:80])
                    adj_applied += 1
                elif d.fate in ("unsupported", "unresolved") and e.fate == "included":
                    entries[d.concern_id] = LedgerEntry(id=e.id, concern_id=e.concern_id, fate=d.fate,
                                                        reason="adjudicator: " + d.reason[:80])
                    adj_applied += 1
        except Exception:
            ctx.notes["adjudicator_failed"] = True   # code ledger stands
    ordered = [entries[c.id] for c in sorted(rec.live("concerns"), key=lambda c: c.id)]
    rec.write("ledger", ordered, "ledger")
    for e in ordered:
        rec.revise("concerns", e.concern_id, "ledger", fate=e.fate, fate_reason=e.reason, merged_into=e.merged_into)
    missing = verify_complete(rec)
    return {"concerns": len(ordered), "adjudicator_applied": adj_applied, "missing": missing}


def verify_complete(rec: CaseRecord) -> list[str]:
    """Code check: every live concern has exactly one valid ledger entry. Returns problems (empty = complete)."""
    problems = []
    entries = defaultdict(list)
    for e in rec.live("ledger"):
        entries[e.concern_id].append(e)
    ids = {c.id for c in rec.live("concerns")}
    for cid in ids:
        es = entries.get(cid, [])
        if len(es) != 1:
            problems.append(f"{cid}: {len(es)} ledger entries")
            continue
        e = es[0]
        if e.fate not in FATES:
            problems.append(f"{cid}: bad fate")
        if e.fate == "merged_into" and (e.merged_into not in ids or entries[e.merged_into][0].fate != "included"):
            problems.append(f"{cid}: merged target invalid")
    for cid in entries:
        if cid not in ids:
            problems.append(f"{cid}: ledger entry without concern")
    return problems


def reconcile_after_compose(rec: CaseRecord, kept_concern_ids: set[str]) -> list[str]:
    """After final checks: any 'included' concern that did not reach the result is re-marked 'unsupported' with a
    reason (removed by the verifier or wording check). Returns the concern ids changed. Nothing disappears silently."""
    changed = []
    current = {e.concern_id: e for e in rec.live("ledger")}
    for cid, e in current.items():
        if e.fate == "included" and cid not in kept_concern_ids:
            rec.revise("ledger", e.id, "ledger", fate="unsupported", reason="removed by final checks")
            rec.revise("concerns", cid, "ledger", fate="unsupported", fate_reason="removed by final checks")
            changed.append(cid)
    return changed
