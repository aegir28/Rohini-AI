"""Stage 9 (questions), plain code: five questions for the current doctor and five for the second-opinion doctor.

Triggers: a discrepancy, a gap, a decision point (the pack's usual practice) or a symptom that outlasts its expected
course. Each candidate is scored

    score = 3*safety_relevance + 2*decision_impact + 2*specificity + 1*patient_concern_match - 2*overlap_with_higher_ranked

(every term 0-3, concern match 0-1, overlap 0-3) and the best five per doctor are kept greedily, so a question that
repeats a higher-ranked one loses points. The current-doctor list is clarifying in tone. The second-opinion list opens
with "I have the full records of my treatment so far" and asks for an independent review. Every question links to the
evidence that triggered it and none may be accusatory (the safety guard checks)."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.casemodel.concepts_bridge import stems
from app.casemodel.entities import CaseModel, Discrepancy, Gap
from app.casemodel.packs import RulePack, select
from app.orchestration.concepts import group_by_meaning

PER_DOCTOR = 5
MIN_INDEPENDENT = 2
SECOND_OPINION_OPENER = "I have the full records of my treatment so far."
_SAFETY = {
    "R06": 3,
    "R08": 3,
    "R09": 3,
    "R12": 3,
    "R01": 2,
    "R02": 2,
    "R10": 2,
    "R05": 2,
    "R03": 1,
    "R04": 1,
    "R07": 2,
    "R11": 0,
}
_IMPACT = {
    "R10": 3,
    "R06": 3,
    "R05": 2,
    "R07": 2,
    "R01": 2,
    "R03": 1,
    "R04": 1,
    "R02": 1,
    "R08": 2,
    "R09": 2,
    "R12": 2,
}


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    audience: str  # current_doctor | second_opinion_doctor
    text: str
    trigger: str  # discrepancy | gap | decision | symptom_course | concern | fallback
    rule_id: str | None = None
    evidence_ids: list[str]
    score: float
    parts: dict[str, float]


@dataclass
class _Cand:
    text: str
    trigger: str
    evidence: list[str]
    safety: int
    impact: int
    rule_id: str | None = None
    concern: int = 0
    specificity: int = 0
    audiences: tuple[str, ...] = ("current", "second")
    scored: dict[str, float] = field(default_factory=dict)


def _a(phrase: str) -> str:
    return "an" if phrase[:1].lower() in "aeiou" else "a"


def _specificity(text: str) -> int:
    anchors = len(re.findall(r"\d", text) and re.findall(r"\b\d{1,4}(?:[./-]\d{1,2})*\b", text)) + len(
        re.findall(r"\b[A-Z][a-z]{3,}\b", text[1:])
    )
    return 3 if anchors >= 5 else 2 if anchors >= 3 else 1 if anchors >= 1 else 0


def _concern_match(text: str, concerns: list[str]) -> int:
    t = stems(text)
    return int(any(len(t & stems(c)) >= 3 for c in concerns))


def _fmt(iso: str | None) -> str:
    try:
        return date.fromisoformat(iso).strftime("%d %b %Y") if iso else "an unstated date"
    except ValueError:
        return iso or "an unstated date"


def _from_discrepancy(d: Discrepancy, case: CaseModel) -> list[_Cand]:
    side = dict(d.side_by_side)
    ev = [d.id, *d.related[:3]]
    base: dict[str, Any] = {
        "safety": _SAFETY.get(d.rule_id, 1),
        "impact": _IMPACT.get(d.rule_id, 1),
        "rule_id": d.rule_id,
        "evidence": ev,
    }
    t = d.text
    if d.rule_id == "R01":
        text = (
            f"{t.split('. The dates')[0]}. Could you help me understand which study or document this is, and whether "
            "the first records from the time of the injury can be found?"
        )
    elif d.rule_id == "R02":
        text = (
            "One of my documents carries a name or initial and a clinician's name, while the others carry no name. "
            "Could you confirm that all of these documents are mine, and which clinic each came from?"
        )
    elif d.rule_id == "R03":
        text = f"{t} Is the image I have only part of the study, and can the full set of views be obtained?"
    elif d.rule_id == "R04":
        text = f"{t} Which study does each one belong to, and is there an image that matches the report?"
    elif d.rule_id == "R07":
        text = f"{t} Could this be looked at together with the report?"
    elif d.rule_id == "R08":
        text = f"{t} Could you confirm which side each document refers to?"
    elif d.rule_id == "R09":
        text = f"{t} Could the laboratory confirm the result?"
    elif d.rule_id == "R12":
        text = f"{t} Which of the values is the correct one for me?"
    else:
        text = f"{t} Could you help me understand why?"
    del side
    audiences = ("current",) if d.rule_id in ("R02", "R03", "R04") else ("current", "second")
    return [_Cand(text=text, trigger="discrepancy", audiences=audiences, **base)]


def _from_gap(g: Gap, case: CaseModel) -> list[_Cand]:
    ev = [g.id, *g.related[:3]]
    base: dict[str, Any] = {
        "safety": _SAFETY.get(g.rule_id, 1),
        "impact": _IMPACT.get(g.rule_id, 1),
        "rule_id": g.rule_id,
        "evidence": ev,
    }
    t = g.text
    if g.rule_id == "R06":
        text = (
            "I was told medicines were prescribed, but I do not have the prescription. Could you confirm each medicine, "
            "its dose and how long I should take it, and which side effects or interactions I should watch for?"
        )
    elif (g.rule_id == "R10" and "second X-ray" in t) or ("X-ray" in t and "No second" in t):
        text = "No follow-up X-ray is in my records. Is one planned, and when, to check the position and healing?"
    elif g.rule_id == "R10" and "treatment or follow-up plan" in t:
        text = "I cannot find a written treatment and follow-up plan. What is the plan from here, and when will it be reviewed?"
    elif g.rule_id == "R05":
        text = f"{t} Can the result be shared with me, and what did it show?"
    else:
        text = f"{t} Is this something that should be arranged, and when?"
    return [_Cand(text=text, trigger="gap", **base)]


def _decisions(packs: list[RulePack], case: CaseModel) -> list[_Cand]:
    doc_ids = [d.id for d in case.documents[:2]]
    out: list[_Cand] = []
    for pack in packs:
        for up in pack.usual_practice:
            out.append(
                _Cand(
                    text=up.question, trigger="decision", evidence=doc_ids, safety=2, impact=3, specificity=2
                )
            )
            out.append(
                _Cand(
                    text=f"Setting the current plan aside, what is your own assessment on this: {up.question[0].lower()}{up.question[1:]}",
                    trigger="decision",
                    evidence=doc_ids,
                    safety=1,
                    impact=3,
                    audiences=("second",),
                )
            )
        for sp in pack.specialists[:1]:
            out.append(
                _Cand(
                    text=f"Records like these are usually reviewed by {_a(sp.who)} {sp.who[0].lower()}{sp.who[1:]}. Is that the right kind of clinician for this, "
                    "and what would you want to examine yourself?",
                    trigger="decision",
                    evidence=doc_ids,
                    safety=0,
                    impact=3,
                    audiences=("second",),
                )
            )
    return out


def _symptom_course(case: CaseModel) -> list[_Cand]:
    ongoing = [s for s in case.symptoms if s.ongoing or s.source == "user_reported"]
    inj = next((e for e in case.events if e.event_type == "injury" and e.date), None)
    if not ongoing or inj is None:
        return []
    groups = group_by_meaning(sorted(ongoing, key=lambda s: s.name), lambda s: s.name)
    names = [g[0].name for g in groups][:2]
    return [
        _Cand(
            text=f"I still have {' and '.join(names)} since the injury around {_fmt(inj.date)}. Is that expected at this stage, "
            "and which changes would mean I should be seen sooner?",
            trigger="symptom_course",
            evidence=[s.id for s in ongoing[:3]] + [inj.id],
            safety=2,
            impact=2,
        )
    ]


def _concerns(case: CaseModel) -> list[_Cand]:
    docs = [d.id for d in case.documents[:1]]
    return [
        _Cand(
            text=f'In my own words: "{c.strip().rstrip(".")}." Could we go through what the records do and do not show about this?',
            trigger="concern",
            evidence=docs,
            safety=1,
            impact=2,
            concern=1,
        )
        for c in case.patient_concerns[:2]
    ]


_FALLBACK_CURRENT = [
    "What is the most likely next step for me, and what would change it?",
    "Which signs should make me contact you or go to an emergency department sooner?",
    "Is there anything in my records you would want to see that is not here?",
    "What should I expect over the next few weeks, and when will you review me?",
    "Which alternatives to the current plan, if any, are reasonable to consider, and what are their trade-offs?",
]
_FALLBACK_SECOND = [
    "Looking at the whole file independently, what is your overall view of where things stand?",
    "Which additional tests or records would you want before giving a firm opinion?",
    "Which treatment options are reasonable here, and what are the trade-offs of each?",
    "What would you expect to see over the next weeks if things go as hoped, and what would worry you?",
    "Is there anything in the records that you would want checked by another specialist?",
]


def _rank(cands: list[_Cand], concerns: list[str], limit: int) -> list[_Cand]:
    for c in cands:
        c.specificity = max(_specificity(c.text), c.specificity)
        c.concern = max(c.concern, _concern_match(c.text, concerns))
    chosen: list[_Cand] = []
    pool = list(cands)
    while pool and len(chosen) < limit:
        best, best_score = None, -1e9
        for c in pool:
            overlap = max(
                (
                    len(stems(c.text) & stems(k.text)) / max(1, min(len(stems(c.text)), len(stems(k.text))))
                    for k in chosen
                ),
                default=0.0,
            )
            overlap_pts = round(3 * overlap)
            score = 3 * c.safety + 2 * c.impact + 2 * c.specificity + 1 * c.concern - 2 * overlap_pts
            if overlap >= 0.8:
                continue  # the same question in other words: not kept at all
            if score > best_score:
                best, best_score = c, float(score)
                c.scored = {
                    "safety": c.safety,
                    "impact": c.impact,
                    "specificity": c.specificity,
                    "concern": c.concern,
                    "overlap": overlap_pts,
                }
        if best is None:
            break
        best.scored["score"] = best_score
        chosen.append(best)
        pool.remove(best)
    return chosen


def build_questions(case: CaseModel, packs: list[RulePack] | None = None) -> list[Question]:
    packs = (
        packs
        if packs is not None
        else select(
            " ".join(
                [
                    *(c.name for c in case.conditions),
                    *(s.name for s in case.symptoms),
                    *(e.label for e in case.events),
                ]
            )
        )
    )
    cands: list[_Cand] = []
    for d in case.discrepancies:
        if d.rule_id != "R11":
            cands += _from_discrepancy(d, case)
    for g in case.gaps:
        cands += _from_gap(g, case)
    cands += _decisions(packs, case)
    cands += _symptom_course(case)
    cands += _concerns(case)

    doc_ids = [d.id for d in case.documents[:3]]
    current = _rank([c for c in cands if "current" in c.audiences], case.patient_concerns, PER_DOCTOR)
    # The same triggers, asked for an independent review: a fresh set of candidates, never the current wording.
    second_cands = [_second(c) for c in cands if "second" in c.audiences]
    # An independent review is about judgement, not logistics: at least two of the five are questions only a second
    # opinion can answer (what is your own assessment, is this the right kind of clinician), when the case has them.
    only_second = _rank(
        [c for c in second_cands if c.audiences == ("second",)], case.patient_concerns, MIN_INDEPENDENT
    )
    shared = _rank([c for c in second_cands if c.audiences != ("second",)], case.patient_concerns, PER_DOCTOR)
    second = only_second + [c for c in shared if all(c.text != k.text for k in only_second)]
    second = (
        _rank(second, case.patient_concerns, PER_DOCTOR)
        if len(only_second) == 0
        else (only_second + [c for c in shared if c not in only_second][: PER_DOCTOR - len(only_second)])
    )
    second.sort(key=lambda c: -c.scored.get("score", 0.0))
    for pool, texts, sink in ((current, _FALLBACK_CURRENT, "current"), (second, _FALLBACK_SECOND, "second")):
        for text in texts:
            if len(pool) >= PER_DOCTOR:
                break
            if all(len(stems(text) & stems(k.text)) / max(1, len(stems(text))) < 0.6 for k in pool):
                c = _Cand(text=text, trigger="fallback", evidence=doc_ids, safety=0, impact=1)
                c.scored = {
                    "safety": 0,
                    "impact": 1,
                    "specificity": 0,
                    "concern": 0,
                    "overlap": 0,
                    "score": 2.0,
                }
                pool.append(c)
        del sink
    out: list[Question] = []
    for audience, picked in (("current_doctor", current), ("second_opinion_doctor", second)):
        for n, c in enumerate(picked[:PER_DOCTOR], start=1):
            text = c.text
            if audience == "second_opinion_doctor" and n == 1:
                text = f"{SECOND_OPINION_OPENER} {text}"
            out.append(
                Question(
                    id=f"q_{'c' if audience == 'current_doctor' else 's'}{n}",
                    audience=audience,
                    text=text,
                    trigger=c.trigger,
                    rule_id=c.rule_id,
                    evidence_ids=c.evidence or doc_ids,
                    score=c.scored.get("score", 0.0),
                    parts={k: float(v) for k, v in c.scored.items() if k != "score"},
                )
            )
    return out


def _second(c: _Cand) -> _Cand:
    """The same issue as a request for an independent review. The wording differs from the current-doctor one."""
    text = c.text
    for old, new in (
        ("Could you help me understand", "Could you independently assess"),
        ("Could you confirm", "Could you independently review"),
        ("Is one planned", "Would you advise one"),
        ("What is the plan from here", "What plan would you advise from here"),
    ):
        text = text.replace(old, new)
    if text == c.text and "second" in c.audiences and c.audiences == ("second",):
        pass
    elif text == c.text:
        lead = c.text.split(" ", 1)
        body = c.text if lead[0] == "I" or lead[0].startswith("I'") else f"{c.text[0].lower()}{c.text[1:]}"
        text = f"Looking at this independently: {body}"
    return _Cand(
        text=text,
        trigger=c.trigger,
        evidence=c.evidence,
        safety=c.safety,
        impact=c.impact,
        rule_id=c.rule_id,
        concern=c.concern,
        specificity=c.specificity,
        audiences=c.audiences,
    )
