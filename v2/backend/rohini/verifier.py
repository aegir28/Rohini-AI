"""Evidence Verifier: fresh context per claim + code checks of ids, numbers, units, dates and quote-on-page.
Cannot be switched off. At most ONE repair per claim. A model verdict can only make a result WORSE than the code
checks, never better. Unsupported claims are removed, weak ones downgraded."""
from __future__ import annotations

import re
from typing import Iterable

from . import extract, units
from .context import Ctx, fact_view
from .injection import wrap_document
from .readers import quote_on_page
from .texts import neutral_note
from .safety import lint_text
from .schemas import CaseRecord, ConcernCheck, Fact, make_id

NUM_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?:\s*(%|[A-Za-zµμ][A-Za-z0-9µμ^]*(?:/[A-Za-z0-9^µμ.]+)*))?")
_UNIT_WORDS = {u.lower() for u in units.KNOWN_UNIT_TOKENS}
_DATE_SPANS = [extract._DATE_ISO, extract._DATE_DMY, extract._DATE_TXT]
SMALL_INT_OK = 5


def _strip_dates(text: str) -> tuple[str, list[str]]:
    dates = extract.find_dates(text)
    for rx in _DATE_SPANS:
        text = rx.sub(" ", text)
    return text, dates


def _fact_numbers(f: Fact) -> set[float]:
    nums: set[float] = set()
    blobs = [f.value or "", f.ref_range or "", f.extra.get("dose", ""), f.extra.get("frequency", "")]
    blobs += [r.exact_text for r in f.source_refs]
    for b in blobs:
        b, _ = _strip_dates(b)
        for m in re.finditer(r"\d+(?:\.\d+)?", b):
            nums.add(float(m.group()))
    v = units.to_float(f.value)
    if f.kind == "lab_value" and v is not None:
        cv, _cu, ok = units.convert(f.name, v, f.unit)
        if ok:
            nums.add(round(cv, 4))
    return nums


def _to_unit(f: Fact, v: float, target: str) -> float | None:
    """Value of fact f expressed in `target` unit (via canonical), or None if not convertible."""
    cv, cu, ok = units.convert(f.name, v, f.unit)
    if not ok:
        return None
    if cu == target:
        return cv
    key = units.canonical_name(f.name)
    entry = units._ANALYTES.get(key)
    if not entry:
        return None
    for uk, (fac, off) in entry[2].items():
        if units.normalise_unit(uk) == target or units._UNIT_CANON.get(uk) == target:
            return (cv - off) / fac if fac else None
    return None


def _fact_dates(f: Fact) -> set[str]:
    ds = {f.date} if f.date else set()
    for r in f.source_refs:
        ds.update(extract.find_dates(r.exact_text))
    return ds


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 0.02 * max(abs(a), abs(b), 1e-9) or abs(a - b) < 1e-9


def code_check(record: CaseRecord, text: str, cited_ids: Iterable[str]) -> list[str]:
    """Return failure codes (empty = passes). Pure code, no model."""
    reasons: list[str] = []
    cited = list(dict.fromkeys(cited_ids))
    if not cited:
        return ["no_citation"]
    by_id = {f.id: f for f in record.facts if "@v" not in f.id}
    facts: list[Fact] = []
    for i in cited:
        f = by_id.get(i)
        if f is None or f.status == "rejected":
            reasons.append("unknown_fact_id")
        else:
            facts.append(f)
    if not facts:
        return reasons or ["unknown_fact_id"]
    pages = {(p.document_id, p.page): p.text for p in record.pages}
    for f in facts:
        if not f.source_refs:
            reasons.append("no_source")
            continue
        sr = f.source_refs[0]
        if not quote_on_page(sr.exact_text, pages.get((sr.document_id, sr.page), "")):
            reasons.append("quote_not_on_page")
    # numbers / units
    body, claim_dates = _strip_dates(text)
    allowed: set[float] = set()
    for f in facts:
        allowed |= _fact_numbers(f)
    for m in NUM_RE.finditer(body):
        num = float(m.group(1))
        unit = (m.group(2) or "")
        has_unit = bool(unit) and (unit.lower() in _UNIT_WORDS or unit == "%")
        if not has_unit and num == int(num) and 0 <= num <= SMALL_INT_OK and "." not in m.group(1):
            continue
        if has_unit:
            cu = units.normalise_unit(unit)
            ok_unit = False
            number_seen = False
            for f in facts:
                v = units.to_float(f.value)
                if f.unit and units.normalise_unit(f.unit) == cu:
                    if any(_close(num, a) for a in _fact_numbers(f)):
                        ok_unit = True
                    number_seen = number_seen or any(_close(num, a) for a in _fact_numbers(f))
                elif v is not None and f.kind == "lab_value":
                    for tgt in (cu,):
                        cv = _to_unit(f, v, tgt)
                        if cv is not None and _close(num, cv):
                            ok_unit = number_seen = True
                if not f.unit and f.kind == "medicine" and cu in ("mg", "mcg", "g", "ml") and \
                        any(_close(num, a) for a in _fact_numbers(f)):
                    ok_unit = number_seen = True
            if not ok_unit:
                reasons.append("unit_mismatch" if any(_close(num, a) for a in allowed) else "number_not_in_sources")
            continue
        if not any(_close(num, a) for a in allowed):
            reasons.append("number_not_in_sources")
    # dates
    if claim_dates:
        allowed_dates: set[str] = set()
        for f in facts:
            allowed_dates |= _fact_dates(f)
        for d in claim_dates:
            if d not in allowed_dates:
                reasons.append("date_not_in_sources")
    return sorted(set(reasons))


def _cited_view(record: CaseRecord, ids: list[str]) -> list[dict]:
    by_id = {f.id: f for f in record.facts if "@v" not in f.id}
    out = []
    for i in dict.fromkeys(ids):
        f = by_id.get(i)
        if f:
            d = fact_view(f)
            d["source_text"] = wrap_document("src", 0, f.source_refs[0].exact_text if f.source_refs else "")
            out.append(d)
    return out


async def _model_verdict(ctx: Ctx, step: str, text: str, ids: list[str]) -> tuple[str, list[str]]:
    """Fresh context: only the claim and its cited facts/sources. No other record content."""
    payload = {"claim_text": text, "cited_facts": _cited_view(ctx.record, ids)}
    out = await ctx.llm.call("verify", step, payload, effort_role="verifier", max_out=500)
    return out.verdict, list(out.reasons)


_RANK = {"supported": 0, "weak": 1, "unsupported": 2}


def _worst(a: str, b: str) -> str:
    return a if _RANK[a] >= _RANK[b] else b


async def judge(ctx: Ctx, step: str, text: str, ids: list[str], known_meds: list[str]) -> tuple[str, list[str]]:
    """Code checks first; model verdict may only worsen. Banned wording is unsupported."""
    codes = code_check(ctx.record, text, ids)
    verdict = "supported" if not codes else "unsupported"
    reasons = list(codes)
    if lint_text(text, known_meds):
        verdict, reasons = "unsupported", reasons + ["banned_wording"]
    if verdict == "supported":
        by_id = {f.id: f for f in ctx.record.facts if "@v" not in f.id}
        if any(by_id[i].status == "uncertain" for i in ids if i in by_id):
            verdict, reasons = "weak", reasons + ["unconfirmed_read"]     # rests on a read the person has not confirmed
    if verdict != "unsupported":
        try:
            mv, mr = await _model_verdict(ctx, step, text, ids)
            verdict = _worst(verdict, mv)
            reasons += mr
        except Exception:
            verdict = _worst(verdict, "weak")   # a verifier that could not run never upgrades anything
            reasons.append("verifier_model_failed")
    return verdict, reasons


async def _repair(ctx: Ctx, step: str, text: str, ids: list[str]) -> str:
    payload = {"claim_text": text, "cited_facts": _cited_view(ctx.record, ids)}
    out = await ctx.llm.call("verify_repair", step, payload, effort_role="verifier", max_out=600)
    return out.text.strip()


def neutral_for(record: CaseRecord, lang: str, ids: list[str]) -> str | None:
    """Fixed wording for a finding whose model sentence had banned wording: the finding is never deleted."""
    for i in ids:
        f = next((x for x in record.facts if x.id == i and "@v" not in x.id and x.status != "rejected"), None)
        if f is not None:
            return neutral_note(lang, f.name, f.value, f.unit)
    return None


def known_medicines(record: CaseRecord) -> list[str]:
    return [m.name_as_written for m in record.live("medicines")]


async def verify_concerns(ctx: Ctx, step: str = "verify") -> dict[str, int]:
    """Check every live concern (as a claim). At most one repair. Writes ConcernCheck per concern."""
    rec = ctx.record
    meds = known_medicines(rec)
    counts = {"supported": 0, "weak": 0, "unsupported": 0, "repaired": 0}
    checks = []
    for c in rec.live("concerns"):
        if c.origin == "overflow":
            continue   # no facts to verify; the ledger keeps it 'unresolved'
        verdict, reasons = await judge(ctx, step, c.text, c.fact_ids, meds)
        repaired, new_text = False, None
        if "banned_wording" in reasons and c.fact_ids:
            neutral = neutral_for(rec, ctx.language, c.fact_ids)
            if neutral:
                v2, r2 = await judge(ctx, step, neutral, c.fact_ids, meds)
                if v2 != "unsupported":
                    verdict, reasons, new_text = v2, r2 + ["banned_wording_replaced"], neutral
        if verdict != "supported" and new_text is None and c.fact_ids and "banned_wording" not in reasons:
            try:
                cand = await _repair(ctx, step, c.text, c.fact_ids)
            except Exception:
                cand = ""
            if cand:
                v2, r2 = await judge(ctx, step, cand, c.fact_ids, meds)
                repaired = True
                if _RANK[v2] < _RANK[verdict]:
                    verdict, reasons, new_text = v2, r2, cand
        counts[verdict] += 1
        counts["repaired"] += int(repaired)
        checks.append(ConcernCheck(id=make_id("chk", c.id), concern_id=c.id, verdict=verdict, reasons=reasons,
                                   repaired=repaired, repaired_text=new_text))
    rec.write("concern_checks", checks, "verifier")
    return counts


async def verify_claims(ctx: Ctx, step: str = "final_checks") -> dict[str, int]:
    """Final wording/translation check on composed claims: fresh-context verdict + code checks + lint.
    Unsupported -> removed; weak -> downgraded (kept, flagged). At most one repair per claim."""
    rec = ctx.record
    meds = known_medicines(rec)
    counts = {"supported": 0, "weak": 0, "unsupported": 0, "repaired": 0}
    for cl in list(rec.live("claims")):
        if cl.verifier_verdict is not None:
            continue                                  # already judged (second pass only judges new fallbacks)
        if cl.kind == "code_note":
            if lint_text(cl.text, meds):
                rec.revise("claims", cl.id, "verifier", verifier_verdict="unsupported", action="remove",
                           reasons=["banned_wording"])
                counts["unsupported"] += 1
            else:
                rec.revise("claims", cl.id, "verifier", verifier_verdict="supported", action="keep")
                counts["supported"] += 1
            continue
        verdict, reasons = await judge(ctx, step, cl.text, cl.cited_ids, meds)
        new_text = cl.text
        if "banned_wording" in reasons and cl.cited_ids:
            neutral = neutral_for(rec, ctx.language, cl.cited_ids)
            if neutral:
                v2, r2 = await judge(ctx, step, neutral, cl.cited_ids, meds)
                if v2 != "unsupported":
                    verdict, reasons, new_text = v2, r2 + ["banned_wording_replaced"], neutral
        if verdict != "supported" and new_text == cl.text and cl.cited_ids and "banned_wording" not in reasons:
            try:
                cand = await _repair(ctx, step, cl.text, cl.cited_ids)
            except Exception:
                cand = ""
            if cand:
                v2, r2 = await judge(ctx, step, cand, cl.cited_ids, meds)
                counts["repaired"] += 1
                if _RANK[v2] < _RANK[verdict]:
                    verdict, reasons, new_text = v2, r2, cand
        action = {"supported": "keep", "weak": "downgrade", "unsupported": "remove"}[verdict]
        counts[verdict] += 1
        new_detail = cl.detail
        if cl.detail and verdict != "unsupported":
            # the detail is model text too: it must pass the same code + fresh-context checks, or it is dropped
            dv, dr = await judge(ctx, step, cl.detail, cl.cited_ids, meds)
            if dv != "supported":
                new_detail = None
                reasons = reasons + ["detail_dropped"]
        rec.revise("claims", cl.id, "verifier", text=new_text, detail=new_detail, verifier_verdict=verdict,
                   action=action, reasons=reasons)
    return counts
