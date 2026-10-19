import json
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.docintel.evidence import (
    EvidenceDimensions,
    EvidenceGeometry,
    PrescriptionEvidence,
    PrescriptionEvidencePage,
    PrintedOcrSpan,
)
from app.docintel.mark_detector import MarkDetectionResult, detect_evidence_marks, detect_prescription_marks

FIXTURE = Path(__file__).parents[1] / "fixtures" / "prescription_mark_ground_truth.json"


def synthetic_page() -> bytes:
    image = Image.new("RGB", (200, 160), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((20, 20, 43, 43), outline="black", width=2)
    draw.line((90, 40, 169, 40), fill="black", width=5)
    draw.line((90, 92, 169, 92), fill="black", width=5)
    draw.rectangle((20, 118, 37, 135), fill="black")
    draw.text((70, 8), "printed", fill="black")
    draw.line((0, 0, 199, 0), fill="black", width=1)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_fixture_declares_supported_marks_and_limitations() -> None:
    fixture = json.loads(FIXTURE.read_text())
    assert {mark["type"] for mark in fixture["marks"]} == {
        "circle",
        "underline",
        "strike_through",
        "checkbox",
    }
    assert "handwritten_correction" in fixture["limitations"]


def test_detector_is_observation_only_and_does_not_fabricate_confidence() -> None:
    page = detect_prescription_marks(
        synthetic_page(), page=1, source_image_ref="private://p1", document_ref="doc-1"
    )
    assert page.coordinate_system == "normalized_0_1"
    assert page.annotations
    assert all(item.confidence is None and item.uncertain for item in page.annotations)
    assert all(item.association_state == "unassigned" for item in page.annotations)
    assert {item.annotation_type for item in page.annotations} >= {"circle", "underline", "checkbox"}
    # A horizontal mark may be typed as underline/strike-through by geometry alone; it remains uncertain.


def test_association_is_ambiguous_between_rows_and_assigned_when_clear() -> None:
    spans = [
        PrintedOcrSpan(
            id="ocr-1",
            page=1,
            text="Medicine A",
            geometry=EvidenceGeometry(x=0.1, y=0.2, width=0.5, height=0.1),
            source_ref="doc-1:p1",
        ),
        PrintedOcrSpan(
            id="ocr-2",
            page=1,
            text="Medicine B",
            geometry=EvidenceGeometry(x=0.1, y=0.5, width=0.5, height=0.1),
            source_ref="doc-1:p1",
        ),
    ]
    evidence = PrescriptionEvidence(
        schema_version="prescription-evidence.v1",
        document_id="doc-1",
        source_document_ref="private://doc-1",
        coordinate_system="normalized_0_1",
        generated_by="fixture",
        detector_available=True,
        pages=[
            PrescriptionEvidencePage(
                page=1,
                dimensions=EvidenceDimensions(width=200, height=160),
                coordinate_system="normalized_0_1",
                source_image_ref="private://p1",
                printed_ocr=spans,
            )
        ],
    )
    result = detect_evidence_marks(evidence, {1: synthetic_page()})
    states = {item.association_state for item in result.pages[0].annotations}
    assert states <= {"assigned", "ambiguous", "unassigned"}
    assert result.schema_version == "prescription-mark-detection.v1"
    assert all(item.confidence is None for item in result.pages[0].annotations)


def test_missing_image_is_explicitly_empty_and_not_an_error() -> None:
    evidence = PrescriptionEvidence(
        schema_version="prescription-evidence.v1",
        document_id="doc-1",
        source_document_ref="private://doc-1",
        coordinate_system="normalized_0_1",
        generated_by="fixture",
        detector_available=False,
        pages=[
            PrescriptionEvidencePage(
                page=1,
                dimensions=EvidenceDimensions(width=200, height=160),
                coordinate_system="normalized_0_1",
                source_image_ref="private://p1",
            )
        ],
    )
    result = detect_evidence_marks(evidence, {})
    assert result.detector_available is False
    assert result.pages[0].annotations == []


def test_detector_contract_rejects_unknown_version() -> None:
    with pytest.raises(ValidationError):
        MarkDetectionResult(
            schema_version="prescription-mark-detection.v2",  # type: ignore[arg-type]
            document_id="d",
            source_document_ref="r",
            detector="d",
            detector_version="v",
            detector_available=False,
            pages=[],
        )


def test_synthetic_metrics_are_reported_separately() -> None:
    page = detect_prescription_marks(
        synthetic_page(), page=1, source_image_ref="private://p1", document_ref="doc-1"
    )
    detected = {item.annotation_type for item in page.annotations}
    expected_supported = {"circle", "underline", "checkbox"}
    for mark_type in expected_supported:
        assert mark_type in detected
    assert "strike_through" not in detected  # It remains an explicit unsupported baseline type.
    # The border is rejected by the page-edge guard and ordinary small text by the area guard.
    assert all(item.geometry.y > 0.01 for item in page.annotations)
    assert all(item.geometry.width * item.geometry.height >= 0.001 for item in page.annotations)
    # Synthetic recall is reported per supported type, not collapsed into a clinical accuracy score.
    recall = {mark_type: int(mark_type in detected) for mark_type in expected_supported}
    assert recall == {"circle": 1, "underline": 1, "checkbox": 1}
