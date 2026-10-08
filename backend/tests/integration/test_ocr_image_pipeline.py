# ruff: noqa: F811
"""Image uploads through the document pipeline on real Postgres: the OCR path is entered, the engine is invoked, a
low-confidence or unavailable result is reported on the document itself, and an unreadable image is never an
empty successful document."""

import shutil
import uuid
from pathlib import Path
from typing import Any

import pytest

from app.docintel.contracts import DocumentText
from app.docintel.extract import PypdfTextExtractor
from app.docintel.ocr import (
    OcrResult,
    OcrTextExtractor,
    TesseractOcrEngine,
    UnavailableOcrEngine,
)
from tests.integration.conftest import Admin
from tests.integration.test_acceptance_e2e import build_rig, facts_json, pdf_of, start
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import MakeUser, get, rig_api, seeded  # noqa: F401
from tests.orch_support import drive
from tests.specialist_support import specialist_responder

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
IMAGE = (FIXTURES / "ocr_synthetic_lab.png").read_bytes()
LINE = "Metformin 500 mg twice daily"


class SpyEngine:
    """Records every call and answers with a fixed result."""

    name = "spy"

    def __init__(self, result: OcrResult) -> None:
        self.result = result
        self.calls: list[tuple[int, str, int]] = []

    async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
        self.calls.append((len(data), mime_type, page))
        return self.result


async def image_case(
    s: dict[str, Any], make_user: MakeUser, data: bytes = IMAGE
) -> tuple[Any, str, str, uuid.UUID]:
    api: Api = s["api"]
    person = await make_user()
    # A case with no description of its own, so the photo is the only source: these tests are about a photo that
    # cannot be read (a readable own description would let the run go on with it, which another test covers).
    bare = {"intent": "Understanding my treatment", "concern": "Help", "age_years": 52, "sex": "M"}
    created = await api.client.post("/api/v1/cases", json=bare, headers=api.h(person))
    assert created.status_code == 201, created.text
    case = created.json()["id"]
    done = await api.upload(person, case, data, mime="image/png", name="lab-photo.png")
    assert done.status_code == 200 and done.json()["status"] == "ready", done.text
    doc_id = done.json()["id"]
    started = await start({**s, "owner": person, "case": case}, "ocr-key-0001")
    assert started.status_code == 202, started.text
    return person, case, doc_id, uuid.UUID(started.json()["run_id"])


async def run_with(
    s: dict[str, Any], person: Any, case: str, run_id: uuid.UUID, engine: Any, facts: str | None = None
) -> tuple[dict[str, str], Any]:
    extractor = OcrTextExtractor(PypdfTextExtractor(), engine, min_confidence=0.6)
    responders = {"FactsModelOutput": lambda request: facts or facts_json()} | specialist_responder(
        facts or facts_json(), "x" * 8
    )
    rig = await build_rig(
        {**s, "owner": person, "case": case},
        run_id,
        responders,
        ("general_medicine",),
        text_extractor=extractor,
    )
    return await drive(rig), rig


async def artifact(admin: Admin, run_id: uuid.UUID, kind: str, key: str = "-") -> dict[str, Any] | None:
    """What the run stored (read as the database owner: the system path reads only while a run is active)."""
    rows = await admin(
        "select payload from public.analysis_artifacts where run_id = :r and kind = :k and key = :key",
        {"r": run_id, "k": kind, "key": key},
    )
    return rows[0]["payload"] if rows else None


async def doc_state(s: dict[str, Any], person: Any, case: str) -> dict[str, Any]:
    r = await s["api"].client.get(f"/api/v1/cases/{case}/documents", headers=s["api"].h(person))
    assert r.status_code == 200, r.text
    return r.json()[0]  # type: ignore[no-any-return]


async def test_a_low_confidence_image_is_reported_on_the_document_and_is_not_an_empty_success(
    seeded: dict[str, Any], make_user: MakeUser, admin: Admin
) -> None:
    person, case, doc_id, run_id = await image_case(seeded, make_user)
    spy = SpyEngine(OcrResult("Hem0glob1n 1l.2 g/dl", 0.31))
    steps, rig = await run_with(seeded, person, case, run_id, spy)
    # 1-2. the image entered the OCR path and the engine was invoked with the image bytes
    assert spy.calls == [(len(IMAGE), "image/png", 1)]
    # 3. the low-confidence result triggered the configured status on the document itself
    doc = await doc_state(seeded, person, case)
    assert doc["status"] == "needs_attention" and "too unclear" in doc["note"]
    row = (await admin("select ocr_confidence from public.documents where id = :d", {"d": doc_id}))[0]
    assert float(row["ocr_confidence"]) == pytest.approx(0.31, abs=1e-3)
    # 4. no empty successful document: nothing was stored as text, the stage and the run fail honestly
    assert await rig.store.get_artifact(run_id, "document_text", doc_id) is None
    assert steps["document_text"] == "failed" and steps["finish"] == "failed"
    failed = await admin(
        "select error_code from public.workflow_steps where run_id = :r and node = 'document_text'",
        {"r": run_id},
    )
    assert failed[0]["error_code"] == "no_readable_documents"


async def test_an_image_with_no_ocr_engine_is_reported_unavailable_not_silently_empty(
    seeded: dict[str, Any], make_user: MakeUser, admin: Admin
) -> None:
    person, case, _doc, run_id = await image_case(seeded, make_user)
    steps, _rig = await run_with(seeded, person, case, run_id, UnavailableOcrEngine())
    doc = await doc_state(seeded, person, case)
    assert doc["status"] == "needs_attention" and "could not read the text in this image" in doc["note"]
    issues = await artifact(admin, run_id, "document_issues")
    assert issues is not None and set(issues["reasons"].values()) == {"ocr_unavailable"}
    assert steps["document_text"] == "failed"


async def test_an_image_the_engine_finds_empty_is_reported_empty(
    seeded: dict[str, Any], make_user: MakeUser
) -> None:
    person, case, _doc, run_id = await image_case(seeded, make_user)
    await run_with(seeded, person, case, run_id, SpyEngine(OcrResult("", 0.0)))
    assert "No text could be found" in (await doc_state(seeded, person, case))["note"]


async def test_a_confident_read_is_used_with_its_page_and_confidence_as_provenance(
    seeded: dict[str, Any], make_user: MakeUser, admin: Admin
) -> None:
    person, case, doc_id, run_id = await image_case(seeded, make_user)
    spy = SpyEngine(OcrResult(LINE, 0.93))
    # a second, ordinary PDF in the same case keeps the run going; the image contributes its OCR text
    api: Api = seeded["api"]
    pdf = await api.upload(person, case, pdf_of([("symptom", "Increased thirst", None)]), name="note.pdf")
    assert pdf.json()["status"] == "ready"
    facts = facts_json([("medication", LINE, None), ("symptom", "Increased thirst", None)])
    steps, _rig = await run_with(seeded, person, case, run_id, spy, facts)
    assert spy.calls and steps["document_text"] == "ok"
    art = await artifact(admin, run_id, "document_text", doc_id)
    assert art is not None
    text = DocumentText.model_validate(art)
    page = text.pages[0]
    assert page.text == LINE and page.ocr_status == "read" and page.ocr_confidence == 0.93 and page.page == 1
    assert text.extractor.endswith("+spy")  # which extractor produced the text is recorded
    assert (await doc_state(seeded, person, case))["status"] == "ready"
    # extracted facts keep their provenance: the quote is checked against the OCR page text
    stored = await artifact(admin, run_id, "facts", doc_id)
    assert stored is not None and LINE in str(stored)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="the tesseract binary is not installed here")
async def test_the_real_tesseract_engine_reads_a_synthetic_image_end_to_end(
    seeded: dict[str, Any], make_user: MakeUser
) -> None:
    result = await TesseractOcrEngine().recognize(IMAGE, "image/png", 1)
    assert result.available and "Metformin 500 mg twice daily" in result.text and result.confidence >= 0.6
    person, case, _doc, run_id = await image_case(seeded, make_user)
    steps, _rig = await run_with(
        seeded, person, case, run_id, TesseractOcrEngine(), facts_json([("medication", LINE, None)])
    )
    assert steps["document_text"] == "ok"


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="the tesseract binary is not installed here")
async def test_the_real_engine_on_a_faint_image_does_not_produce_trusted_text(
    seeded: dict[str, Any], make_user: MakeUser
) -> None:
    faint = (FIXTURES / "ocr_synthetic_faint.png").read_bytes()
    person, case, _doc, run_id = await image_case(seeded, make_user, faint)
    steps, _rig = await run_with(seeded, person, case, run_id, TesseractOcrEngine())
    assert steps["document_text"] == "failed"
    assert (await doc_state(seeded, person, case))["status"] == "needs_attention"
