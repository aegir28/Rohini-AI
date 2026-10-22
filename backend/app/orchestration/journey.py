"""Build the patient-journey analysis from verified artifacts (deterministic; no model; nothing invented).

Inputs: the structured case with its facts, the specialist reports, the cross-review and the synthesis. Output: nodes
for the twelve report sections (see `journey_models`), each carrying the ids it rests on, plus the outcome of every
perspective. What the records do not say stays missing: a medicine's purpose is the one the record states, never one
implied by the medicine's name or by a condition the person describes; a test is raised as "ask whether this has been
checked" only when a specialist raised it, the case structuring found the gap, or a documented medicine is usually
reviewed with it (registry/clinical_context.yaml, general background, said to be background).
"""

from app.orchestration.journey_base import BuilderBase
from app.orchestration.journey_closing import ClosingSections
from app.orchestration.journey_gaps import GapSections
from app.orchestration.journey_medicines import MedicineSections
from app.orchestration.journey_models import (
    JOURNEY_SCHEMA_VERSION,
    JourneyAnalysis,
)
from app.orchestration.journey_perspectives import PerspectiveSections
from app.orchestration.journey_records import RecordSections
from app.orchestration.journey_support import (  # re-exported: callers import these from here
    MAX_HIGH_SPECIALIST_FINDINGS as MAX_HIGH_SPECIALIST_FINDINGS,
)
from app.orchestration.journey_support import MAX_MISSING_ITEMS as MAX_MISSING_ITEMS
from app.orchestration.journey_support import JourneyInputs as JourneyInputs
from app.orchestration.journey_support import MedCard as MedCard
from app.orchestration.journey_support import covered_by as covered_by
from app.orchestration.journey_support import dose_and_frequency as dose_and_frequency
from app.orchestration.journey_support import is_plural_noun_phrase as is_plural_noun_phrase
from app.orchestration.journey_support import is_sentence_like as is_sentence_like
from app.orchestration.journey_support import near_duplicate as near_duplicate
from app.orchestration.journey_support import plain as plain


class _Builder(
    RecordSections, MedicineSections, GapSections, PerspectiveSections, ClosingSections, BuilderBase
):
    """The journey builder: one mixin per group of report sections over the shared state in `BuilderBase`."""


def build_journey(inp: JourneyInputs) -> JourneyAnalysis:
    from app.orchestration.journey_questions import build_consult

    b = _Builder(inp)
    b.tests()  # test rows first: a medicine card lists the related results found in them
    b.medicines()
    b.summary()
    b.records()
    b.images_section()
    b.missing()
    b.symptoms_and_treatment()
    outcomes = b.specialists()
    b.sources()
    b.reviewed()
    b.interim_doctor()
    b.uncertainty()
    b.priorities()
    questions, extra = build_consult(b.nodes, b.med_cards, inp)
    for node in extra:
        b.add(node)
    counts: dict[str, int] = {f"section_{n}": sum(1 for x in b.nodes if x.section == n) for n in range(1, 13)}
    counts["medicines"] = len(b.med_cards)
    counts["tests"] = len(b.test_rows)
    for o in outcomes:
        counts[o.outcome] = counts.get(o.outcome, 0) + 1
    counts["questions"] = len(questions)
    return JourneyAnalysis(
        schema_version=JOURNEY_SCHEMA_VERSION,  # type: ignore[arg-type]
        nodes=b.nodes,
        outcomes=outcomes,
        questions=questions,
        counts=counts,
    )
