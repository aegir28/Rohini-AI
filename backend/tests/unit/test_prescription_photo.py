"""A handwritten prescription photographed and uploaded: the vision model calls it an X-ray, and the pipeline still
files it as a prescription, reads every medicine, and tells every later stage (all 51 specialists and the Interim
Doctor see the facts through the case context)."""

import json
from typing import Any

import pytest

from app.orchestration import image_evidence as ie
from tests.image_cases import fact
from tests.image_support import analysis, spec
from tests.journey_support import Case, run_case

pytestmark = pytest.mark.anyio


def _rx_answer() -> dict[str, Any]:
    out = analysis("xray", classification="moderate")  # the model's mistake
    out["prescription"] = {
        "patient_name": {"text": "Rahul Sharma", "confidence": 0.9},
        "date_text": {"text": "29/9/26", "confidence": 0.8},
        "diagnosis": [{"text": "Viral fever", "confidence": 0.8}],
        "vitals": [
            {"name": {"text": "Temp", "confidence": 0.9}, "value": {"text": "101.2 F", "confidence": 0.8}}
        ],
        "medicines": [
            {
                "name": {"text": "Tab Paracetamol", "confidence": 0.9},
                "strength": {"text": "650 mg", "confidence": 0.9},
                "frequency": {"text": "1-1-1", "confidence": 0.8},
                "days": {"text": "5 days", "confidence": 0.8},
            },
            {"name": {"text": "Syp ??", "confidence": 0.2}},
        ],
        "follow_up": [{"text": "Review after 3 days", "confidence": 0.7}],
    }
    return out


def test_a_prescription_called_an_xray_is_filed_as_a_prescription() -> None:
    out = ie.ImageAnalysisOutput.model_validate(_rx_answer())
    ev = ie.validate(out, image_id="IMG-001", doc_id="d1", mime_type="image/jpeg")
    assert ev.image_type == "prescription_photo" and ev.prescription is not None
    names = [m.name.text for m in ev.prescription.medicines]
    assert names == ["Tab Paracetamol", ie.UNREADABLE], (
        "a low-confidence reading is UNREADABLE, never a guess"
    )
    page = ie.render_page(ev)
    assert "Patient name: Rahul Sharma" in page and "Date: 29/09/2026" in page
    assert "Medicine 1: Tab Paracetamol 650 mg | 1-1-1 | 5 days" in page
    assert "IMG-001" not in page, "no internal id on the page"
    facts = ie.observation_facts(ev, "d1", "x")
    assert {f.category for f in facts} >= {"medication", "diagnosis", "vital_sign", "recommendation"}
    assert all(f.source.snippet in page for f in facts), "every fact quotes its own line"


def test_a_prescription_without_medicines_is_not_forced() -> None:
    out = analysis("prescription_photo", classification="high")
    ev = ie.validate(
        ie.ImageAnalysisOutput.model_validate(out), image_id="IMG-001", doc_id="d", mime_type="image/png"
    )
    assert ev.image_type != "prescription_photo" and ev.prescription is None


async def test_the_pipeline_reads_the_prescription_and_the_report_does_not_say_it_is_missing() -> None:
    img = spec(4, "jpeg", _rx_answer())
    case = Case(
        name="rx_photo",
        pages=[],
        doc_facts=[],
        own_text="I have had fever for about two weeks.",
        own_facts=[fact("symptom", "fever for about two weeks", "fever for about two weeks")],
        images=[img],
    )
    rig, _ = await run_case(case)
    arts = {(kind, k): a for (rid, kind, k), a in rig.store.artifacts.items() if rid == rig.run_id}
    ev = ie.ImageEvidence.model_validate(arts[(ie.ARTIFACT_KIND, str(img.doc_id))].payload)
    assert ev.image_type == "prescription_photo"
    ctx = json.dumps(arts[("case_context", "-")].payload)
    assert "Paracetamol" in ctx, (
        "the medicines reach the case context every specialist and the Interim Doctor read"
    )
    report = json.dumps(arts[("case_report", "-")].payload)
    assert "Paracetamol" in report
    low = report.lower()
    for forbidden in ("no prescription", "not in your records", "not in my records", "not clear"):
        assert forbidden not in low, forbidden
    assert "IMG-0" not in report and "650 mg" in report
