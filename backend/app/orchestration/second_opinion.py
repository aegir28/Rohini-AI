"""Second opinion: what two sets of records agree on, differ on, add, change or leave open. Never who is right.

The comparison is built deterministically from the two structured case contexts (the first analysis and the second
doctor's document), so it exists even if no model is available, and a model's extra rows are only ever added after the
same validation as before (`comparison.build_comparison`). The contract has no field for a winner, a score or a
recommendation to switch doctors, and every sentence passes the output lint before it is stored.

Nothing here assumes which specialists took part in either run: topics come from the documented facts.
"""

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence

from app.docintel.normalize import ImagingDetail, LabDetail, MedicationDetail, NormalizedFact, PathologyDetail
from app.orchestration.contracts import CaseContext
from app.safety.output_lint import lint_text
from app.schemas.comparison import AnsweredByOpinion, Comparison, ComparisonRow, NextQuestion
from app.schemas.questions import Question

LABEL_A = "First opinion (your records)"
LABEL_B = "Second opinion (the new document)"
MAX_ROWS = 40
MAX_QUESTIONS = 12
NEUTRAL = "The record states something about this. See the quoted evidence."
_SPACE = re.compile(r"\s+")
_ORDER = {"differs": 0, "changed": 1, "new_info": 2, "unresolved": 3, "agreement": 4}


def _norm(text: str | None) -> str:
    return _SPACE.sub(" ", text or "").strip().casefold()


def subject(fact: NormalizedFact) -> tuple[str, str] | None:
    """(group, subject) a fact is about, so the same thing in the two records can be put side by side."""
    d = fact.detail
    if isinstance(d, MedicationDetail):
        return "medicine", _norm(d.name)
    if isinstance(d, LabDetail):
        return "lab", _norm(d.test)
    if isinstance(d, ImagingDetail):
        return "imaging", _norm(f"{d.modality or ''} {d.body_region or ''}") or _norm(fact.label)
    if isinstance(d, PathologyDetail):
        return "pathology", _norm(d.specimen) or _norm(fact.label)
    if fact.category == "recommendation":
        return None  # compared as a set, below
    return fact.category, _norm(fact.label)


def _display(fact: NormalizedFact) -> str:
    d = fact.detail
    if isinstance(d, MedicationDetail):
        return d.name
    if isinstance(d, LabDetail):
        return d.test
    if isinstance(d, ImagingDetail) and d.modality:
        # The study's own name ("Angiogram", "MRI of the lumbar spine"), not the whole sentence of one of the two
        # records: the sentences are what the row puts side by side underneath.
        name = d.modality[:1].upper() + d.modality[1:]
        return f"{name} of the {d.body_region}" if d.body_region else name
    if isinstance(d, PathologyDetail) and d.specimen:
        return d.specimen[:1].upper() + d.specimen[1:]
    return fact.label[:80]


def _fields(fact: NormalizedFact) -> dict[str, str]:
    """The documented, comparable values of one fact (only what the record states)."""
    d = fact.detail
    out: dict[str, str] = {}
    if isinstance(d, MedicationDetail):
        if d.dose:
            out["dose"] = _norm(f"{d.dose} {d.unit or ''}")
        if d.frequency:
            out["frequency"] = _norm(d.frequency)
        if d.route:
            out["route"] = _norm(d.route)
        if d.status != "not_documented":
            out["status"] = d.status
    elif isinstance(d, LabDetail):
        if d.value:
            out["value"] = _norm(f"{d.value} {d.unit or ''}")
    elif isinstance(d, ImagingDetail):
        if d.impression:
            out["impression"] = _norm(d.impression)
    elif isinstance(d, PathologyDetail):
        if d.diagnosis:
            out["diagnosis"] = _norm(d.diagnosis)
    return out


def _day(fact: NormalizedFact) -> str | None:
    d = fact.detail
    date = d.collected if isinstance(d, LabDetail) else fact.date
    return date.start if date is not None and date.known else None


def _group(facts: Sequence[NormalizedFact]) -> dict[tuple[str, str], list[NormalizedFact]]:
    out: dict[tuple[str, str], list[NormalizedFact]] = defaultdict(list)
    for f in sorted(facts, key=lambda x: x.fact_id):
        key = subject(f)
        if key is not None and key[1]:
            out[key].append(f)
    return out


def _say(fact: NormalizedFact) -> str:
    """What the record says about one fact, with its value and unit when they are not already in the wording."""
    extra = " ".join(p for p in (fact.value, fact.unit) if p)
    return fact.label if not extra or _norm(extra) in _norm(fact.label) else f"{fact.label} {extra}"


def _wording(facts: Sequence[NormalizedFact]) -> str:
    return "; ".join(dict.fromkeys(_say(f) for f in facts))[:500]


def _row(
    topic: str, a: Sequence[NormalizedFact], b: Sequence[NormalizedFact], relationship: str
) -> tuple[str, str, str, list[str], list[str], str, list[str]]:
    return (
        topic[:160],
        _wording(a) if a else "The first opinion does not mention this.",
        _wording(b) if b else "The second opinion does not mention this.",
        [f"ev_{f.fact_id}" for f in a],
        [f"ev_{f.fact_id}" for f in b],
        relationship,
        [f.fact_id for f in [*a, *b]],
    )


def _relationship(a: Sequence[NormalizedFact], b: Sequence[NormalizedFact], group: str) -> str:
    if group == "lab":
        days_a, days_b = {_day(f) for f in a} - {None}, {_day(f) for f in b} - {None}
        if days_a and days_b and not days_a & days_b:
            return "new_info"  # a result for a different date is not a difference of opinion
    fields_a, fields_b = defaultdict(set), defaultdict(set)
    for f in a:
        for k, v in _fields(f).items():
            fields_a[k].add(v)
    for f in b:
        for k, v in _fields(f).items():
            fields_b[k].add(v)
    shared = fields_a.keys() & fields_b.keys()
    if shared:
        if any(fields_a[k] != fields_b[k] for k in shared):
            return "changed" if group == "medicine" else "differs"
        return "agreement"
    if group in ("medicine", "lab", "imaging", "pathology"):
        return "unresolved"  # both mention it, but nothing documented on both sides can be compared
    return "agreement"  # the same documented statement appears in both records


def compare(
    first: CaseContext,
    second: CaseContext,
    first_questions: Sequence[Question] = (),
    question_facts: Mapping[str, set[str]] | None = None,
) -> tuple[Comparison, dict[str, int]]:
    """The deterministic comparison of two contexts, plus counts of rows whose wording was neutralised."""
    a_facts = [f for f in first.facts if f.verified]
    b_facts = [f for f in second.facts if f.verified]
    a_by, b_by = _group(a_facts), _group(b_facts)
    rows: list[tuple[str, str, str, list[str], list[str], str, list[str]]] = []
    for key in sorted(a_by.keys() | b_by.keys()):
        a, b = a_by.get(key, []), b_by.get(key, [])
        topic = _display((a or b)[0])
        if a and b:
            rows.append(_row(topic, a, b, _relationship(a, b, key[0])))
        elif b:
            rows.append(_row(topic, [], b, "new_info"))
        else:
            rows.append(_row(topic, a, [], "unresolved"))
    a_rec = [f for f in a_facts if f.category == "recommendation"]
    b_rec = [f for f in b_facts if f.category == "recommendation"]
    if a_rec or b_rec:
        same = {_norm(f.label) for f in a_rec} == {_norm(f.label) for f in b_rec}
        relationship = (
            "agreement"
            if a_rec and b_rec and same
            else "changed"
            if a_rec and b_rec
            else ("new_info" if b_rec else "unresolved")
        )
        rows.append(_row("Recommended next steps", a_rec, b_rec, relationship))
    rows.sort(key=lambda r: (_ORDER[r[5]], r[0].casefold()))
    neutralised = 0
    built: list[ComparisonRow] = []
    for n, (topic, text_a, text_b, ev_a, ev_b, relationship, items) in enumerate(rows[:MAX_ROWS], start=1):
        if any(lint_text(t, "patient_fact") for t in (topic, text_a, text_b)):
            text_a, text_b, neutralised = (
                NEUTRAL,
                NEUTRAL,
                neutralised + 1,
            )  # a quoted instruction is not echoed
            topic = "A topic in the records"
        if relationship == "agreement" and not (ev_a and ev_b):
            relationship = "unresolved"  # never looks more settled than the evidence allows
        built.append(
            ComparisonRow(
                id=f"cmp_{n}",
                topic=topic,
                opinion_a=text_a,
                opinion_b=text_b,
                evidence_a=ev_a,
                evidence_b=ev_b,
                relationship=relationship,  # type: ignore[arg-type]
                item_ids=items,
            )
        )
    return (
        Comparison(
            opinion_a_label=LABEL_A,
            opinion_b_label=LABEL_B,
            rows=built,
            next_questions=_next_questions(built),
            answered_by_opinion=_answered(first_questions, question_facts or {}, a_facts, b_by),
        ),
        {"neutralised_rows": neutralised} if neutralised else {},
    )


def _next_questions(rows: Sequence[ComparisonRow]) -> list[NextQuestion]:
    """A neutral question per difference, addition or open item. A question asks; it never advises."""
    out: list[NextQuestion] = []
    for r in rows:
        ids = [*r.evidence_a, *r.evidence_b]
        if not ids or r.topic == "A topic in the records":
            continue
        if r.relationship in ("differs", "changed"):
            q = NextQuestion(
                audience="second_opinion_doctor",
                text=f"Can you explain how your view of {r.topic} compares with the first opinion?",
                item_ids=ids,
            )
        elif r.relationship == "new_info":
            q = NextQuestion(
                audience="current_doctor",
                text=f"Has the new information about {r.topic} been taken into account in my care?",
                item_ids=ids,
            )
        elif r.relationship == "unresolved":
            q = NextQuestion(
                audience="second_opinion_doctor",
                text=f"Was {r.topic} taken into account in your opinion?",
                item_ids=ids,
            )
        else:
            continue
        if not lint_text(q.text, "question"):
            out.append(q)
    return out[:MAX_QUESTIONS]


def _answered(
    questions: Sequence[Question],
    question_facts: Mapping[str, set[str]],
    a_facts: Sequence[NormalizedFact],
    b_by: Mapping[tuple[str, str], Sequence[NormalizedFact]],
) -> list[AnsweredByOpinion]:
    """Questions of the first analysis whose topic the second opinion also mentions. Never `answered`: only a
    person can judge that, so the status is at most `partially_answered` and the note says to check."""
    by_id = {f.fact_id: f for f in a_facts}
    out: list[AnsweredByOpinion] = []
    for q in questions:
        for fact_id in sorted(question_facts.get(q.id, set())):
            fact = by_id.get(fact_id)
            key = subject(fact) if fact else None
            if key is not None and key in b_by:
                out.append(
                    AnsweredByOpinion(
                        question_id=q.id,
                        note="The second opinion mentions this topic. Check that it answers your question.",
                        status="partially_answered",
                    )
                )
                break
    return out


def merge_model_rows(floor: Comparison, model: Comparison) -> Comparison:
    """The floor first, then any validated model row about a topic the floor does not already cover."""
    seen = {_norm(r.topic) for r in floor.rows}
    extra = [r for r in model.rows if _norm(r.topic) not in seen]
    rows = [
        r.model_copy(update={"id": f"cmp_{n}"})
        for n, r in enumerate([*floor.rows, *extra][:MAX_ROWS], start=1)
    ]
    texts = {_norm(q.text) for q in floor.next_questions}
    questions = [*floor.next_questions, *[q for q in model.next_questions if _norm(q.text) not in texts]]
    return floor.model_copy(update={"rows": rows, "next_questions": questions[:MAX_QUESTIONS]})
