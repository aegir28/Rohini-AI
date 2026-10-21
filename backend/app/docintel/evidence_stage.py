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
import shutil
import subprocess
from typing import Annotated, Literal

from PIL import Image, ImageOps
from pydantic import Field

from app.docintel import mark_detector
from app.docintel.evidence import (
    EvidenceDimensions,
    EvidenceGeometry,
    PrescriptionEvidence,
    PrescriptionEvidencePage,
    PrintedOcrSpan,
)
from app.docintel.mark_detector import MarkDetectionResult
from app.docintel.ocr import tesseract_languages
from app.schemas.common import Id, WireModel

logger = logging.getLogger("advisorai.docintel")

EvidenceState = Literal["ok", "not_present", "unreadable", "detector_unavailable", "low_confidence"]
ARTIFACT_KIND = "prescription_evidence"
# The stored-artifact schema id; the payload contract itself is prescription-evidence.v1.
ARTIFACT_SCHEMA = "prescription_evidence.v1"
DETECT_MAX_SIDE = (
    1000  # the pure-Python detector looks at a reduced copy; boxes are normalised so nothing changes
)
LOW_OCR_CONFIDENCE = 0.5
OCR_TIMEOUT_SECONDS = 25.0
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


def printed_line_spans(
    data: bytes, *, document_ref: str, page: int = 1
) -> tuple[list[PrintedOcrSpan], float] | None:
    """Printed/handwritten text lines with their boxes (normalised) and the mean confidence 0-1, or None
    when no OCR
    engine can give boxes here (tesseract missing or failed). Never raises."""
    if shutil.which("tesseract") is None:
        return None
    try:
        with Image.open(io.BytesIO(data)) as opened:
            width, height = ImageOps.exif_transpose(opened).size
            oriented = io.BytesIO()
            ImageOps.exif_transpose(opened).convert("RGB").save(oriented, format="PNG")
        proc = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", tesseract_languages(), "tsv"],
            input=oriented.getvalue(),
            capture_output=True,
            timeout=OCR_TIMEOUT_SECONDS,
            check=False,
        )
        if proc.returncode != 0:
            return None
        return _spans_from_tsv(
            proc.stdout.decode("utf-8", errors="replace"), width, height, document_ref, page
        )
    except Exception as exc:  # the reader must never be the reason a run fails
        logger.warning("ocr boxes failed error=%s", type(exc).__name__)
        return None


def _spans_from_tsv(
    tsv: str, width: int, height: int, document_ref: str, page: int
) -> tuple[list[PrintedOcrSpan], float]:
    lines: dict[tuple[str, str, str, str], list[tuple[str, float, int, int, int, int]]] = {}
    for row in tsv.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or not cols[11].strip():
            continue
        try:
            conf = float(cols[10])
            left, top, w, h = (int(cols[i]) for i in (6, 7, 8, 9))
        except ValueError:
            continue
        if conf < 0 or w <= 0 or h <= 0:
            continue
        lines.setdefault((cols[1], cols[2], cols[3], cols[4]), []).append(
            (cols[11].strip(), conf / 100, left, top, w, h)
        )
    spans: list[PrintedOcrSpan] = []
    scores: list[float] = []
    for n, words in enumerate(lines.values()):
        x0 = min(w[2] for w in words)
        y0 = min(w[3] for w in words)
        x1 = max(w[2] + w[4] for w in words)
        y1 = max(w[3] + w[5] for w in words)
        conf = sum(w[1] for w in words) / len(words)
        scores.append(conf)
        x, y = x0 / width, y0 / height
        spans.append(
            PrintedOcrSpan(
                id=f"ocr_{page}_{n}",
                page=page,
                text=" ".join(w[0] for w in words),
                geometry=EvidenceGeometry(
                    x=x, y=y, width=min((x1 - x0) / width, 1 - x), height=min((y1 - y0) / height, 1 - y)
                ),
                confidence=round(conf, 3),
                source_ref=document_ref,
            )
        )
    return spans, (sum(scores) / len(scores) if scores else 0.0)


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
    ocr: tuple[list[PrintedOcrSpan], float] | None,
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
    spans, ocr_conf = ocr if ocr is not None else ([], 0.0)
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
    low = bool(spans) and ocr_conf < LOW_OCR_CONFIDENCE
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
    # A low-confidence reading links no mark to a printed line (a guess would look like evidence).
    if low:
        pages = [
            p.model_copy(
                update={
                    "annotations": [
                        a.model_copy(
                            update={
                                "association_state": "unassigned",
                                "medication_row_id": None,
                                "evidence_refs": [],
                            }
                        )
                        for a in p.annotations
                    ],
                    "medication_associations": [],
                }
            )
            for p in pages
        ]
    result = result.model_copy(update={"pages": pages})
    evidence = base.model_copy(update={"pages": pages, "detector_available": True})
    bundle = EvidenceBundle(
        document_id=document_id,
        state="low_confidence" if low else "ok",
        evidence=evidence,
        marks=result,
        image_width=width,
        image_height=height,
    )
    if low:
        bundle = bundle.model_copy(update={"reason_code": "ocr_low_confidence"})
    return bundle


async def build_bundle(document_id: str, data: bytes, *, poor_quality: bool = False) -> EvidenceBundle:
    """Run OCR boxes and the detector off the event loop, each with its own time limit; never raises."""
    ref = f"document:{document_id}"
    try:
        ocr = await asyncio.wait_for(
            asyncio.to_thread(printed_line_spans, data, document_ref=ref), OCR_TIMEOUT_SECONDS + 5
        )
    # broad on purpose: the evidence reader is optional; a failure becomes a fixed state, never a failed run
    except Exception:
        ocr = None
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(build_bundle_sync, document_id, data, ocr=ocr, poor_quality=poor_quality),
            DETECT_TIMEOUT_SECONDS,
        )
    # broad on purpose: the evidence reader is optional; a failure becomes a fixed state, never a failed run
    except Exception as exc:
        logger.warning("evidence build timed out or failed doc=%s error=%s", document_id, type(exc).__name__)
        return EvidenceBundle(
            document_id=document_id, state="detector_unavailable", reason_code="detector_timeout"
        )
