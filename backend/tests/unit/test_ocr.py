"""OCR behind the replaceable interface: fallback, confidence floor, and the honest default (offline)."""

import hashlib
import shutil
from pathlib import Path
from typing import Any

import pytest

from app.docintel.contracts import DocumentText, PageText
from app.docintel.extract import ExtractionError, PypdfTextExtractor, StaticTextExtractor
from app.docintel.ocr import (
    FixtureOcrEngine,
    OcrResult,
    OcrTextExtractor,
    TesseractOcrEngine,
    UnavailableOcrEngine,
    build_text_extractor,
    parse_tesseract_tsv,
)

pytestmark = pytest.mark.anyio

_LOCAL_OCR = TesseractOcrEngine().available() and shutil.which("pdftoppm") is not None
needs_local_ocr = pytest.mark.skipif(not _LOCAL_OCR, reason="needs the local tesseract and poppler binaries")
needs_poppler_or_missing_tool = needs_local_ocr
IMAGE = b"\x89PNG fake image bytes"
SHA = hashlib.sha256(IMAGE).hexdigest()


async def test_without_an_engine_an_image_stays_unreadable() -> None:
    extractor = OcrTextExtractor(PypdfTextExtractor(), UnavailableOcrEngine())
    text = await extractor.extract(IMAGE, "image/png", "d1")
    assert text.text_layer == "none"
    assert text.pages[0].text == ""


async def test_a_confident_read_becomes_the_page_text() -> None:
    engine = FixtureOcrEngine({SHA: OcrResult("Hemoglobin 11.2 g/dL", 0.93)})
    text = await OcrTextExtractor(PypdfTextExtractor(), engine).extract(IMAGE, "image/png", "d1")
    page = text.pages[0]
    assert page.text == "Hemoglobin 11.2 g/dL"
    assert page.has_text_layer and page.ocr_confidence == 0.93
    assert text.text_layer == "full"
    assert text.extractor == "image-no-ocr+ocr-fixture"


async def test_a_read_below_the_confidence_floor_is_discarded_not_trusted() -> None:
    engine = FixtureOcrEngine({SHA: OcrResult("Hem0glob1n 1l.2", 0.31)})
    text = await OcrTextExtractor(PypdfTextExtractor(), engine, min_confidence=0.6).extract(
        IMAGE, "image/png", "d1"
    )
    assert text.pages[0].text == ""
    assert not text.pages[0].has_text_layer
    assert text.pages[0].ocr_confidence == 0.31
    assert text.text_layer == "none"


async def test_pages_that_already_have_text_are_never_sent_to_ocr() -> None:
    class Boom:
        name = "boom"

        async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
            raise AssertionError("OCR must not run for a page with a text layer")

    inner = StaticTextExtractor({"d1": ["has text"]})
    text = await OcrTextExtractor(inner, Boom()).extract(b"", "application/pdf", "d1")
    assert text.pages[0].text == "has text" and text.pages[0].ocr_confidence is None
    assert text.extractor == "static-fixture"


async def test_only_the_unreadable_pages_are_recognised() -> None:
    class Pages:
        async def extract(self, data: bytes, mime_type: str, doc_id: str) -> DocumentText:
            return DocumentText(
                doc_id=doc_id,
                extractor="x",
                pages=[
                    PageText(page=1, text="typed", has_text_layer=True),
                    PageText(page=2, text="", has_text_layer=False),
                ],
            )

    engine = FixtureOcrEngine({hashlib.sha256(b"scan").hexdigest(): OcrResult("scanned", 0.9)})
    text = await OcrTextExtractor(Pages(), engine).extract(b"scan", "application/pdf", "d1")
    assert [p.text for p in text.pages] == ["typed", "scanned"]
    assert text.text_layer == "full"


async def test_an_engine_failure_leaves_the_page_unreadable() -> None:
    class Broken:
        name = "broken"

        async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
            raise ExtractionError("ocr_failed")

    text = await OcrTextExtractor(PypdfTextExtractor(), Broken()).extract(IMAGE, "image/png", "d1")
    assert text.text_layer == "none"
    assert text.extractor == "image-no-ocr"


def test_a_floor_outside_zero_to_one_is_refused() -> None:
    with pytest.raises(ValueError):
        OcrTextExtractor(PypdfTextExtractor(), UnavailableOcrEngine(), min_confidence=1.5)


TSV = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    "5\t1\t1\t1\t1\t1\t0\t0\t1\t1\t90\tHemoglobin\n"
    "5\t1\t1\t1\t1\t2\t0\t0\t1\t1\t80\t11.2\n"
    "5\t1\t1\t1\t2\t1\t0\t0\t1\t1\t70\tg/dL\n"
    "4\t1\t1\t1\t2\t0\t0\t0\t1\t1\t-1\t\n"
)


def test_tesseract_output_is_parsed_into_lines_and_a_mean_confidence() -> None:
    result = parse_tesseract_tsv(TSV)
    assert result.text == "Hemoglobin 11.2\ng/dL"
    assert result.confidence == pytest.approx(0.8)


def test_empty_tesseract_output_is_no_text_and_zero_confidence() -> None:
    assert parse_tesseract_tsv("header only\n") == OcrResult("", 0.0)


@needs_poppler_or_missing_tool
async def test_a_broken_pdf_page_fails_loudly_instead_of_reading_as_empty() -> None:
    """Unrenderable PDF bytes are an OCR failure (reported "failed" on the page), never an empty success."""
    with pytest.raises(ExtractionError):
        await TesseractOcrEngine().recognize(b"%PDF", "application/pdf", 1)


async def test_the_none_setting_still_has_an_ocr_path_that_reports_unavailable() -> None:
    extractor = build_text_extractor("none")
    assert isinstance(extractor, OcrTextExtractor)
    text = await extractor.extract(IMAGE, "image/png", "d1")
    assert text.text_layer == "none" and text.pages[0].ocr_status == "unavailable"
    assert text.unreadable_reason == "ocr_unavailable"


def test_auto_uses_tesseract_when_installed_and_the_unavailable_engine_otherwise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(TesseractOcrEngine, "available", lambda self: True)
    assert build_text_extractor("auto")._engine.name == "tesseract"  # type: ignore[attr-defined]
    monkeypatch.setattr(TesseractOcrEngine, "available", lambda self: False)
    assert build_text_extractor("auto")._engine.name == "ocr-unavailable"  # type: ignore[attr-defined]


async def test_every_unreadable_outcome_has_a_fixed_reason() -> None:
    cases: dict[str, Any] = {
        "ocr_unavailable": UnavailableOcrEngine(),
        "ocr_empty": FixtureOcrEngine({SHA: OcrResult("", 0.0)}),
        "ocr_low_confidence": FixtureOcrEngine({SHA: OcrResult("blurry", 0.2)}),
    }
    for reason, engine in cases.items():
        text = await OcrTextExtractor(PypdfTextExtractor(), engine).extract(IMAGE, "image/png", "d1")
        assert text.unreadable_reason == reason, reason


async def test_a_page_the_engine_cannot_render_is_marked_failed_on_that_page_only() -> None:
    data = b"%PDF-1.4 not a real pdf"
    base = DocumentText(doc_id="d", pages=[PageText(page=1, text="", has_text_layer=False)], extractor="x")

    class Inner:
        async def extract(self, data: bytes, mime_type: str, doc_id: str) -> DocumentText:
            return base

    text = await OcrTextExtractor(Inner(), TesseractOcrEngine()).extract(data, "application/pdf", "d")
    assert text.pages[0].ocr_status in {"failed", "unavailable"} and text.pages[0].text == ""


def test_a_selected_engine_that_is_not_installed_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(TesseractOcrEngine, "available", lambda self: False)
    with pytest.raises(RuntimeError, match="ocr_engine_unavailable"):
        build_text_extractor("tesseract")


def test_an_unknown_engine_is_refused() -> None:
    with pytest.raises(ValueError):
        build_text_extractor("magic")


# ── a scanned (image-only) PDF, read for real by the local tesseract + poppler ────────────────────────
SCANNED = "tests/fixtures/docintel/scanned_ultrasound_synthetic.pdf"  # fictional; image-only, no text layer


@needs_local_ocr
async def test_a_scanned_pdf_page_is_read_and_keeps_its_page_number() -> None:
    data = Path(SCANNED).read_bytes()
    base = await PypdfTextExtractor().extract(data, "application/pdf", "scan")
    assert base.text_layer == "none"  # really image-only: pypdf finds no text
    text = await OcrTextExtractor(PypdfTextExtractor(), TesseractOcrEngine()).extract(
        data, "application/pdf", "scan"
    )
    page = text.pages[0]
    assert page.page == 1 and page.ocr_status == "read" and page.has_text_layer
    assert "increased echotexture" in page.text.lower() and "obscured by bowel gas" in page.text.lower()
    assert "+tesseract" in text.extractor


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="needs poppler (pdftoppm)")
def test_a_pdf_with_a_huge_page_is_rendered_inside_a_bounded_image() -> None:
    """A crafted PDF cannot make poppler produce an unbounded image: the page is scaled into a fixed box."""
    import io
    import struct

    from pypdf import PdfWriter

    from app.docintel.ocr import PDF_OCR_MAX_SIDE_PX

    writer = PdfWriter()
    writer.add_blank_page(width=14400, height=14400)  # 200 inches square: ~40000 px at 200 dpi
    buf = io.BytesIO()
    writer.write(buf)
    png = TesseractOcrEngine()._render_pdf_page(buf.getvalue(), 1)
    width, height = struct.unpack(">II", png[16:24])
    assert 0 < width <= PDF_OCR_MAX_SIDE_PX and 0 < height <= PDF_OCR_MAX_SIDE_PX


async def test_without_poppler_a_scanned_pdf_page_is_reported_unavailable_not_empty(monkeypatch: Any) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/tesseract" if name == "tesseract" else None)
    data = Path(SCANNED).read_bytes()
    text = await OcrTextExtractor(PypdfTextExtractor(), TesseractOcrEngine()).extract(
        data, "application/pdf", "scan"
    )
    assert text.pages[0].ocr_status == "unavailable" and text.pages[0].text == ""


async def test_a_blank_scanned_page_is_reported_empty_or_unreadable_never_invented(monkeypatch: Any) -> None:
    class Blank(TesseractOcrEngine):
        def _run_pdf(self, data: bytes, page: int) -> OcrResult:
            return OcrResult(text="", confidence=0.0)

    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    data = Path(SCANNED).read_bytes()
    text = await OcrTextExtractor(PypdfTextExtractor(), Blank()).extract(data, "application/pdf", "scan")
    assert text.pages[0].ocr_status == "empty" and text.pages[0].text == ""
