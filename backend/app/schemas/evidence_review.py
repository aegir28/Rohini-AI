"""The wire contract of the evidence review endpoints (contract version `prescription-evidence.v1`).

Optional means ABSENT on the wire (never null). Users see words ("clear", "not fully clear"), never
raw scores."""

from typing import Annotated, Any, Literal

from pydantic import Field

from app.docintel.evidence_stage import EvidenceState
from app.docintel.mark_guard import MarkNote
from app.schemas.common import Id, WireModel

ReviewStatus = Literal["unreviewed", "confirmed", "corrected", "rejected"]
Clarity = Literal["clear", "not_fully_clear", "could_not_be_read"]


class Box(WireModel):
    """Normalised (0-1) coordinates relative to the stored image, so the overlay is right at any size."""

    x: float
    y: float
    width: float
    height: float


class ReviewState(WireModel):
    status: ReviewStatus
    version: Annotated[int, Field(ge=0)]
    corrected: dict[str, Any] | None = None


class LineItem(WireModel):
    id: Id
    text: str
    box: Box
    clarity: Clarity
    review: ReviewState
    mark_ids: list[Id] = Field(default_factory=list)


class MarkItem(WireModel):
    id: Id
    mark_type: str
    box: Box
    clarity: Clarity
    detector: str
    detector_version: str
    line_id: Id | None = None
    association: Literal["assigned", "ambiguous", "unassigned"]
    review: ReviewState


class EvidencePageOut(WireModel):
    page: Annotated[int, Field(ge=1)]
    width: Annotated[int, Field(gt=0)]
    height: Annotated[int, Field(gt=0)]
    lines: list[LineItem] = Field(default_factory=list)
    marks: list[MarkItem] = Field(default_factory=list)


class DocumentEvidence(WireModel):
    document_id: Id
    state: EvidenceState
    detector_available: bool
    # A fixed code that names the fix (the screen turns it into words); absent when there is nothing to fix.
    reason_code: str | None = None
    pages: list[EvidencePageOut] = Field(default_factory=list)
    notes: list[MarkNote] = Field(default_factory=list)


class EvidenceReviewData(WireModel):
    schema_version: Literal["prescription-evidence.v1"] = "prescription-evidence.v1"
    case_id: Id
    run_id: Id | None = None
    state: EvidenceState
    documents: list[DocumentEvidence] = Field(default_factory=list)


class ReviewRequest(WireModel):
    contract_version: Literal["prescription-evidence.v1"]
    item_kind: Literal["mark", "line"]
    action: Literal["confirm", "correct", "reject"]
    # 0 for an item nobody has reviewed yet; otherwise the version the client last saw (optimistic
    # concurrency).
    expected_version: Annotated[int, Field(ge=0, le=100000)]
    corrected: dict[str, Any] | None = None
    note: Annotated[str, Field(min_length=1, max_length=300)] | None = None


class ReviewResult(WireModel):
    item_id: Id
    item_kind: Literal["mark", "line"]
    review: ReviewState
