"""SEVO-REG-STUCK-001: a prescription photo whose medicines lack a strength, frequency or number of days crashed the whole
document_text stage (the wire models reject an explicit null), the run stopped there, and the person saw "taking a little
longer" forever while n8n showed green. A bad reading of one image must only ever cost that image."""

from app.orchestration import image_evidence as ie


def _out(**rx: object) -> ie.ImageAnalysisOutput:
    return ie.ImageAnalysisOutput.model_validate(
        {
            "image_type": "prescription_photo",
            "classification_confidence": "high",
            "quality": {"rating": "adequate", "limitations": []},
            "observations": [],
            "limitations": [],
            "prescription": rx,
        }
    )


def _validate(out: ie.ImageAnalysisOutput) -> ie.ImageEvidence:
    return ie.validate(out, image_id="IMG-001", doc_id="d1", mime_type="image/jpeg")


def test_a_medicine_with_only_a_name_is_kept_and_does_not_raise() -> None:
    ev = _validate(_out(medicines=[{"name": {"text": "Paracetamol", "confidence": 0.9}}]))
    assert ev.prescription is not None
    assert [m.name.text for m in ev.prescription.medicines] == ["Paracetamol"]
    assert ev.prescription.medicines[0].days is None


def test_a_prescription_with_no_patient_name_or_date_is_kept() -> None:
    ev = _validate(
        _out(
            diagnosis=[{"text": "Viral fever", "confidence": 0.9}],
            medicines=[
                {
                    "name": {"text": "Cetirizine", "confidence": 0.8},
                    "frequency": {"text": "HS", "confidence": 0.8},
                }
            ],
        )
    )
    assert ev.prescription is not None and ev.prescription.patient_name is None
    assert ev.prescription.medicines[0].frequency is not None


def test_a_report_version_without_a_note_or_date_validates() -> None:
    """SEVO-REG-STUCK-001b: GET /cases/{id}/report-versions answered 500 for every review without a note (null to a wire
    model), seen in the live logs every time a finished case was opened."""
    from app.api.orchestration import ReportVersion

    v = ReportVersion.model_validate({"version": 1, "run_id": "r1", "mode": "first"})
    assert v.note is None and v.created_at is None
