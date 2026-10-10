"""What each uploaded document ends up as: read, partly read, unreadable or failed. Synthetic PDFs only.

A document being uploaded does not mean its contents were understood. These tests drive the real document stage
against generated PDFs and check the state the backend would show for each, and that nothing is presented as fully
read when it was not."""

import pytest

from app.docintel.contracts import DocumentText
from tests.docs_support import make_pdf
from tests.orch_support import DOC, PAGE, make_rig

pytestmark = pytest.mark.anyio

NOTHING_READABLE = "%PDF-1.4\nthis is not a real pdf\n"


async def read_documents(pdf: bytes) -> tuple[dict[str, tuple[str, float | None]], str, dict[str, int]]:
    rig = await make_rig(pdf=pdf)
    await rig.service.begin(rig.run_id)
    for stage in ("intake_safety", "document_text"):
        result = await rig.service.run_stage(rig.run_id, stage)
    return rig.store.document_marks, result.status, dict(result.counts)


async def test_a_fully_read_document_is_not_flagged() -> None:
    marks, status, counts = await read_documents(make_pdf([PAGE, PAGE]))
    assert marks == {}
    assert status == "ok" and counts["readable"] == 1 and counts["partially_read"] == 0


async def test_a_document_with_some_unreadable_pages_is_partly_read_not_ready() -> None:
    marks, status, counts = await read_documents(make_pdf([PAGE, "", PAGE]))
    assert marks[str(DOC)][0] == "partial_read"
    assert counts["partially_read"] == 1 and counts["unreadable"] == 0
    assert status == "ok", "what was readable is used; the stage does not claim the document failed"


async def test_the_readable_pages_of_a_partly_read_document_are_still_stored_and_the_blank_page_is_not_invented() -> (
    None
):
    rig = await make_rig(pdf=make_pdf([PAGE, "", PAGE]))
    await rig.service.begin(rig.run_id)
    for stage in ("intake_safety", "document_text"):
        await rig.service.run_stage(rig.run_id, stage)
    stored = await rig.store.get_artifact(rig.run_id, "document_text", str(DOC))
    assert stored is not None
    text = DocumentText.model_validate(stored.payload)
    assert [p.has_text_layer for p in text.pages] == [True, False, True]
    assert text.pages[1].text.strip() == "", "an unreadable page stays empty; nothing is filled in"


async def test_a_document_with_nothing_readable_is_marked_unreadable_not_partly_read() -> None:
    marks, _, counts = await read_documents(make_pdf(["", ""]))
    assert marks[str(DOC)][0] not in {"partial_read"}
    assert counts["unreadable"] == 1 and counts["partially_read"] == 0


async def test_a_file_the_reader_cannot_open_is_a_failed_read() -> None:
    marks, _, counts = await read_documents(NOTHING_READABLE.encode())
    assert marks[str(DOC)][0] == "read_failed"
    assert counts["unreadable"] == 1


def test_the_database_maps_each_reason_to_its_own_state() -> None:
    sql = (
        __import__("pathlib").Path(__file__).resolve().parents[3]
        / "supabase/migrations/20261017000001_document_partial_and_failed_status.sql"
    ).read_text()
    for reason, state in (
        ("partial_read", "partially_read"),
        ("read_failed", "failed"),
        ("ocr_failed", "failed"),
        ("ocr_low_confidence", "needs_attention"),
        ("ocr_empty", "needs_attention"),
        ("unreadable", "needs_attention"),
    ):
        assert f"('{reason}'" in sql and f"'{state}')" in sql
    assert "'partially_read', 'needs_attention', 'failed', 'duplicate'" in sql


def test_the_api_enum_and_the_frontend_enum_name_the_same_states() -> None:
    from typing import get_args

    from app.schemas.case_api import DocumentStatus

    states = set(get_args(DocumentStatus))
    assert states == {"ready", "processing", "partially_read", "needs_attention", "failed", "duplicate"}
    frontend = (
        __import__("pathlib").Path(__file__).resolve().parents[3] / "frontend/src/domain/schemas.ts"
    ).read_text()
    for s in states:
        assert f'"{s}"' in frontend.split("DocumentStatusSchema")[1].split(";")[0]
