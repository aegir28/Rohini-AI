"""The patient-journey analysis: what the case adds up to, before it is laid out as a report.

A `JourneyNode` is one statement for the person, with the ids it rests on (`derived_from`: facts, specialist items,
cross-review rows, other nodes). Nothing in it is free text from a model: every node is built by deterministic code
from the verified case, the specialist artifacts and the synthesis, so the trace can follow any node back to a page.
The report (`report.v2`) is these nodes placed in twelve sections; the questions are built from the same nodes.
"""

from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import Flag, Id, NonEmpty, Rank, WireModel

JOURNEY_SCHEMA_VERSION = "journey.v1"

# The twelve sections of report.v2, in the order a person reads them.
S_SUMMARY, S_RECORDS, S_MEDICINES, S_TESTS, S_MISSING, S_SYMPTOMS = 1, 2, 3, 4, 5, 6
S_SPECIALISTS, S_ISSUES, S_Q_CURRENT, S_Q_SECOND, S_SOURCES, S_SAFETY = 7, 8, 9, 10, 11, 12

Outcome = Literal[
    "material_concern", "discussion_point", "needs_information", "no_material_concern", "unable_to_complete"
]
Priority = Literal["high", "medium", "low"]
NodeKind = Literal["patient_fact", "interpretation"]
QuestionCategory = Literal[
    "medicine",
    "test",
    "treatment",
    "missing_information",
    "symptoms_and_treatment",
    "records_needed",
    "specialist",
    "differing_records",
    "image",
    "general",
]


class JourneyNode(WireModel):
    id: Id
    section: Annotated[int, Field(ge=1, le=12)]
    text: NonEmpty
    kind: NodeKind
    flag: Flag | None = None
    derived_from: list[Id] = Field(default_factory=list)
    meta: dict[str, str] = Field(default_factory=dict)
    priority: Priority | None = None


class SpecialistOutcome(WireModel):
    specialist: Id
    name: NonEmpty
    outcome: Outcome
    # What the outcome rests on, as counts only (the content lives in the specialist artifact and the nodes).
    interpretations: int = 0
    missing_items: int = 0
    questions: int = 0
    concerns: int = 0
    report_id: Id | None = None


class JourneyQuestion(WireModel):
    audience: Literal["current_doctor", "second_opinion_doctor"]
    priority: Rank
    category: QuestionCategory
    text: NonEmpty
    linked_item_ids: Annotated[list[Id], Field(min_length=1)]


class JourneyAnalysis(WireModel):
    schema_version: Literal["journey.v1"]
    nodes: list[JourneyNode]
    outcomes: list[SpecialistOutcome]
    questions: list[JourneyQuestion]
    counts: dict[str, int]

    def node(self, node_id: str) -> JourneyNode | None:
        return next((n for n in self.nodes if n.id == node_id), None)

    def section(self, number: int) -> list[JourneyNode]:
        return [n for n in self.nodes if n.section == number]
