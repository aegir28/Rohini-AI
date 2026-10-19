"""Evidence for one prescription image: explicit states, normalised boxes, the stored size of the original."""

import io

import pytest
from PIL import Image, ImageDraw

from app.docintel import evidence_stage as es
from app.docintel import mark_detector
from app.docintel.evidence import PrintedOcrSpan
from app.docintel.evidence_stage import EvidenceBundle, build_bundle, build_bundle_sync

pytestmark = pytest.mark.anyio


def page_png(marks: str = "strike", size: tuple[int, int] = (1200, 1600), angle: float = 0) -> bytes:
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    for i in range(6):
        d.text((120, 200 + i * 120), f"Tab Paracetamol 500 mg BD x 5 days {i}", fill="black")
    if marks == "strike":
        d.line((100, 330, 900, 330), fill="black", width=5)
    if marks == "circle":
        d.ellipse((60, 510, 110, 560), outline="black", width=4)
    if marks == "cross":
        d.line((60, 510, 110, 560), fill="black", width=4)
        d.line((60, 560, 110, 510), fill="black", width=4)
    if angle:
        img = img.rotate(angle, expand=True, fillcolor="white")
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def span(i: int, y: float, conf: float) -> PrintedOcrSpan:
    from app.docintel.evidence import EvidenceGeometry

    return PrintedOcrSpan(
        id=f"ocr_1_{i}",
        page=1,
        text=f"Tab Paracetamol 500 mg BD x 5 days {i}",
        geometry=EvidenceGeometry(x=0.1, y=y, width=0.5, height=0.03),
        confidence=conf,
        source_ref="document:d1",
    )


def test_a_page_with_marks_is_ok_with_normalised_boxes_and_the_original_size() -> None:
    b = build_bundle_sync("d1", page_png("strike"), ocr=None)
    assert b.state == "ok" and b.evidence is not None and b.marks is not None
    assert (b.image_width, b.image_height) == (1200, 1600), "the stored size of the ORIGINAL"
    page = b.evidence.pages[0]
    assert page.dimensions.width == 1200 and page.coordinate_system == "normalized_0_1"
    assert page.annotations, "the strike-through is seen"
    for a in page.annotations:
        g = a.geometry
        assert 0 <= g.x <= 1 and 0 <= g.y <= 1 and g.x + g.width <= 1.0001 and g.y + g.height <= 1.0001
        assert a.uncertain and a.detector and a.detector_version
    assert b.evidence.detector_available and b.marks.detector_available


@pytest.mark.parametrize("marks", ["circle", "cross", "none"])
def test_other_marks_and_no_marks_are_all_explicit(marks: str) -> None:
    b = build_bundle_sync("d1", page_png(marks), ocr=None)
    assert b.state == "ok" and b.marks is not None, "no marks is a result (ok, zero marks), not a failure"
    assert b.evidence is not None and b.evidence.pages[0].dimensions.height == 1600


def test_a_rotated_or_small_or_noisy_page_still_gives_a_valid_bundle() -> None:
    for data in (page_png("strike", angle=7), page_png("circle", size=(300, 400))):
        b = build_bundle_sync("d1", data, ocr=None)
        assert b.state == "ok" and EvidenceBundle.model_validate(b.model_dump(mode="json"))


@pytest.mark.parametrize("data", [b"", b"not an image", b"\x89PNG\r\n\x1a\n" + b"\x00" * 40])
def test_an_unreadable_file_is_unreadable_never_empty_evidence(data: bytes) -> None:
    b = build_bundle_sync("d1", data, ocr=None)
    assert b.state == "unreadable" and b.evidence is None and b.marks is None and b.reason_code


def test_a_too_poor_photo_is_unreadable_with_its_size_kept() -> None:
    b = build_bundle_sync("d1", page_png(), ocr=None, poor_quality=True)
    assert b.state == "unreadable" and b.reason_code == "image_quality_poor" and b.image_width == 1200


def test_a_detector_failure_is_a_state_and_keeps_the_printed_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*a: object, **k: object) -> None:
        raise RuntimeError("detector crashed")

    monkeypatch.setattr(mark_detector, "detect_evidence_marks", boom)
    b = build_bundle_sync("d1", page_png(), ocr=([span(0, 0.12, 0.9)], 0.9))
    assert b.state == "detector_unavailable" and b.marks is None
    assert b.evidence is not None and b.evidence.pages[0].printed_ocr, "the printed lines are not lost"
    assert b.evidence.detector_available is False


def test_a_low_confidence_reading_links_no_mark_to_a_line() -> None:
    spans = [span(i, 0.12 + i * 0.075, 0.2) for i in range(6)]
    b = build_bundle_sync("d1", page_png("strike"), ocr=(spans, 0.2))
    assert b.state == "low_confidence" and b.reason_code == "ocr_low_confidence"
    assert b.evidence is not None
    for a in b.evidence.pages[0].annotations:
        assert a.association_state == "unassigned" and a.medication_row_id is None
    assert not b.evidence.pages[0].medication_associations


async def test_the_async_builder_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    b = await build_bundle("d1", b"garbage")
    assert b.state == "unreadable"

    def slow(*a: object, **k: object) -> None:
        raise TimeoutError

    monkeypatch.setattr(es, "build_bundle_sync", slow)
    c = await build_bundle("d1", page_png())
    assert c.state == "detector_unavailable"
