"""report.v2: the patient-facing report, laid out as the patient's journey.

Exactly 12 sections; every claim is traceable."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .common import ContentKind, Flag, Id, IsoDate, NonEmpty, WireModel

REPORT_SCHEMA_VERSION = "report.v2"
SECTION_COUNT = 12

ReportSectionType = Literal[
    "bullets",
    "medicines",
    "tests",
    "missing",
    "specialists",
    "priorities",
    "questions",
    "references",
    "disclaimer",
]
QuestionAudience = Literal["current_doctor", "second_opinion_doctor"]


class ReportItem(WireModel):
    # Stable ID used for traceability. Only fixed template text has none.
    id: Id | None = None
    text: NonEmpty
    kind: ContentKind
    flag: Flag | None = None
    evidence_ids: list[Id]
    meta: dict[str, str] | None = None

    @model_validator(mode="after")
    def _non_template_items_are_traceable(self) -> Self:
        if self.kind != "template" and not (self.id and self.evidence_ids):
            raise ValueError("every non-template report item needs an id and at least one evidence ID")
        return self


class ReportSection(WireModel):
    number: Annotated[int, Field(ge=1, le=SECTION_COUNT)]
    type: ReportSectionType
    items: list[ReportItem]
    question_audience: QuestionAudience | None = None


class PatientReport(WireModel):
    schema_version: Literal["report.v2"]
    id: Id
    case_id: Id
    run_id: Id
    generated_at: IsoDate
    sections: list[ReportSection]
    # `ready`: the report meets the configured readability requirement. `needs_review`: it does not; it is
    # marked as such and never presented as a normal final report. Absent on reports that predate the field.
    review_status: Literal["ready", "needs_review"] | None = None
    review_reasons: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]] | None = None

    @model_validator(mode="after")
    def _exactly_the_twelve_sections(self) -> Self:
        numbers = [s.number for s in self.sections]
        if numbers != list(range(1, SECTION_COUNT + 1)):
            raise ValueError("a report has exactly the 12 blueprint sections, numbered 1..12 in order")
        return self
