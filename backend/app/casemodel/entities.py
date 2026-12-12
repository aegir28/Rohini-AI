"""Typed case entities (FHIR-like names) with provenance. Only `explicit` facts are presented as facts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["explicit", "derived", "ai_observed", "user_reported"]
DatePrecisionKind = Literal["day", "month", "year", "approx", "unknown"]
Severity = Literal["info", "low", "medium", "high"]
Unreadable = Literal["UNREADABLE"]
UNREADABLE: Unreadable = "UNREADABLE"


class Entity(BaseModel):
    """Common provenance of every entity. `quote` is copied from the page, never reworded."""

    model_config = ConfigDict(extra="forbid")

    id: str
    kind: str
    source: Source
    doc_id: str | None = None
    page: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    quote: str | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] = 0.0
    extractor: str = "unknown"
    fact_id: str | None = None  # the extraction fact this entity was built from (specialists cite these)

    @property
    def is_fact(self) -> bool:
        return self.source == "explicit"


class Document(Entity):
    kind: Literal["Document"] = "Document"
    doc_type: str  # lab | imaging_report | image | prescription | discharge | note | ecg | photo | symptoms | timeline | other
    title: str | None = None
    doc_date: str | None = None  # ISO day when the document states one
    doc_date_text: str | None = None
    patient_name: str | None = None  # a name or initial written on the document; None when it carries none
    clinician: str | None = None
    laterality: list[str] = Field(default_factory=list)
    modality: str | None = None
    views: list[str] = Field(default_factory=list)
    views_count: int | None = None
    has_signature_or_stamp: bool | None = None  # None = not applicable to this kind of document
    other_person: bool = (
        False  # carries a name that cannot be the person's (rule R02): not reported as theirs
    )


class AuthenticityFlag(Entity):
    kind: Literal["AuthenticityFlag"] = "AuthenticityFlag"
    flag: Literal["synthetic_label", "sample_watermark", "missing_signature", "missing_stamp"]
    text: str


class Observation(Entity):
    kind: Literal["Observation"] = "Observation"
    name: str
    value: str | None = None  # exactly as printed; None if absent
    value_num: float | None = None
    unit: str | None = None
    reference_range: str | None = None  # the laboratory's printed range, never a textbook one
    range_low: float | None = None
    range_high: float | None = None
    status: Literal["normal", "low", "high", "no_range", "not_classifiable"] = "no_range"
    range_source: Literal["printed", "usual", "none"] = (
        "none"  # the lab's own range, a reviewed usual one, or none
    )
    interpretation: Literal["negative", "positive"] | None = (
        None  # the lab's own word for a qualitative result
    )
    read_by: Literal["text", "model", "both"] = "model"  # how many independent readings agree on this result
    unreadable: bool = False  # the two readings disagree: never shown as a fact
    critical: bool = False  # far beyond the reviewed critical limits (see registry/lab_ranges.yaml)
    implausible: bool = (
        False  # a value no person can have (rule R09): a likely typing or unit error, never "raised"
    )
    other_person: bool = False  # on a document whose name does not match the person's other papers (rule R02)
    owner_unclear: bool = False  # names conflict and none is the majority: listed, never called "your" result
    date: str | None = None
    date_precision: DatePrecisionKind = "unknown"
    category: Literal["lab", "vital", "measurement", "imaging_finding"] = "lab"
    note: str | None = None


class ImagingStudy(Entity):
    kind: Literal["ImagingStudy"] = "ImagingStudy"
    modality: str  # X-ray | MRI | CT | ultrasound | ECG | photo | imaging
    body_part: str | None = None
    laterality: list[str] = Field(default_factory=list)
    views: list[str] = Field(default_factory=list)
    views_count: int | None = None
    study_date: str | None = None
    is_image: bool = False  # the picture itself (true) or its written report (false)
    findings: list[str] = Field(default_factory=list)  # quotes of what is stated or observed
    checklist: list["ChecklistItem"] = Field(default_factory=list)


class ChecklistItem(BaseModel):
    """One item of the fixed per-modality image checklist. 'cannot determine' is always an allowed answer."""

    model_config = ConfigDict(extra="forbid")

    item: str
    answer: str = "cannot determine"
    view: str | None = None
    region_bbox: tuple[float, float, float, float] | None = None
    agrees_with_report: bool | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] = 0.0


class Condition(Entity):
    kind: Literal["Condition"] = "Condition"
    name: str
    laterality: list[str] = Field(default_factory=list)
    certainty: Literal["documented", "suspected", "reported"] = "documented"


class MedicationStatement(Entity):
    kind: Literal["MedicationStatement"] = "MedicationStatement"
    name: str | Unreadable
    dose: str | None = None
    frequency: str | None = None
    duration: str | None = None
    read_confidence: Annotated[float, Field(ge=0, le=1)] = 0.0
    user_reported_effect: str | None = None
    has_prescription: bool = False
    start_date: str | None = None  # ISO day, only when the record states it
    end_date: str | None = None


class Procedure(Entity):
    kind: Literal["Procedure"] = "Procedure"
    name: str
    date: str | None = None


class Symptom(Entity):
    kind: Literal["Symptom"] = "Symptom"
    name: str
    onset: str | None = None
    severity: Annotated[int, Field(ge=0, le=10)] | None = None
    ongoing: bool | None = None
    # Filled by symptoms.py (merging the same symptom from every source into one):
    key: str | None = None  # the glossary key ("cough"); None for a symptom the glossary does not know
    onset_date: str | None = None  # ISO day the symptom began, when it can be worked out
    asof: str | None = (
        None  # the day a duration was written for (a document's date, or the person's own words)
    )
    duration_days: int | None = None  # how long it had lasted on `asof`
    pattern: Literal["constant", "on_and_off", "worse", "better"] | None = None
    how: str | None = (
        None  # the pattern in the SOURCE's own words ("comes and goes", "at night"); never added by Rohini AI
    )
    current: bool = False  # said by the person today, or marked as continuing
    sources: list[str] = Field(default_factory=list)  # document ids, and "you" for the person's own words


class Event(Entity):
    kind: Literal["Event"] = "Event"
    event_type: Literal["injury", "onset", "encounter", "investigation", "treatment", "other"]
    label: str
    date: str | None = None
    date_precision: DatePrecisionKind = "unknown"
    tolerance_days: int = 0


class Gap(Entity):
    kind: Literal["Gap"] = "Gap"
    rule_id: str
    severity: Severity = "medium"
    text: str
    texts: dict[str, str] = Field(default_factory=dict)  # simple | hi | hinglish wordings of `text`
    why_it_matters: str = ""
    related: list[str] = Field(default_factory=list)  # entity ids that triggered it
    # The record a person can ask a hospital or lab for to close this gap ("the result of the X-ray"), in the four
    # registers (en, simple, hi, hinglish). Empty when no single record would close it.
    ask: dict[str, str] = Field(default_factory=dict)


class Discrepancy(Entity):
    kind: Literal["Discrepancy"] = "Discrepancy"
    rule_id: str
    severity: Severity = "medium"
    text: str  # plain language, never a verdict about a person
    texts: dict[str, str] = Field(default_factory=dict)  # simple | hi | hinglish wordings of `text`
    related: list[str] = Field(default_factory=list)
    side_by_side: list[tuple[str, str]] = Field(default_factory=list)  # (where, what it says)


class CaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["case_model.v1"] = "case_model.v1"
    case_id: str = ""
    documents: list[Document] = Field(default_factory=list)
    authenticity: list[AuthenticityFlag] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    imaging: list[ImagingStudy] = Field(default_factory=list)
    conditions: list[Condition] = Field(default_factory=list)
    medications: list[MedicationStatement] = Field(default_factory=list)
    procedures: list[Procedure] = Field(default_factory=list)
    symptoms: list[Symptom] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    gaps: list[Gap] = Field(default_factory=list)
    discrepancies: list[Discrepancy] = Field(default_factory=list)
    patient_concerns: list[str] = Field(default_factory=list)

    def entities(self) -> list[Entity]:
        return [
            *self.documents,
            *self.authenticity,
            *self.observations,
            *self.imaging,
            *self.conditions,
            *self.medications,
            *self.procedures,
            *self.symptoms,
            *self.events,
            *self.gaps,
            *self.discrepancies,
        ]

    def by_id(self) -> dict[str, Entity]:
        return {e.id: e for e in self.entities()}

    def doc(self, doc_id: str | None) -> Document | None:
        return next((d for d in self.documents if d.id == doc_id), None)


ImagingStudy.model_rebuild()
