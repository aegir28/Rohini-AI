import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.docintel.evidence import PrescriptionEvidence

FIXTURE = Path(__file__).parents[1] / "fixtures" / "prescription_evidence_v1.json"


def test_fixture_preserves_printed_and_annotation_provenance() -> None:
    evidence = PrescriptionEvidence.model_validate(json.loads(FIXTURE.read_text()))
    page = evidence.pages[0]
    assert page.printed_ocr[0].confidence is None
    assert page.annotations[0].annotation_type == "checkbox"
    assert page.annotations[0].association_state == "ambiguous"
    assert page.annotations[0].medication_row_id is None


def test_all_annotation_types_are_supported() -> None:
    raw = json.loads(FIXTURE.read_text())
    types = [
        "tick_check",
        "cross",
        "circle",
        "underline",
        "strike_through",
        "arrow",
        "handwritten_correction",
        "checkbox",
        "unknown",
    ]
    raw["pages"][0]["annotations"] = [
        {
            **raw["pages"][0]["annotations"][0],
            "id": f"mark-{i}",
            "annotation_type": kind,
            "association_state": "unassigned",
            "evidence_refs": [],
        }
        for i, kind in enumerate(types)
    ]
    assert len(PrescriptionEvidence.model_validate(raw).pages[0].annotations) == len(types)


def test_invalid_geometry_and_unsupported_version_are_rejected() -> None:
    raw = json.loads(FIXTURE.read_text())
    raw["pages"][0]["printed_ocr"][0]["geometry"]["x"] = 0.9
    with pytest.raises(ValidationError):
        PrescriptionEvidence.model_validate(raw)
    raw = json.loads(FIXTURE.read_text())
    raw["schema_version"] = "prescription-evidence.v2"
    with pytest.raises(ValidationError):
        PrescriptionEvidence.model_validate(raw)


def test_assigned_annotation_requires_row() -> None:
    raw = json.loads(FIXTURE.read_text())
    raw["pages"][0]["annotations"][0]["association_state"] = "assigned"
    with pytest.raises(ValidationError):
        PrescriptionEvidence.model_validate(raw)
