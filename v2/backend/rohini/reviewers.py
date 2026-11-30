"""Interim doctor (sealed), planner, domain screen, deep reviews, challenger. All outputs are PROPOSALS
(Hypothesis / DomainFinding / Concern); the Verifier and ledger decide what survives.

Sealing is by construction: the interim doctor and the planner receive only a SealedView / PlannerView built from
allowed sections (facts, timeline, trends, medicines, conflicts, user text, source passages). Those views have
no field that could carry another reviewer's output, and assert_sealed() double-checks the final payload."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from pydantic import BaseModel, ConfigDict

from .context import Ctx, fact_view, live_facts, source_passages
from .injection import wrap_document
from .schemas import Concern, DomainFinding, Hypothesis, PlanEntry, make_id
from .skillpacks import SkillPack, medication_pack


class SealViolation(Exception):
    pass


class _View(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SealedView(_View):
    language: str
    goal: str
    user_text_data: str
    facts: list[dict]
    source_passages: str
    timeline: list[dict]
    trends: list[dict]
    medicines: list[dict]
    conflicts: list[dict]


class PlannerView(_View):
    language: str
    goal: str
    facts: list[dict]
    medicines: list[dict]
    conflicts: list[dict]
    packs: list[dict]


def _common(ctx: Ctx) -> dict[str, Any]:
    rec = ctx.record
    facts = live_facts(rec)
    return {
        "language": ctx.language, "goal": wrap_document("goal", 0, rec.case.goal),   # user text is DATA
        "facts": [fact_view(f) for f in facts],
        "timeline": [{"date": t.date, "fact_ids": t.fact_ids} for t in rec.live("timeline")],
        "trends": [{"measure": t.measure, "direction": t.direction,
                    "points": [p.model_dump() for p in t.points]} for t in rec.live("trends")],
        "medicines": [{"name": m.name_as_written, "dose": m.dose, "frequency": m.frequency, "fact_ids": m.fact_ids}
                      for m in rec.live("medicines")],
        "conflicts": [{"id": c.id, "type": c.type, "fact_ids": c.fact_ids, "description": c.description}
                      for c in rec.live("conflicts")],
        "_facts_obj": facts,
    }


def build_sealed_view(ctx: Ctx) -> SealedView:
    c = _common(ctx)
    return SealedView(language=c["language"], goal=c["goal"],
                      user_text_data=wrap_document("user", 0, ctx.record.case.user_text), facts=c["facts"],
                      source_passages=source_passages(c["_facts_obj"]), timeline=c["timeline"], trends=c["trends"],
                      medicines=c["medicines"], conflicts=c["conflicts"])


def build_planner_view(ctx: Ctx) -> PlannerView:
    c = _common(ctx)
    return PlannerView(language=c["language"], goal=c["goal"], facts=c["facts"], medicines=c["medicines"],
                       conflicts=c["conflicts"],
                       packs=[{"domain_id": p.domain_id, "name": p.name,
                               "expected_information": p.expected_information} for p in ctx.packs])


def assert_sealed(ctx: Ctx, payload: dict) -> None:
    """Fail if the payload carries any id or text of another reviewer's output (interim, planner, screen, deep,
    challenger, concerns). Called before the interim doctor and the planner call the model."""
    blob = json.dumps(payload, ensure_ascii=False, default=str)
    rec = ctx.record
    secrets: list[str] = []
    secrets += [h.id for h in rec.hypotheses] + [h.label for h in rec.hypotheses if len(h.label) > 8]
    secrets += [c.id for c in rec.concerns] + [c.text for c in rec.concerns if len(c.text) > 8]
    secrets += [d.id for d in rec.domain_findings] + [p.id for p in rec.plan]
    for s in secrets:
        if s and s in blob:
            raise SealViolation("sealed payload contains another reviewer's output")


def _valid_ids(ctx: Ctx, ids: list[str]) -> list[str]:
    known = {f.id for f in live_facts(ctx.record)}
    return [i for i in dict.fromkeys(ids) if i in known]


def _concern(ctx: Ctx, origin: str, text: str, fact_ids: list[str], domain_id: str | None = None) -> Concern:
    fids = _valid_ids(ctx, fact_ids)
    return Concern(id=make_id("con", origin, domain_id or "", text.strip()[:80], *fids), text=text.strip(),
                   origin=origin, fact_ids=fids, domain_id=domain_id)


# ---------------------------------------------------------------- interim doctor (sealed)
async def run_interim(ctx: Ctx, step: str = "interim_review") -> None:
    view = build_sealed_view(ctx)
    payload = view.model_dump()
    assert_sealed(ctx, payload)
    out = await ctx.llm.call("interim_doctor", step, payload, effort_role="interim", max_out=3000)
    rec = ctx.record
    hyps = [Hypothesis(id=make_id("hyp", "interim", h.label[:80]), label=h.label.strip(),
                       evidence_for=_valid_ids(ctx, h.evidence_for), evidence_against=_valid_ids(ctx, h.evidence_against),
                       unknowns=h.unknowns, origin="interim") for h in out.hypotheses if h.label.strip()]
    rec.write("hypotheses", _dedupe(hyps), "interim_doctor")
    cons = [_concern(ctx, "interim", c.text, c.fact_ids) for c in out.concerns if c.text.strip()]
    rec.write("concerns", _dedupe(cons), "interim_doctor")


def _dedupe(objs: list) -> list:
    seen, out = set(), []
    for o in objs:
        if o.id not in seen:
            seen.add(o.id)
            out.append(o)
    return out


# ---------------------------------------------------------------- planner (never sees sealed output)
async def run_planner(ctx: Ctx, step: str = "deep_review") -> list[str]:
    view = build_planner_view(ctx)
    payload = view.model_dump()
    assert_sealed(ctx, payload)
    out = await ctx.llm.call("planner", step, payload, effort_role="planner", max_out=1500)
    valid = {p.domain_id for p in ctx.packs}
    entries, order = [], []
    for i, s in enumerate(out.selected):
        if s.domain_id in valid and s.domain_id not in order:
            order.append(s.domain_id)
            entries.append(PlanEntry(id=make_id("plan", s.domain_id), domain_id=s.domain_id, reason=s.reason, rank=i))
    ctx.record.write("plan", entries, "planner")
    return order


# ---------------------------------------------------------------- domain screen (batched)
SCREEN_BATCH = 10


async def run_screen(ctx: Ctx, step: str = "domain_screen") -> None:
    rec = ctx.record
    packs = ctx.packs
    base = {"language": ctx.language, "facts": [fact_view(f) for f in live_facts(rec)]}
    batches = [packs[i:i + SCREEN_BATCH] for i in range(0, len(packs), SCREEN_BATCH)]
    sem = asyncio.Semaphore(max(1, ctx.cfg.max_concurrency))

    async def one(batch: list[SkillPack]):
        async with sem:
            payload = dict(base, packs=[p.brief() for p in batch])
            return await ctx.llm.call("screen", step, payload, effort_role="screen", max_out=3000)

    outs = await asyncio.gather(*[one(b) for b in batches])
    got = {}
    for o in outs:
        for r in o.results:
            got[r.domain_id] = r
    findings, concerns = [], []
    names = {f.id: f.name for f in live_facts(rec)}
    for p in packs:
        r = got.get(p.domain_id)
        if r is None:   # every enabled domain gets an honest outcome
            findings.append(DomainFinding(id=make_id("df", "screen", p.domain_id), domain_id=p.domain_id,
                                          pack_version=p.version, outcome="cannot_tell",
                                          note="no answer from the screen", depth="screen"))
            continue
        fids = _valid_ids(ctx, r.fact_ids)
        outcome = r.outcome if (r.outcome != "concern" or fids) else "cannot_tell"   # a concern needs facts
        findings.append(DomainFinding(id=make_id("df", "screen", p.domain_id), domain_id=p.domain_id,
                                      pack_version=p.version, outcome=outcome, fact_ids=fids, note=r.note,
                                      depth="screen"))
        if outcome == "concern":
            cited = ", ".join(sorted({names[i] for i in fids}))
            concerns.append(_concern(ctx, "screen", f"The {p.name} checklist flagged: {cited}.", fids, p.domain_id))
    rec.write("domain_findings", findings, "screen")
    rec.write("concerns", _dedupe(concerns), "screen")


# ---------------------------------------------------------------- deep reviews
def select_deep_domains(ctx: Ctx, planned: list[str]) -> tuple[list[SkillPack], list[SkillPack]]:
    """Returns (selected up to limit, overflow). Medication Safety first whenever medicines are present."""
    rec = ctx.record
    by_id = {p.domain_id: p for p in ctx.packs}
    order: list[str] = []
    med = medication_pack(ctx.all_packs or ctx.packs)
    if med and rec.live("medicines"):
        order.append(med.domain_id)
        by_id.setdefault(med.domain_id, med)
    for d in planned:
        if d not in order:
            order.append(d)
    screened = [(f.domain_id, len(f.fact_ids)) for f in rec.domain_findings if f.depth == "screen" and f.outcome == "concern"]
    for d, _n in sorted(screened, key=lambda x: (-x[1], x[0])):
        if d not in order:
            order.append(d)
    if ctx.cfg.deep_review_limit >= 1000 and ctx.packs:   # C_all51: every enabled pack gets a deep review
        for p in ctx.packs:
            if p.domain_id not in order:
                order.append(p.domain_id)
    packs = [by_id[d] for d in order if d in by_id]
    limit = max(0, ctx.cfg.deep_review_limit)
    return packs[:limit], packs[limit:]


async def run_deep_reviews(ctx: Ctx, planned: list[str], step: str = "deep_review") -> dict[str, Any]:
    rec = ctx.record
    selected, overflow = select_deep_domains(ctx, planned)
    base = {"language": ctx.language, "facts": [fact_view(f) for f in live_facts(rec)],
            "source_passages": source_passages(live_facts(rec)),
            "conflicts": [{"id": c.id, "fact_ids": c.fact_ids, "description": c.description} for c in rec.live("conflicts")]}
    sem = asyncio.Semaphore(max(1, ctx.cfg.max_concurrency))

    async def one(p: SkillPack):
        async with sem:
            return await ctx.llm.call("deep_review", step, dict(base, pack=p.brief()), effort_role="deep_review",
                                      max_out=3000)

    outs = await asyncio.gather(*[one(p) for p in selected], return_exceptions=True)
    findings, concerns, hyps = [], [], []
    failed = []
    for p, o in zip(selected, outs):          # deterministic order = selection order
        if isinstance(o, Exception):
            failed.append(p.domain_id)
            continue
        fids = sorted({i for c in o.concerns for i in _valid_ids(ctx, c.fact_ids)})
        outcome = o.outcome if (o.outcome != "concern" or fids) else "cannot_tell"
        findings.append(DomainFinding(id=make_id("df", "deep", p.domain_id), domain_id=p.domain_id,
                                      pack_version=p.version, outcome=outcome, fact_ids=fids, note=o.note, depth="deep"))
        for c in o.concerns:
            if c.text.strip():
                concerns.append(_concern(ctx, "deep_review", c.text, c.fact_ids, p.domain_id))
        for h in o.hypotheses:
            if h.label.strip():
                hyps.append(Hypothesis(id=make_id("hyp", "spec", p.domain_id, h.label[:80]), label=h.label.strip(),
                                       evidence_for=_valid_ids(ctx, h.evidence_for),
                                       evidence_against=_valid_ids(ctx, h.evidence_against), unknowns=h.unknowns,
                                       origin="specialist"))
    # overflow is listed, never dropped silently
    for p in overflow:
        concerns.append(Concern(id=make_id("con", "overflow", p.domain_id), origin="overflow", domain_id=p.domain_id,
                                text=f"The {p.name} checklist was selected for a deeper look but was not reviewed in "
                                     f"depth (limit of {ctx.cfg.deep_review_limit})."))
    if rec.live("medicines") and medication_pack(ctx.all_packs or ctx.packs) is None:
        concerns.append(Concern(id=make_id("con", "overflow", "medication_missing"), origin="overflow",
                                domain_id="medication_safety",
                                text="Medicines are listed but no Medication Safety checklist is installed, so that "
                                     "review was not done."))
    for d in failed:
        concerns.append(Concern(id=make_id("con", "overflow", "failed", d), origin="overflow", domain_id=d,
                                text=f"The {d} deep review did not finish."))
    rec.write("domain_findings", findings, "deep_review")
    rec.write("hypotheses", _dedupe(hyps), "deep_review")
    rec.write("concerns", _dedupe(concerns), "deep_review")
    return {"selected": [p.domain_id for p in selected], "overflow": [p.domain_id for p in overflow],
            "failed": failed}


# ---------------------------------------------------------------- challenger (one round)
async def run_challenger(ctx: Ctx, step: str = "challenge") -> None:
    rec = ctx.record
    payload = {"language": ctx.language, "facts": [fact_view(f) for f in live_facts(rec)],
               "source_passages": source_passages(live_facts(rec)),
               "concerns": [{"id": c.id, "text": c.text, "fact_ids": c.fact_ids} for c in rec.live("concerns")],
               "hypotheses": [{"label": h.label, "evidence_for": h.evidence_for} for h in rec.live("hypotheses")]}
    out = await ctx.llm.call("challenger", step, payload, effort_role="challenger", max_out=2500)
    cons = [_concern(ctx, "challenger", c.text, c.fact_ids) for c in out.challenges if c.text.strip()]
    rec.write("concerns", _dedupe(cons), "challenger")
