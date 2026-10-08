"""The PDF writer and the patient report as a PDF.

The PDF is built from the stored, verified, structured results of a real (fake-provider) pipeline run: no model, no
document. It must read back as a valid PDF, carry the product statement and every report statement with the document
and page it came from, never an unsafe phrase, and be byte-identical for the same input."""

import io
import uuid

import pytest
from pypdf import PdfReader

from app.orchestration.results import RunResults, parse_results
from app.reports.patient_pdf import PRODUCT_STATEMENT, build_patient_pdf, sources_available
from app.reports.pdf import PdfDocument, clean, wrap
from app.safety.output_lint import lint_text
from tests.orch_support import DOC, drive, make_rig

pytestmark = pytest.mark.anyio


def read(pdf: bytes) -> tuple[PdfReader, str]:
    reader = PdfReader(io.BytesIO(pdf))
    return reader, "\n".join(page.extract_text() or "" for page in reader.pages)


async def finished() -> RunResults:
    rig = await make_rig()
    await drive(rig)
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in rig.store.artifacts.items()
        if rid == rig.run_id
    ]
    results = parse_results(rig.run_id, uuid.uuid4(), "case_analysis", rows)
    assert results.report is not None
    return results


# ── the writer ──────────────────────────────────────────────────────────────
def test_the_writer_produces_a_valid_multi_page_pdf() -> None:
    doc = PdfDocument(title="T", footer="foot")
    doc.heading("A heading")
    for i in range(120):
        doc.bullet(
            f"Line {i} with a few words to wrap across the page width when it is long enough to need it."
        )
    reader, text = read(doc.render())
    assert len(reader.pages) > 1
    assert "A heading" in text and "Line 119" in text and "Page 2 of" in text
    assert reader.metadata is not None and reader.metadata.title == "T"


def test_the_same_content_gives_byte_identical_output() -> None:
    def make() -> bytes:
        doc = PdfDocument(title="T")
        doc.paragraph("Same words")
        return doc.render()

    assert make() == make()


def test_text_is_made_safe_for_the_font_and_never_corrupts_the_file() -> None:
    assert clean("It\u2019s \u201cfine\u201d \u2013 5\u20b9") == 'It\'s "fine" - 5Rs '
    doc = PdfDocument(title="T")
    doc.paragraph("Brackets (like) this \\ and 中文 characters")
    _reader, text = read(doc.render())
    assert "Brackets (like) this" in text


def test_wrapping_never_exceeds_the_line_width_estimate() -> None:
    lines = wrap("word " * 200, 10.5, 400.0)
    assert len(lines) > 3 and all(len(line) * 10.5 * 0.53 <= 400.0 + 10.5 * 0.53 * 6 for line in lines)


# ── the patient report ──────────────────────────────────────────────────────
async def test_the_report_pdf_carries_the_product_statement_every_statement_and_its_sources() -> None:
    results = await finished()
    assert results.report is not None
    pdf = build_patient_pdf(results, {str(DOC): "lab-report.pdf"}, case_code="AC-TEST01")
    _reader, text = read(pdf)
    flat = " ".join(text.split())
    assert " ".join(PRODUCT_STATEMENT.split()) in flat
    assert "Demo / Prototype" in flat and "AC-TEST01" in flat
    assert "SevoAI" in flat and "AdvisorAI" not in flat and b"/Producer (SevoAI)" in pdf
    has_source = sources_available(results)
    printed = 0
    for section in results.report.sections:
        for item in section.items:
            if item.kind == "template":
                continue
            printed += 1
            if section.number == 11:  # sources are printed under the document's own title
                assert "lab-report.pdf" in flat
                continue
            assert " ".join(item.text.rstrip(".").split())[:40] in flat, item.id
            if item.id and has_source(item.id):
                assert "lab-report.pdf, page" in flat
    assert printed > 0


async def test_the_report_pdf_is_deterministic_and_has_no_unsafe_or_winner_language() -> None:
    results = await finished()
    a = build_patient_pdf(results, {}, case_code="AC-1")
    assert a == build_patient_pdf(results, {}, case_code="AC-1")
    _reader, text = read(a)
    flat = " ".join(text.split())
    assert not lint_text(flat, "interpretation")
    for phrase in ("you should stop", "you must start", "doctor is wrong", "better doctor", "winner"):
        assert phrase not in flat.lower()


async def test_the_pdf_lists_questions_with_the_status_the_person_set() -> None:
    results = await finished()
    assert results.questions, "the fixture run produces questions"
    first = results.questions[0]
    results.states[first.id] = ("answered", "Asked on Monday")
    _reader, text = read(build_patient_pdf(results, {}))
    flat = " ".join(text.split())
    assert "Questions for your current doctor" in flat and "(answered)" in flat and "Asked on Monday" in flat


async def test_without_a_report_there_is_nothing_to_print() -> None:
    empty = RunResults(uuid.uuid4(), uuid.uuid4(), "case_analysis")
    with pytest.raises(ValueError, match="no report"):
        build_patient_pdf(empty, {})
