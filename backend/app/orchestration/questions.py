"""Personalised questions: validated model output plus a deterministic coverage floor.

A question is kept only if it is linked to ids that exist (a synthesis item, a gap, a claim) and passes the
output lint (a question may *ask* about a medicine; it may never instruct). After validation the floor adds a
fixed-text question for every disagreement, missing-information and medicine item that no model question
covers, so what matters most always reaches the visit even if the question model is unavailable.
"""

from collections.abc import Collection, Sequence

from app.orchestration.conflict_text import restates
from app.orchestration.contracts import ModelQuestion, QuestionsModelOutput
from app.orchestration.journey_models import JourneyQuestion
from app.orchestration.wire import make
from app.safety.output_lint import lint_text
from app.schemas.common import Rank
from app.schemas.questions import Question
from app.schemas.synthesis import Synthesis, SynthesisItem

MAX_QUESTIONS = 20
MAX_PER_AUDIENCE = {"current_doctor": 14, "second_opinion_doctor": 12}
_JOURNEY_TRIGGER = {
    "medicine": "This involves one of your medicines",
    "test": "A test result needs a doctor's view",
    "treatment": "This is about your current treatment",
    "missing_information": "Something is missing from your records",
    "symptoms_and_treatment": "Your symptoms and your treatment",
    "records_needed": "A doctor will need more records",
    "specialist": "A review of your records raised this",
    "differing_records": "Your records or lists differ",
    "image": "An image you uploaded",
    "general": "A general point",
}
_TRIGGER_TEXT = {
    "patient_question": "You asked about this",
    "missing_information": "Something is missing from your records",
    "uncertainty": "The analysis was unsure about this",
    "disagreement": "The records or perspectives differ here",
    "evidence_gap": "Evidence for this was thin",
    "medication": "This involves a medicine",
    "treatment": "This is about the proposed treatment",
    "unresolved": "This is still open",
}


def validate_questions(
    output: QuestionsModelOutput, known_ids: Collection[str]
) -> tuple[list[ModelQuestion], dict[str, int]]:
    kept: list[ModelQuestion] = []
    dropped: dict[str, int] = {}
    seen: set[str] = set()

    def drop(code: str) -> None:
        dropped[code] = dropped.get(code, 0) + 1

    for q in output.questions:
        text_key = " ".join(q.text.lower().split())
        if text_key in seen:
            drop("duplicate")
        elif not q.text.rstrip().endswith("?"):
            drop("not_a_question")
        elif any(link not in known_ids for link in q.linked_item_ids):
            drop("unknown_link")
        elif lint_text(q.text, "interpretation"):
            drop("unsafe_text")
        else:
            seen.add(text_key)
            kept.append(q)
    return kept[:MAX_QUESTIONS], dropped


def _floor_question(item: SynthesisItem) -> ModelQuestion | None:
    """Only a disagreement needs a fixed floor question: the case's own missing items and medicines already get
    specific questions from the journey, so a generic "anything about my medicines?" is never added."""
    if item.group == "disagreement":
        topic = item.text.split(": ", 1)[-1].strip().rstrip(".")
        if topic.lower().startswith("what the record says"):
            return None  # a quoted record line, not a conflict: the conflict itself has its own question
        text, trigger = (
            f"My records or the reviews of them differ: {topic[:1].lower() + topic[1:]}. "
            "Could you explain why, and what would help settle it?",
            "disagreement",
        )
    else:
        return None
    return make(
        ModelQuestion,
        audience="current_doctor",
        priority=1,
        category=trigger.replace("_", " "),
        text=text,
        trigger_kind=trigger,
        linked_item_ids=[item.id],
    )


def with_floor(questions: list[ModelQuestion], synthesis: Synthesis) -> list[ModelQuestion]:
    covered = {link for q in questions for link in q.linked_item_ids}
    out = list(questions)
    for item in synthesis.items:
        if item.id in covered:
            continue
        added = _floor_question(item)
        if added is not None:
            out.append(added)
    return out


def to_questions(items: list[ModelQuestion], run_id: str) -> list[Question]:
    ordered = sorted(enumerate(items), key=lambda p: (p[1].priority, p[0]))
    out: list[Question] = []
    for n, (_, q) in enumerate(ordered, start=1):
        rank: Rank = q.priority
        out.append(
            make(
                Question,
                id=f"q_{run_id[:8]}_{n}",
                audience=q.audience,
                priority=rank,
                category=q.category,
                text=q.text,
                trigger=_TRIGGER_TEXT[q.trigger_kind],
                linked_item_ids=q.linked_item_ids,
                status="not_asked",
            )
        )
    return out


def _similar(a: str, b: str) -> bool:
    x, y = set(a.lower().split()), set(b.lower().split())
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.8


def combine(
    journey: list[JourneyQuestion],
    model: list[ModelQuestion],
    synthesis: Synthesis,
    run_id: str,
    medicines: Sequence[str] = (),
) -> list[Question]:
    """The final questions: the case-specific ones built from the journey first, then validated model questions that
    say something new, then the disagreement floor. Ranked by priority, capped per audience, numbered from 1."""
    rows: list[tuple[str, int, str, str, str, list[str]]] = [
        (
            q.audience,
            q.priority,
            q.category.replace("_", " "),
            q.text,
            _JOURNEY_TRIGGER[q.category],
            list(q.linked_item_ids),
        )
        for q in journey
    ]
    for q in with_floor(model, synthesis):
        if any(_similar(q.text, r[3]) for r in rows):
            continue
        if q.trigger_kind == "disagreement" and restates(q.text, [r[3] for r in rows], medicines):
            continue  # the same dose conflict is already asked about, with both values
        rows.append(
            (
                q.audience,
                q.priority,
                q.category,
                q.text,
                _TRIGGER_TEXT[q.trigger_kind],
                list(q.linked_item_ids),
            )
        )
    out: list[Question] = []
    taken = {"current_doctor": 0, "second_opinion_doctor": 0}
    ordered = sorted(enumerate(rows), key=lambda p: (p[1][1], p[0]))
    number = 0
    for _, (audience, priority, category, text, trigger, links) in ordered:
        if taken[audience] >= MAX_PER_AUDIENCE[audience]:
            continue
        taken[audience] += 1
        number += 1
        rank: Rank = priority  # type: ignore[assignment]
        out.append(
            make(
                Question,
                id=f"q_{run_id[:8]}_{number}",
                audience=audience,
                priority=rank,
                category=category,
                text=text,
                trigger=trigger,
                linked_item_ids=links,
                status="not_asked",
            )
        )
    return out
