"""The OCR of an image and the vision model's reading of it run at the same time; the result is unchanged.

The two do not need each other: the OCR text is only combined with the reading afterwards. Run one after the other, an
image cost OCR time plus model time (document_text took 34 s with a 15 s model call). Same inputs, same output, only the
waiting overlaps."""

import asyncio
import time
from typing import Any

import pytest

from app.docintel.contracts import DocumentText, PageText
from app.docintel.extract import ExtractionError
from app.orchestration import service as service_module
from tests import image_cases as ic
from tests.journey_support import run_case
from tests.orch_support import Rig

pytestmark = pytest.mark.anyio


class SlowOcr:
    """A text extractor that records when it ran, and returns fixed OCR text for an image."""

    def __init__(self, seconds: float, text: str | None = "Dr A. Patient. Tab ABC 10 mg daily.") -> None:
        self.seconds, self.text, self.spans = seconds, text, []  # type: ignore[var-annotated]

    async def extract(self, data: bytes, mime_type: str, doc_id: str) -> DocumentText:
        start = time.monotonic()
        await asyncio.sleep(self.seconds)
        self.spans.append((start, time.monotonic()))
        if self.text is None:
            raise ExtractionError("ocr_timeout")
        return DocumentText(
            doc_id=doc_id,
            pages=[
                PageText(page=1, text=self.text, has_text_layer=True, ocr_confidence=0.9, ocr_status="read")
            ],
            extractor="fake-ocr",
        )


async def test_the_ocr_and_the_vision_reading_overlap_in_time(monkeypatch: pytest.MonkeyPatch) -> None:
    ocr = SlowOcr(0.4)
    reading: list[tuple[float, float]] = []
    original = service_module.image_evidence.analyze

    async def slow_analyze(*args: Any, **kwargs: Any) -> Any:
        start = time.monotonic()
        await asyncio.sleep(0.4)
        out = await original(*args, **kwargs)
        reading.append((start, time.monotonic()))
        return out

    monkeypatch.setattr(service_module.image_evidence, "analyze", slow_analyze)

    def use_slow_ocr(rig: Rig) -> None:
        rig.service._text = ocr  # type: ignore[assignment]

    await run_case(ic.wound_case(), prepare=use_slow_ocr)
    assert ocr.spans and reading, "both ran"
    (o_start, o_end), (r_start, r_end) = ocr.spans[0], reading[0]
    assert o_start < r_end and r_start < o_end, "the OCR and the reading ran at the same time"
    first_end = min(o_end, r_end)
    last_start = max(o_start, r_start)
    assert last_start < first_end - 0.2, "they overlapped by most of their time, not by a sliver"


@pytest.mark.parametrize("ocr_text", ["Dr A. Patient. Tab ABC 10 mg daily.", "", None])
async def test_the_result_is_the_same_whether_the_ocr_is_ready_first_or_runs_alongside(
    ocr_text: str | None,
) -> None:
    """`_with_image_evidence` given the OCR already read (the old order) and given the OCR still running (the new
    order) returns the same text for the same OCR outcome: text found, nothing found, or the reader failing."""
    rig, _ = await run_case(ic.wound_case())
    svc = rig.service
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    case = ic.wound_case()
    image = case.images[0]
    doc = next(d for i in rig.store.inputs.values() for d in i.documents if d.id == str(image.doc_id))
    extractor = SlowOcr(0.0, ocr_text)

    ready = await svc._ocr_image(extractor, image.data, image.mime, doc.id)  # the old order: OCR first
    before = await svc._with_image_evidence(run, doc, image.data, image.mime, ready, "IMG-001")
    alongside = asyncio.ensure_future(svc._ocr_image(extractor, image.data, image.mime, doc.id))
    after = await svc._with_image_evidence(run, doc, image.data, image.mime, alongside, "IMG-001")

    assert after == before
    assert after.pages and after.pages[0].page == 1


async def test_a_failing_analysis_does_not_leave_the_ocr_running_or_unretrieved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ocr = SlowOcr(0.2)

    async def boom(*args: Any, **kwargs: Any) -> Any:
        raise StageErrorLike("storage_unavailable")

    class StageErrorLike(service_module.StageError):
        pass

    monkeypatch.setattr(service_module.image_evidence, "analyze", boom)
    await run_case(ic.wound_case(), prepare=lambda r: setattr(r.service, "_text", ocr))
    # the run goes on without the image (the analysis failed), and no OCR task is left behind
    await asyncio.sleep(0.3)
    pending = [t for t in asyncio.all_tasks() if "_ocr_image" in repr(t.get_coro())]
    assert pending == []
