"""Deterministic, observation-only prescription mark detection.

This is intentionally a conservative baseline, not a clinical or ML detector. It uses Pillow to find
connected dark components and classifies only simple geometric candidates. Confidence is omitted because
these rules do not produce calibrated probabilities. A future detector can implement the same protocol.
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass
from io import BytesIO
from typing import Literal, Protocol

from PIL import Image, ImageOps
from pydantic import Field, model_validator

from app.docintel.evidence import (
    AnnotationCandidate,
    AnnotationType,
    EvidenceDimensions,
    EvidenceGeometry,
    MedicationRowAssociation,
    PrescriptionEvidence,
    PrescriptionEvidencePage,
    PrintedOcrSpan,
)
from app.schemas.common import Id, NonEmpty, WireModel

DETECTOR_NAME = "pillow-geometric-mark-detector"
DETECTOR_VERSION = "mark-detector.v1"
MIN_COMPONENT_PIXELS = 4
MAX_COMPONENT_AREA_RATIO = 0.04
ROW_AMBIGUITY_GAP = 0.08


class MarkDetectionResult(WireModel):
    schema_version: Literal["prescription-mark-detection.v1"]
    document_id: Id
    source_document_ref: NonEmpty
    detector: NonEmpty
    detector_version: NonEmpty
    detector_available: bool
    pages: list[PrescriptionEvidencePage] = Field(default_factory=list)

    @model_validator(mode="after")
    def page_refs_match(self) -> MarkDetectionResult:
        if not self.pages:
            raise ValueError("detector result must contain at least one page")
        return self


class MarkDetector(Protocol):
    name: str
    version: str

    def detect(
        self, image: bytes, *, page: int, source_image_ref: str, document_ref: str
    ) -> PrescriptionEvidencePage: ...


@dataclass(frozen=True)
class _Component:
    x: int
    y: int
    width: int
    height: int
    pixels: int


def _stable_id(prefix: str, *parts: object) -> str:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _components(image: Image.Image) -> list[_Component]:
    gray = ImageOps.grayscale(image)
    threshold = 150
    width, height = gray.size
    pixels = gray.tobytes()  # row-major, one byte per pixel (typed, and faster than per-pixel access)
    seen: set[tuple[int, int]] = set()
    output: list[_Component] = []
    for y in range(height):
        for x in range(width):
            if (x, y) in seen or pixels[y * width + x] > threshold:
                continue
            queue = deque([(x, y)])
            seen.add((x, y))
            points: list[tuple[int, int]] = []
            while queue:
                px, py = queue.popleft()
                points.append((px, py))
                for nx, ny in ((px - 1, py), (px + 1, py), (px, py - 1), (px, py + 1)):
                    if (
                        0 <= nx < width
                        and 0 <= ny < height
                        and (nx, ny) not in seen
                        and pixels[ny * width + nx] <= threshold
                    ):
                        seen.add((nx, ny))
                        queue.append((nx, ny))
            if len(points) < MIN_COMPONENT_PIXELS:
                continue
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            output.append(
                _Component(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, len(points))
            )
    return output


def _classify(component: _Component, image_area: int) -> AnnotationType | None:
    area = component.width * component.height
    area_ratio = area / image_area
    if area_ratio > MAX_COMPONENT_AREA_RATIO or area_ratio < 0.001:
        return None
    ratio = component.width / component.height
    fill = component.pixels / area
    if 0.65 <= ratio <= 1.5 and fill < 0.72:
        return "circle"
    if ratio >= 2.8 and component.height <= 12:
        return "underline"
    if ratio <= 0.36 and component.width <= 12:
        return "strike_through"
    if 0.55 <= ratio <= 1.8 and fill >= 0.35:
        return "checkbox"
    # A compact diagonal/cross-like connected component is observable, but not reliably typed.
    if 0.4 <= ratio <= 2.5:
        return "unknown"
    return None


def _geometry(component: _Component, width: int, height: int) -> EvidenceGeometry:
    return EvidenceGeometry(
        x=component.x / width,
        y=component.y / height,
        width=component.width / width,
        height=component.height / height,
    )


def _row_id(span: PrintedOcrSpan) -> str:
    return _stable_id("row", span.page, round(span.geometry.y, 3), span.text[:80])


def _associate(
    candidates: list[AnnotationCandidate], spans: list[PrintedOcrSpan]
) -> tuple[list[AnnotationCandidate], list[MedicationRowAssociation]]:
    rows: dict[str, tuple[float, float, float, float]] = {}
    for span in spans:
        row_id = _row_id(span)
        box = span.geometry
        rows[row_id] = (box.x, box.y, box.x + box.width, box.y + box.height)
    associations: dict[str, list[str]] = {row_id: [] for row_id in rows}
    updated: list[AnnotationCandidate] = []
    for candidate in candidates:
        box = candidate.geometry
        cx, cy = box.x + box.width / 2, box.y + box.height / 2
        scored: list[tuple[float, str]] = []
        for row_id, (left, top, right, bottom) in rows.items():
            dx = max(left - cx, 0, cx - right)
            dy = max(top - cy, 0, cy - bottom)
            distance = dx + dy
            overlap = max(0.0, min(box.y + box.height, bottom) - max(box.y, top))
            score = distance - overlap * 0.5
            scored.append((score, row_id))
        scored.sort()
        if not scored:
            updated.append(candidate)
            continue
        best_score, best_id = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else None
        if second_score is not None and second_score - best_score < ROW_AMBIGUITY_GAP:
            updated.append(candidate.model_copy(update={"association_state": "ambiguous"}))
            continue
        if best_score > 0.18:
            updated.append(candidate)
            continue
        associations[best_id].append(candidate.id)
        updated.append(
            candidate.model_copy(
                update={
                    "association_state": "assigned",
                    "medication_row_id": best_id,
                    "evidence_refs": [candidate.id],
                }
            )
        )
    row_results = [
        MedicationRowAssociation(
            id=_stable_id("assoc", row_id),
            row_id=row_id,
            annotation_ids=annotation_ids,
            state="assigned" if annotation_ids else "unassigned",
            evidence_refs=list(annotation_ids),
        )
        for row_id, annotation_ids in associations.items()
    ]
    return updated, row_results


class PillowGeometricMarkDetector:
    name = DETECTOR_NAME
    version = DETECTOR_VERSION

    def detect(
        self, image: bytes, *, page: int, source_image_ref: str, document_ref: str
    ) -> PrescriptionEvidencePage:
        with Image.open(BytesIO(image)) as opened:
            normalized = ImageOps.exif_transpose(opened).convert("RGB")
            width, height = normalized.size
            components = _components(normalized)
        candidates: list[AnnotationCandidate] = []
        for index, component in enumerate(components):
            if (
                component.x == 0
                or component.y == 0
                or component.x + component.width == width
                or component.y + component.height == height
            ):
                continue
            annotation_type = _classify(component, width * height)
            if annotation_type is None:
                continue
            candidate_id = _stable_id("mark", document_ref, page, index, component.x, component.y)
            candidates.append(
                AnnotationCandidate(
                    id=candidate_id,
                    page=page,
                    annotation_type=annotation_type,
                    geometry=_geometry(component, width, height),
                    detector=self.name,
                    detector_version=self.version,
                    uncertain=True,
                )
            )
        annotations, associations = _associate(candidates, [])
        return PrescriptionEvidencePage(
            page=page,
            dimensions=EvidenceDimensions(width=width, height=height),
            coordinate_system="normalized_0_1",
            source_image_ref=source_image_ref,
            annotations=annotations,
            medication_associations=associations,
        )


def detect_evidence_marks(
    evidence: PrescriptionEvidence,
    images_by_page: dict[int, bytes],
) -> MarkDetectionResult:
    """Run the detector for pages with private source bytes; missing bytes remain unavailable."""
    detector = PillowGeometricMarkDetector()
    pages: list[PrescriptionEvidencePage] = []
    for page in evidence.pages:
        image = images_by_page.get(page.page)
        if image is None:
            pages.append(
                page.model_copy(
                    update={
                        "annotations": [],
                        "medication_associations": [],
                        "source_image_ref": page.source_image_ref,
                    }
                )
            )
            continue
        detected = detector.detect(
            image, page=page.page, source_image_ref=page.source_image_ref, document_ref=evidence.document_id
        )
        annotations, associations = _associate(detected.annotations, page.printed_ocr)
        pages.append(
            detected.model_copy(
                update={
                    "printed_ocr": page.printed_ocr,
                    "annotations": annotations,
                    "medication_associations": associations,
                }
            )
        )
    return MarkDetectionResult(
        schema_version="prescription-mark-detection.v1",
        document_id=evidence.document_id,
        source_document_ref=evidence.source_document_ref,
        detector=detector.name,
        detector_version=detector.version,
        detector_available=bool(images_by_page),
        pages=pages,
    )


def detect_prescription_marks(
    image: bytes,
    *,
    page: int,
    source_image_ref: str,
    document_ref: str,
    printed_ocr: list[PrintedOcrSpan] | None = None,
) -> PrescriptionEvidencePage:
    """Detect visual observations and associate them to existing OCR spans only."""
    detector = PillowGeometricMarkDetector()
    result = detector.detect(image, page=page, source_image_ref=source_image_ref, document_ref=document_ref)
    if printed_ocr:
        annotations, associations = _associate(result.annotations, printed_ocr)
        return result.model_copy(
            update={
                "printed_ocr": printed_ocr,
                "annotations": annotations,
                "medication_associations": associations,
            }
        )
    return result
