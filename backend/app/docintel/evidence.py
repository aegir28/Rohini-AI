"""Versioned, provenance-preserving prescription evidence contracts.

This module describes observations only. It does not detect marks or interpret medication instructions.
"""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.schemas.common import Id, NonEmpty, WireModel

EvidenceSchemaVersion = Literal["prescription-evidence.v1"]
CoordinateSystem = Literal["normalized_0_1", "pixel"]
AnnotationType = Literal[
    "tick_check",
    "cross",
    "circle",
    "underline",
    "strike_through",
    "arrow",
    "handwritten_correction",
    "checkbox",
    "unknown",
]
AssociationState = Literal["assigned", "ambiguous", "unassigned"]


class EvidenceDimensions(WireModel):
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]


class EvidenceGeometry(WireModel):
    x: Annotated[float, Field(ge=0)]
    y: Annotated[float, Field(ge=0)]
    width: Annotated[float, Field(gt=0)]
    height: Annotated[float, Field(gt=0)]
    polygon: list[tuple[float, float]] | None = None


class PrintedOcrSpan(WireModel):
    id: Id
    page: Annotated[int, Field(ge=1)]
    text: NonEmpty
    geometry: EvidenceGeometry
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    source_ref: NonEmpty


class AnnotationCandidate(WireModel):
    id: Id
    page: Annotated[int, Field(ge=1)]
    annotation_type: AnnotationType
    geometry: EvidenceGeometry
    detector: NonEmpty
    detector_version: NonEmpty
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    uncertain: bool = True
    association_state: AssociationState = "unassigned"
    medication_row_id: Id | None = None
    evidence_refs: list[Id] = Field(default_factory=list)

    @model_validator(mode="after")
    def association_requires_row(self) -> "AnnotationCandidate":
        if self.association_state == "assigned" and not self.medication_row_id:
            raise ValueError("assigned annotation requires medication_row_id")
        if self.association_state != "assigned" and self.medication_row_id:
            raise ValueError("only assigned annotations may reference a medication row")
        return self


class MedicationRowAssociation(WireModel):
    id: Id
    row_id: Id
    annotation_ids: list[Id]
    state: AssociationState = "unassigned"
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    evidence_refs: list[Id] = Field(default_factory=list)


class PrescriptionEvidencePage(WireModel):
    page: Annotated[int, Field(ge=1)]
    dimensions: EvidenceDimensions
    coordinate_system: CoordinateSystem
    printed_ocr: list[PrintedOcrSpan] = Field(default_factory=list)
    annotations: list[AnnotationCandidate] = Field(default_factory=list)
    medication_associations: list[MedicationRowAssociation] = Field(default_factory=list)
    source_image_ref: NonEmpty

    @model_validator(mode="after")
    def validate_geometry(self) -> "PrescriptionEvidencePage":
        items: list[PrintedOcrSpan | AnnotationCandidate] = [*self.printed_ocr, *self.annotations]
        for item in items:
            box = item.geometry
            limit_x, limit_y = (
                (1.0, 1.0)
                if self.coordinate_system == "normalized_0_1"
                else (self.dimensions.width, self.dimensions.height)
            )
            if box.x + box.width > limit_x or box.y + box.height > limit_y:
                raise ValueError("evidence geometry is outside page dimensions")
            if box.polygon and any(x < 0 or y < 0 or x > limit_x or y > limit_y for x, y in box.polygon):
                raise ValueError("evidence polygon is outside page dimensions")
        return self


class PrescriptionEvidence(WireModel):
    schema_version: EvidenceSchemaVersion
    document_id: Id
    source_document_ref: NonEmpty
    coordinate_system: CoordinateSystem
    pages: list[PrescriptionEvidencePage]
    generated_by: NonEmpty
    detector_available: bool = False

    @model_validator(mode="after")
    def validate_page_numbers(self) -> "PrescriptionEvidence":
        if not self.pages:
            raise ValueError("evidence must contain at least one page")
        if len({page.page for page in self.pages}) != len(self.pages):
            raise ValueError("evidence page numbers must be unique")
        return self
