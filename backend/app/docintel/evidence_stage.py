"""Build the stored evidence for one prescription image: printed lines with their boxes, plus the marks
seen on the page.

Everything here is observation only. The page is shown to the person with boxes drawn from normalised
(0-1) coordinates
that refer to the stored ORIGINAL image (as the browser displays it), so the overlay is exact. The text
readers use the
repaired copy; the detector looks at the original so the two never disagree about where something is.

A state is always explicit (never an empty list that looks like "nothing found"):
  ok                  the page was read and checked for marks
  not_present         no prescription image in the case (no artifact is stored)
  unreadable          the image could not be opened or is too poor to look at
  detector_unavailable the mark detector failed or timed out; the printed lines (if any) are still kept
  low_confidence      the printed text was read with low confidence; marks are shown but linked to no line
"""

import asyncio
import io
import logging
from typing import Annotated, Literal

from PIL import Image, ImageOps
from pydantic import Field

from app.docintel import mark_detector
from app.docintel.evidence import (
    EvidenceDimensions,
    PrescriptionEvidence,
    PrescriptionEvidencePage,
    PrintedOcrSpan,
)
from app.docintel.mark_detector import MarkDetectionResult
from app.schemas.common import Id, WireModel

logger = logging.getLogger("advisorai.docintel")

EvidenceState = Literal["ok", "not_present", "unreadable", "detector_unavailable", "low_confidence"]
ARTIFACT_KIND = "prescription_evidence"
# The stored-artifact schema id; the payload contract itself is prescription-evidence.v1.
ARTIFACT_SCHEMA = "prescription_evidence.v1"
DETECT_MAX_SIDE = (
    1000  # the pure-Python detector looks at a reduced copy; boxes are normalised so nothing changes
)
DETECT_TIMEOUT_SECONDS = 20.0


class EvidenceBundle(WireModel):
    """What is stored per prescription image (artifact kind `prescription_evidence`, key = the document
    id)."""

    schema_version: Literal["prescription_evidence.v1"] = "prescription_evidence.v1"
    document_id: Id
    state: EvidenceState
    reason_code: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")] | None = None
    evidence: PrescriptionEvidence | None = None
    marks: MarkDetectionResult | None = None
    image_width: Annotated[int, Field(gt=0)] | None = None
    image_height: Annotated[int, Field(gt=0)] | None = None


def _reduced(data: bytes) -> tuple[bytes, int, int]:
    """(a reduced copy for the detector, original width, original height); the original is never changed."""
    with Image.open(io.BytesIO(data)) as opened:
        oriented = ImageOps.exif_transpose(opened).convert("RGB")
        width, height = oriented.size
        scale = DETECT_MAX_SIDE / max(width, height)
        if scale < 1:
            oriented = oriented.resize(
                (max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.LANCZOS
            )
        out = io.BytesIO()
        oriented.save(out, format="PNG")
    return out.getvalue(), width, height


def build_bundle_sync(
    document_id: str,
    data: bytes,
    *,
    poor_quality: bool = False,
) -> EvidenceBundle:
    """The evidence of one image. Pure code, no network. Never raises: a failure is a state."""
    ref = f"document:{document_id}"
    try:
        reduced, width, height = _reduced(data)
    # broad on purpose: the evidence reader is optional; a failure becomes a fixed state, never a failed run
    except Exception:
        return EvidenceBundle(document_id=document_id, state="unreadable", reason_code="image_not_readable")
    if poor_quality:
        return EvidenceBundle(
            document_id=document_id,
            state="unreadable",
            reason_code="image_quality_poor",
            image_width=width,
            image_height=height,
        )
    spans: list[PrintedOcrSpan] = []
    base_page = PrescriptionEvidencePage(
        page=1,
        dimensions=EvidenceDimensions(width=width, height=height),
        coordinate_system="normalized_0_1",
        printed_ocr=spans,
        source_image_ref=ref,
    )
    base = PrescriptionEvidence(
        schema_version="prescription-evidence.v1",
        document_id=document_id,
        source_document_ref=ref,
        coordinate_system="normalized_0_1",
        pages=[base_page],
        generated_by=f"{mark_detector.DETECTOR_NAME}/{mark_detector.DETECTOR_VERSION}",
        detector_available=False,
    )
    try:
        result = mark_detector.detect_evidence_marks(base, {1: reduced})
    # broad on purpose: the evidence reader is optional; a failure becomes a fixed state, never a failed run
    except Exception as exc:
        logger.warning("mark detector failed doc=%s error=%s", document_id, type(exc).__name__)
        return EvidenceBundle(
            document_id=document_id,
            state="detector_unavailable",
            reason_code="detector_failed",
            evidence=base,
            image_width=width,
            image_height=height,
        )
    # The detector measured the reduced copy; the stored size is the original's (coordinates are normalised).
    pages = [
        p.model_copy(update={"dimensions": EvidenceDimensions(width=width, height=height)})
        for p in result.pages
    ]
    result = result.model_copy(update={"pages": pages})
    evidence = base.model_copy(update={"pages": pages, "detector_available": True})
    bundle = EvidenceBundle(
        document_id=document_id,
        state="ok",
        evidence=evidence,
        marks=result,
        image_width=width,
        image_height=height,
    )
    return bundle


async def build_bundle(document_id: str, data: bytes, *, poor_quality: bool = False) -> EvidenceBundle:
    """Run the mark detector off the event loop with its own time limit; never raises.
    There is no printed-line reader, so no mark is linked to a printed line."""
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(build_bundle_sync, document_id, data, poor_quality=poor_quality),
            DETECT_TIMEOUT_SECONDS,
        )
    # broad on purpose: the evidence reader is optional; a failure becomes a fixed state, never a failed run
    except Exception as exc:
        logger.warning("evidence build timed out or failed doc=%s error=%s", document_id, type(exc).__name__)
        return EvidenceBundle(
            document_id=document_id, state="detector_unavailable", reason_code="detector_timeout"
        )
