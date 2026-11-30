"""Composer + question ranker. The model drafts claims in the case language; code adds what must be there
(every included concern, every conflict, code notes), ranks questions, then the Verifier and linter re-check the
wording/translation and the Sentinel runs last. Result is written once, at the very end."""
from __future__ import annotations

from typing import Any

from .context import Ctx, fact_view, live_facts
from .injection import wrap_document
from .safety import lint_text, run_sentinel
from .schemas import (Claim, NextStep, Question, Result, ResultItem, ResultSection, SourceOut, TopQuestion, Urgent,
                      make_id)
from .texts import (NEUTRAL_NOTE, WHY_ASK, INJECTION_NOTE, NEXT_STEP_DEFAULT, OVERFLOW_NOTE, REVIEW_NOT_COMPLETE_NOTE, SECTION_TITLES,
                    UNREADABLE_NOTE, fixed, fixed_texts)
from .verifier import code_check, known_medicines, verify_claims

SECTION_ORDER = ["attention", "connections", "changes", "conflicts_missing", "possibilities", "next_steps"]
SUMMARY = {
    "en": "{n} item(s).", "hi": "{n} बातें।", "hinglish": "{n} baatein.",
}
DOWNGRADE_NOTE = {
    "en": "Weakly supported by the documents. Please check this with your doctor.",
    "hi": "दस्तावेज़ों से इसका समर्थन कमज़ोर है। कृपया डॉक्टर से जाँच करवाएँ।",
    "hinglish": "Documents se iska support kamzor hai. Kripya doctor se check karwayein.",
}
Q_CONFLICT = {
    "en": ("Your records show different information here. Which one is correct? {desc}",
           "Conflicting information can change what tests or treatment are discussed."),
    "hi": ("आपके रिकॉर्ड में यहाँ अलग-अलग जानकारी है। कौन सी सही है? {desc}",
           "टकराव वाली जानकारी से जाँच या इलाज की बातचीत बदल सकती है।"),
    "hinglish": ("Aapke records mein yahan alag-alag jaankari hai. Kaun si sahi hai? {desc}",
                 "Conflicting jaankari se tests ya treatment ki baat badal sakti hai."),
}
CHANGE_WEIGHT = {"urgency": 4.0, "tests": 3.0, "treatment_discussion": 3.0, "understanding": 2.0}
MAX_TOP_QUESTIONS = 5


def _concern_text(rec, c) -> str:
    chk = next((k for k in rec.concern_checks if k.concern_id == c.id), None)
    return chk.repaired_text if chk and chk.repaired_text else c.text


def _valid(ctx: Ctx, ids: list[str]) -> list[str]:
    known = {f.id for f in live_facts(ctx.record)}
    return [i for i in dict.fromkeys(ids) if i in known]


def _abnormal_ids(ctx: Ctx) -> set[str]:
    from . import units
    out = set()
    for f in live_facts(ctx.record):
        if f.kind == "lab_value" and units.out_of_range(units.to_float(f.value), f.ref_range):
            out.add(f.id)
    return out


def rank_questions(ctx: Ctx, candidates: list[dict[str, Any]]) -> list[Question]:
    """Code ranking. Drops questions without valid facts, with banned wording, or failing code checks."""
    rec = ctx.record
    meds = known_medicines(rec)
    abn = _abnormal_ids(ctx)
    conflict_facts = {i for c in rec.live("conflicts") for i in c.fact_ids}
    scored = []
    seen = set()
    for q in candidates:
        text = (q.get("text") or "").strip()
        ids = _valid(ctx, q.get("fact_ids", []))
        if not text or not ids or text.lower() in seen:
            continue
        if lint_text(text + " " + (q.get("why_ask") or ""), meds) or code_check(rec, text, ids):
            continue
        seen.add(text.lower())
        cc = q.get("could_change", "understanding")
        score = CHANGE_WEIGHT.get(cc, 2.0) + min(1.5, 0.5 * len(ids)) + (1.0 if set(ids) & abn else 0.0) \
            + (1.0 if set(ids) & conflict_facts else 0.0)
        scored.append((-score, text, q, ids, cc))
    scored.sort(key=lambda x: (x[0], x[1]))
    out = []
    for rank, (_s, text, q, ids, cc) in enumerate(scored[:MAX_TOP_QUESTIONS], start=1):
        out.append(Question(id=make_id("q", text, *ids), text=text, why_ask=(q.get("why_ask") or "").strip(),
                            fact_ids=ids, could_change=cc, rank=rank))
    return out


async def run_composer(ctx: Ctx, step: str = "compose") -> dict[str, int]:
    rec, lang = ctx.record, ctx.language
    facts = live_facts(rec)
    included = [c for c in rec.live("concerns") if c.fate == "included"]
    merged_into: dict[str, list[str]] = {}
    for c in rec.live("concerns"):
        if c.fate == "merged_into" and c.merged_into:
            merged_into.setdefault(c.merged_into, []).append(c.id)
    payload = {
        "language": lang, "allow_possibilities": bool(ctx.cfg.possibilities_for_users),
        "facts": [fact_view(f) for f in facts],
        "concerns": [{"id": c.id, "text": _concern_text(rec, c), "fact_ids": c.fact_ids,
                      "downgraded": next((e.downgraded for e in rec.live("ledger") if e.concern_id == c.id), False)}
                     for c in included],
        "trends": [{"measure": t.measure, "direction": t.direction, "points": [p.model_dump() for p in t.points]}
                   for t in rec.live("trends")],
        "conflicts": [{"id": c.id, "type": c.type, "fact_ids": c.fact_ids, "description": c.description}
                      for c in rec.live("conflicts")],
        "gaps": [{"id": g.id, "kind": g.kind, "description": g.description, "fact_ids": g.fact_ids}
                 for g in rec.live("gaps")],
        "hypotheses": [{"label": h.label, "evidence_for": h.evidence_for} for h in rec.live("hypotheses")]
        if ctx.cfg.possibilities_for_users else [],
        "goal": wrap_document("goal", 0, rec.case.goal),
    }
    out = await ctx.llm.call("composer", step, payload, effort_role="composer", max_out=4000)

    claims: list[Claim] = []
    seen = set()

    def add(section: str, text: str, ids: list[str], concern_ids: list[str], detail: str | None = None,
            kind: str = "model") -> None:
        text = text.strip()
        if not text:
            return
        cid = make_id("clm", section, text, *ids)
        if cid in seen:
            return
        seen.add(cid)
        claims.append(Claim(id=cid, text=text, cited_ids=ids, concern_ids=concern_ids, section=section,
                            detail=detail, kind=kind))

    for it in out.items:
        if it.section == "next_steps":
            continue                                # next steps are fixed code text only (review H6)
        if it.section == "possibilities" and not ctx.cfg.possibilities_for_users:
            continue   # absent unless the flag is on
        cids = [c for c in it.concern_ids if c in {x.id for x in included}]
        for c in list(cids):
            cids += merged_into.get(c, [])
        add(it.section, it.text, _valid(ctx, it.cited_ids), cids, it.detail)

    # code verifies none missing: every included concern reaches the result
    meds = known_medicines(rec)
    cited_concerns = {c for cl in claims for c in cl.concern_ids
                      if cl.cited_ids and not code_check(rec, cl.text, cl.cited_ids) and not lint_text(cl.text, meds)}
    added_fallback = 0
    for c in included:
        if c.id not in cited_concerns:
            add("attention", _concern_text(rec, c), c.fact_ids, [c.id] + merged_into.get(c.id, []))
            added_fallback += 1
    # every conflict is shown
    shown = {frozenset(cl.cited_ids) for cl in claims if cl.section == "conflicts_missing"}
    for cf in rec.live("conflicts"):
        if frozenset(_valid(ctx, cf.fact_ids)) not in shown:
            add("conflicts_missing", cf.description, _valid(ctx, cf.fact_ids), [])
    # unresolved concerns with facts (e.g. from the adjudicator) stay visible
    for c in rec.live("concerns"):
        if c.fate == "unresolved" and c.origin != "overflow" and c.fact_ids:
            add("conflicts_missing", _concern_text(rec, c), c.fact_ids, [])
    # code notes (fixed, translated)
    overflow = sorted({c.domain_id or "" for c in rec.live("concerns") if c.origin == "overflow"} - {""})
    if overflow:
        add("conflicts_missing", OVERFLOW_NOTE[lang].format(names=", ".join(overflow)), [], [], kind="code_note")
    if any(d.scan_quality == "poor" for d in rec.live("documents")):
        add("conflicts_missing", UNREADABLE_NOTE[lang], [], [], kind="code_note")
    if rec.injection_flags:
        add("conflicts_missing", INJECTION_NOTE[lang], [], [], kind="code_note")
    # question ranker
    cands = [{"text": q.text, "why_ask": WHY_ASK[lang][q.could_change], "fact_ids": q.fact_ids,
              "could_change": q.could_change} for q in out.questions]            # model why_ask is never used (review N1)
    for cf in rec.live("conflicts"):
        t, why = Q_CONFLICT[lang]
        cands.append({"text": t.format(desc=cf.description), "why_ask": why, "fact_ids": cf.fact_ids,
                      "could_change": "tests"})
    rec.write("questions", rank_questions(ctx, cands), "composer")
    rec.write("claims", claims, "composer")
    return {"claims": len(claims), "fallback_added": added_fallback}


def lint_result_strings(result: Result, meds) -> list:
    """Banned-wording hits over ALL strings of a Result (sections, titles, summaries, questions, notes, sources)."""
    hits = []

    def walk(x, path=""):
        if isinstance(x, str):
            for h in lint_text(x, meds):
                hits.append((path, h))
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")

    d = result.model_dump(mode="json", exclude={"claims"})
    for key in ("sources",):
        d.pop(key, None)                  # sources quote the document verbatim (the person's own papers)
    walk(d)
    return hits


def _title(section: str, lang: str) -> str:
    return SECTION_TITLES[section][lang]


def assemble_result(ctx: Ctx, claims: list[Claim], questions: list[Question], *, complete: bool,
                    failed_steps: list[str], urgent: Urgent | None, next_steps_model: list[str]) -> Result:
    rec, lang = ctx.record, ctx.language
    by_sec: dict[str, list[ResultItem]] = {s: [] for s in SECTION_ORDER}
    step_claims = [c for c in claims if c.section == "next_steps"]
    claims = [c for c in claims if c.section != "next_steps"]
    next_steps_model = [c.text for c in step_claims]
    for cl in claims:
        detail = cl.detail
        if cl.action == "downgrade":
            detail = DOWNGRADE_NOTE[lang]
        by_sec[cl.section].append(ResultItem(id=cl.id, text=cl.text, detail=detail, source_fact_ids=cl.cited_ids,
                                             kind=cl.kind))
    steps_txt = next_steps_model or []
    steps = [NextStep(id=make_id("ns", s), text=s) for s in steps_txt]
    default = NEXT_STEP_DEFAULT[lang]
    steps.append(NextStep(id=make_id("ns", default), text=default))
    by_sec["next_steps"] = [ResultItem(id=s.id, text=s.text, kind="code_note") for s in steps]
    sections = []
    for sid in SECTION_ORDER:
        items = by_sec[sid]
        if not items:
            continue
        summary = SUMMARY[lang].format(n=len(items))
        sections.append(ResultSection(id=sid, title=_title(sid, lang), summary=summary, items=items))
    facts = {f.id: f for f in live_facts(rec)}
    cited = list(dict.fromkeys([i for cl in claims for i in cl.cited_ids] + [i for q in questions for i in q.fact_ids]))
    sources = []
    for fid in cited:
        f = facts.get(fid)
        if f and f.source_refs:
            r = f.source_refs[0]
            sources.append(SourceOut(fact_id=fid, document_id=r.document_id, page=r.page, exact_text=r.exact_text,
                                     extraction_method=r.extraction_method))
    tq = [TopQuestion(id=q.id, text=q.text, why_ask=q.why_ask, source_fact_ids=q.fact_ids,
                      could_change=q.could_change) for q in questions]
    note = None
    if failed_steps:
        note = fixed("incomplete", lang) + " " + REVIEW_NOT_COMPLETE_NOTE[lang].format(steps=", ".join(failed_steps))
    return Result(
        id=make_id("res", rec.case.id, rec.case.record_version), case_version=rec.case.record_version, language=lang,
        completeness="complete" if complete else "incomplete", disclaimer=fixed("disclaimer", lang),
        screen_note=fixed("screen_note", lang) if (ctx.cfg.screen and ctx.packs) else None, sections=sections, top_questions=tq,
        next_steps=steps, sources=sources, urgent=urgent, claims=claims, review_note=note,
        mock=ctx.llm.is_mock)


async def finalize_result(ctx: Ctx, step: str = "final_checks", *, complete: bool = True,
                          failed_steps: list[str] | None = None) -> dict[str, Any]:
    """Verify wording/translation again (fresh context + code + lint), reconcile the ledger, run the Sentinel last,
    then write the Result. Unsupported claims are removed, weak ones downgraded."""
    from .ledger import reconcile_after_compose, verify_complete
    rec = ctx.record
    counts = await verify_claims(ctx, step)
    # A supported concern never vanishes because the composer's paraphrase was removed: fall back to the
    # already-verified concern text, then verify that fallback too (review M8).
    kept = [c for c in rec.live("claims") if c.action != "remove"]
    covered = {cid for c in kept for cid in c.concern_ids}
    merged: dict[str, list[str]] = {}
    for c in rec.live("concerns"):
        if c.fate == "merged_into" and c.merged_into:
            merged.setdefault(c.merged_into, []).append(c.id)
    fallbacks = [Claim(id=make_id("clm", "fb", c.id), text=_concern_text(rec, c), cited_ids=_valid(ctx, c.fact_ids),
                       concern_ids=[c.id] + merged.get(c.id, []), section="attention")
                 for c in rec.live("concerns") if c.fate == "included" and c.id not in covered]
    if fallbacks:
        rec.write("claims", fallbacks, "composer")
        extra = await verify_claims(ctx, step)
        for k in counts:
            counts[k] += extra.get(k, 0)
    claims = [c for c in rec.live("claims") if c.action != "remove"]
    kept_concerns = {cid for c in claims for cid in c.concern_ids}
    changed = reconcile_after_compose(rec, kept_concerns)
    questions = list(rec.live("questions"))
    nxt: list[str] = []
    # Sentinel last, over every output text
    texts: dict[str, str] = {}
    for c in claims:
        texts[f"claim:{c.id}"] = c.text + " " + (c.detail or "")
    for q in questions:
        texts[f"question:{q.id}"] = q.text + " " + q.why_ask
    await run_sentinel(ctx.llm, rec, texts, where="output", step=step, facts=live_facts(rec))
    urgent = rec.urgent(fixed_texts())
    result = assemble_result(ctx, claims, questions, complete=complete, failed_steps=failed_steps or [],
                             urgent=urgent, next_steps_model=nxt)
    result.claims = [c for c in claims if c.section != "next_steps"]
    # final lint of EVERY string that will be shown (defence in depth). A bad question is dropped, never shown.
    meds = known_medicines(rec)
    result.top_questions = [q for q in result.top_questions if not lint_text(q.text + " " + q.why_ask, meds)]
    if lint_result_strings(result, meds):
        raise RuntimeError("banned wording reached the final result")          # step fails -> incomplete
    rec.write("results", [result], "composer")
    problems = verify_complete(rec)
    return {"verifier": counts, "ledger_problems": problems, "ledger_reconciled": len(changed)}
