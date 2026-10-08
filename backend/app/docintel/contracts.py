"""Document-intelligence contracts: what text extraction, classification and fact extraction hand each other.

Contracts and deterministic checks only. Nothing here reads a model or decides what a document means. A future
extractor (local text layer, OCR, a vision model behind the AI gateway) returns these types; the provenance
check below is how the rest of the system refuses a "fact" that cannot be traced to the page it claims.

Evidence always uses `SourceRef` (doc_id, page, snippet), the same shape the patient-facing trace uses, so a
fact extracted here can be followed from the report down to a page without translation.
"""

import re
from typing import Annotated, Literal, Protocol

from pydantic import Field

from app.schemas.common import Confidence, Id, NonEmpty, PageNumber, SourceRef, WireModel

# Mirrors DocumentTypeSchema in frontend/src/domain/schemas.ts.
DocumentType = Literal["lab", "ecg", "prescription", "discharge", "imaging", "consult", "other"]
# What a fact is about. Extend with a migration of the `facts` table when a new category is needed.
FactCategory = Literal[
    "symptom",
    "diagnosis",
    "medication",
    "lab_result",
    "imaging_finding",
    "procedure",
    "history",
    "allergy",
    "recommendation",
    "condition",
    "surgery",
    "vital_sign",
    "measurement",
    "hospitalization",
    "encounter",
    "treatment_history",
    "pathology_finding",
]
EntityType = Literal["condition", "medication", "lab_test", "procedure", "anatomy", "measurement"]
TextLayer = Literal["full", "partial", "none"]


class PageText(WireModel):
    page: PageNumber
    text: str
    # True when the page's text is usable: a PDF text layer, or OCR text that cleared the confidence floor.
    # False for an image-only page nobody could read (no OCR engine, or the engine was not confident).
    has_text_layer: bool
    # Set only for text that came from OCR, never for a text layer. 0..1, as reported by the engine.
    ocr_confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    # How OCR went for this page; absent when the page had a text layer and OCR was never needed.
    #   read            the engine read text and was confident enough to use it
    #   low_confidence  the engine read something but not confidently: the text is discarded
    #   empty           the engine ran and found no text
    #   unavailable     no engine can read this kind of page in this deployment (never a silent empty result)
    #   failed          the engine raised an error
    ocr_status: Literal["read", "low_confidence", "empty", "unavailable", "failed"] | None = None


class DocumentText(WireModel):
    doc_id: Id
    pages: list[PageText]
    extractor: NonEmpty  # which implementation produced it, e.g. "pypdf-text-layer"

    def page_text(self, page: int) -> str | None:
        return next((p.text for p in self.pages if p.page == page), None)

    @property
    def unreadable_reason(self) -> str | None:
        """Why no page of this document could be read, as a fixed code (None when something was read)."""
        if self.text_layer != "none":
            return None
        statuses = {p.ocr_status for p in self.pages}
        for status, code in (
            ("unavailable", "ocr_unavailable"),
            ("failed", "ocr_failed"),
            ("low_confidence", "ocr_low_confidence"),
            ("empty", "ocr_empty"),
        ):
            if status in statuses:
                return code
        return "unreadable"

    @property
    def text_layer(self) -> TextLayer:
        with_text = sum(1 for p in self.pages if p.has_text_layer)
        if not self.pages or with_text == 0:
            return "none"
        return "full" if with_text == len(self.pages) else "partial"


class DocumentMetadata(WireModel):
    """Technical facts about a document: page count, size, hash, how much of it is machine-readable."""

    doc_id: Id
    mime_type: Literal["application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"]
    size_bytes: Annotated[int, Field(ge=0)]
    sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    page_count: PageNumber
    text_layer: TextLayer
    # True when some page has no text layer. OCR is NOT implemented; this only says the gap exists.
    needs_ocr: bool


class DocumentClassification(WireModel):
    doc_id: Id
    document_type: DocumentType
    confidence: Confidence
    # Where in the document the type was recognised (not required: a classifier may use the whole file).
    evidence: list[SourceRef]


class EntityMention(WireModel):
    type: EntityType
    text: NonEmpty
    # Optional normalised form (for example a standard code). Never invented by the contract.
    normalized: str | None = None


class ExtractedFact(WireModel):
    id: Id
    doc_id: Id
    category: FactCategory
    text: NonEmpty
    # Optional structured value for measurements: kept as text so units and ranges are never reinterpreted.
    value: str | None = None
    unit: str | None = None
    # Date the fact is about (not the upload date), as written in the document.
    date: str | None = None
    entities: list[EntityMention]
    confidence: Confidence
    source: SourceRef


class ExtractionBatch(WireModel):
    doc_id: Id
    facts: list[ExtractedFact]


# ── interfaces (implemented by whoever builds the extractor) ───────────────────────────────────────
class TextExtractor(Protocol):
    async def extract(self, data: bytes, mime_type: str, doc_id: str) -> DocumentText: ...


class DocumentClassifier(Protocol):
    async def classify(self, document: DocumentText) -> DocumentClassification: ...


class FactExtractor(Protocol):
    async def extract(
        self, document: DocumentText, classification: DocumentClassification
    ) -> ExtractionBatch: ...


# ── provenance: a deterministic check, not a model ─────────────────────────────────────────────────
Provenance = Literal[
    "verified",
    "wrong_document",
    "page_missing",
    "snippet_too_long",
    "snippet_not_found",
    "value_not_in_source",
]
# A quote, not a page. Longer snippets are rejected (never truncated: cutting a quote can change its meaning).
MAX_SNIPPET_CHARS = 300
_WORDS = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
# Connectors a label may add around the quoted words without claiming anything new.
_CONNECTORS = frozenset(
    {"a", "an", "the", "of", "and", "or", "to", "in", "on", "at", "by", "is", "was", "were", "with", "for"}
)
_SPACE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text).strip().casefold()


class ProvenanceReport(WireModel):
    verdicts: dict[str, Provenance]  # fact id -> verdict

    @property
    def unverified_ids(self) -> list[str]:
        return sorted(i for i, v in self.verdicts.items() if v != "verified")

    @property
    def all_verified(self) -> bool:
        return not self.unverified_ids


def _source_supports(fact: ExtractedFact) -> bool:
    """The fact's own claims (value, unit, date, and every word of its text) are inside the quote it cites,
    so nothing typed from the fact can go beyond what the source says."""
    quote = _norm(fact.source.snippet)

    def inside(field: str) -> bool:  # as a whole token: "g" is not inside "mg", "8.2" is not inside "18.25"
        return re.search(rf"(?<![a-z0-9]){re.escape(_norm(field))}(?![a-z0-9])", quote) is not None

    if any(field and not inside(field) for field in (fact.value, fact.unit, fact.date)):
        return False
    claimed = set(_WORDS.findall(_norm(fact.text))) - _CONNECTORS
    return claimed <= set(_WORDS.findall(quote))


def verify_provenance(batch: ExtractionBatch, document: DocumentText) -> ProvenanceReport:
    """Every fact must cite a page of THIS document, a short snippet that really appears on that page
    (whitespace- and case-insensitive), and its value, unit, date and text must be supported by that snippet.
    A fact that fails is not trustworthy and must not reach the case."""
    verdicts: dict[str, Provenance] = {}
    for fact in batch.facts:
        if fact.doc_id != document.doc_id or fact.source.doc_id != document.doc_id:
            verdicts[fact.id] = "wrong_document"
            continue
        page = document.page_text(fact.source.page)
        if page is None:
            verdicts[fact.id] = "page_missing"
        elif len(fact.source.snippet) > MAX_SNIPPET_CHARS:
            verdicts[fact.id] = "snippet_too_long"
        elif _norm(fact.source.snippet) not in _norm(page):
            verdicts[fact.id] = "snippet_not_found"
        elif not _source_supports(fact):
            verdicts[fact.id] = "value_not_in_source"
        else:
            verdicts[fact.id] = "verified"
    return ProvenanceReport(verdicts=verdicts)


def drop_unverified(batch: ExtractionBatch, report: ProvenanceReport) -> ExtractionBatch:
    """The batch without facts that failed provenance, in original order."""
    return ExtractionBatch(
        doc_id=batch.doc_id, facts=[f for f in batch.facts if report.verdicts.get(f.id) == "verified"]
    )
