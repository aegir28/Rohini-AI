"""The prescription-evidence stage inside the real pipeline (in-memory store): non-critical, explicit states, and the
person's review of PRINTED LINES reaching the report as verified facts while marks never can."""

import dataclasses
import io
import uuid
from typing import Any

import pytest
from PIL import Image, ImageDraw

from app.docintel import evidence_stage as es
from app.docintel import mark_detector
from app.docintel.evidence import EvidenceGeometry, PrintedOcrSpan
from app.docintel.evidence_stage import EvidenceBundle
from tests.orch_support import CASE, drive, make_rig

pytestmark = pytest.mark.anyio


def rx_png() -> bytes:
    img = Image.new("RGB", (1200, 1600), "white")
    d = ImageDraw.Draw(img)
    for i in range(6):
        d.text((120, 200 + i * 120), f"Tab Paracetamol 500 mg BD x 5 days {i}", fill="black")
    d.line((100, 330, 900, 330), fill="black", width=5)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


async def rx_rig(**kw: Any) -> Any:
    doc = uuid.uuid4()
    rig = await make_rig(extra_docs=[(doc, "image/png", rx_png())], **kw)
    inputs = rig.store.inputs[CASE]
    rig.store.inputs[CASE] = dataclasses.replace(
        inputs,
        documents=[
            dataclasses.replace(d, type="prescription") if d.id == str(doc) else d for d in inputs.documents
        ],
    )
    return rig, str(doc)


async def bundles(rig: Any) -> dict[str, EvidenceBundle]:
    return {
        a.key: EvidenceBundle.model_validate(a.payload)
        for a in await rig.store.list_artifacts(rig.run_id, es.ARTIFACT_KIND)
    }


async def test_a_prescription_image_gets_stored_evidence_and_the_run_finishes() -> None:
    rig, doc = await rx_rig()
    steps = await drive(rig)
    assert steps["prescription_evidence"] in ("done", "ok", "warning")
    assert steps["finish"] in ("complete", "partial")
    found = await bundles(rig)
    assert set(found) == {doc} and found[doc].state in ("ok", "low_confidence")
    evidence = found[doc].evidence
    assert evidence is not None and evidence.pages[0].dimensions.width == 1200


async def test_a_case_without_a_prescription_image_stores_nothing_and_skips_the_stage() -> None:
    rig = await make_rig()
    steps = await drive(rig)
    assert steps["finish"] in ("complete", "partial")
    assert not await bundles(rig), "no empty evidence that could look like 'nothing found'"


async def test_a_detector_failure_never_fails_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*a: object, **k: object) -> None:
        raise RuntimeError("detector crashed")

    monkeypatch.setattr(mark_detector, "detect_evidence_marks", boom)
    rig, doc = await rx_rig()
    steps = await drive(rig)
    assert (
        steps["finish"] in ("complete", "partial")
        and (await bundles(rig))[doc].state == "detector_unavailable"
    )


async def test_even_an_unexpected_error_in_the_stage_is_skipped_silently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def boom(*a: object, **k: object) -> None:
        raise RuntimeError("storage exploded")

    rig, _ = await rx_rig()
    monkeypatch.setattr(es, "build_bundle", boom)
    steps = await drive(rig)
    assert steps["finish"] in ("complete", "partial")
    assert not await bundles(rig)


async def test_a_corrupt_prescription_file_is_unreadable_not_missing() -> None:
    doc = uuid.uuid4()
    rig = await make_rig(extra_docs=[(doc, "image/png", b"\x89PNG not really")])
    inputs = rig.store.inputs[CASE]
    rig.store.inputs[CASE] = dataclasses.replace(
        inputs,
        documents=[
            dataclasses.replace(d, type="prescription") if d.id == str(doc) else d for d in inputs.documents
        ],
    )
    await drive(rig)
    found = await bundles(rig)
    assert found[str(doc)].state == "unreadable" and found[str(doc)].reason_code


def _line_bundle(doc: str, item: str, text: str) -> EvidenceBundle:
    from app.docintel.evidence import EvidenceDimensions, PrescriptionEvidence, PrescriptionEvidencePage

    page = PrescriptionEvidencePage(
        page=1,
        dimensions=EvidenceDimensions(width=100, height=100),
        coordinate_system="normalized_0_1",
        printed_ocr=[
            PrintedOcrSpan(
                id=item,
                page=1,
                text=text,
                geometry=EvidenceGeometry(x=0.1, y=0.1, width=0.5, height=0.05),
                source_ref=f"document:{doc}",
            )
        ],
        source_image_ref=f"document:{doc}",
    )
    ev = PrescriptionEvidence(
        schema_version="prescription-evidence.v1",
        document_id=doc,
        source_document_ref=f"document:{doc}",
        coordinate_system="normalized_0_1",
        pages=[page],
        generated_by="test",
    )
    return EvidenceBundle(document_id=doc, state="ok", evidence=ev, image_width=100, image_height=100)


async def test_reviews_reach_the_facts_only_for_printed_lines_through_the_service() -> None:
    from app.casemodel.build import FactIn

    rig = await make_rig()
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    doc = "d0c00000-0000-4000-8000-000000000009"
    bundle = _line_bundle(doc, "ocr_1_0", "Tab Amoxicillin 500 mg TDS x 5 days")
    await rig.store.put_artifact(
        rig.run_id, es.ARTIFACT_KIND, doc, es.ARTIFACT_SCHEMA, "ok", bundle.model_dump(mode="json")
    )
    facts = [FactIn("f1", doc, 1, "Tab Amoxicillin 500 mg TDS", "medication", "Amoxicillin", "500", "mg")]

    def review(kind: str, item: str, action: str, corrected: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "case_id": run.case_id,
            "document_id": doc,
            "item_kind": kind,
            "item_id": item,
            "version": 1,
            "action": action,
            "corrected": corrected or {},
        }

    rig.store.evidence_reviews = [review("mark", "mark_9", "reject")]
    assert await rig.service._apply_evidence_reviews(run, facts) == facts, "a mark review changes nothing"
    rig.store.evidence_reviews = [review("line", "ocr_1_0", "reject")]
    assert await rig.service._apply_evidence_reviews(run, facts) == [], (
        "a rejected printed line leaves the facts"
    )
    rig.store.evidence_reviews = [
        review(
            "line",
            "ocr_1_0",
            "correct",
            {"medicine_name": "Amoxicillin", "frequency": "BD", "duration_days": 3},
        )
    ]
    out = await rig.service._apply_evidence_reviews(run, facts)
    assert [f.fact_id for f in out] == ["ur_ocr_1_0"] and "x 3 days" in out[0].quote
    rig.store.evidence_reviews = [{"broken": True}]
    assert await rig.service._apply_evidence_reviews(run, facts) == facts, "an unreadable review never blocks"
