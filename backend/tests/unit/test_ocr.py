"""OCR behind the replaceable interface: fallback, confidence floor, and the honest default (offline)."""

import hashlib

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


async def test_tesseract_does_not_pretend_to_read_a_pdf() -> None:
    result = await TesseractOcrEngine().recognize(b"%PDF", "application/pdf", 1)
    assert result == OcrResult("", 0.0)


def test_the_default_extractor_is_the_plain_one() -> None:
    assert isinstance(build_text_extractor("none"), PypdfTextExtractor)


def test_a_selected_engine_that_is_not_installed_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(TesseractOcrEngine, "available", lambda self: False)
    with pytest.raises(RuntimeError, match="ocr_engine_unavailable"):
        build_text_extractor("tesseract")


def test_an_unknown_engine_is_refused() -> None:
    with pytest.raises(ValueError):
        build_text_extractor("magic")
