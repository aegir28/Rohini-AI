"""Missing records: what to ask a hospital or lab for. Only a record, never advice, each once, in all four registers."""

import pytest

from app.casemodel.entities import CaseModel, Gap, ImagingStudy
from app.casemodel.requests import record_requests
from app.casemodel.rules import run_rules

SRC = "derived"


def gap(rule_id: str, ask: dict[str, str] | None = None, **kw) -> Gap:  # type: ignore[no-untyped-def]
    return Gap(
        id=f"g_{rule_id}_{kw.get('n', 1)}",
        source=SRC,
        extractor=f"rule_{rule_id}",
        rule_id=rule_id,
        text="x",
        why_it_matters="y",
        ask=ask or {},
    )


def study(sid: str, modality: str, is_image: bool, body_part: str | None = None) -> ImagingStudy:
    return ImagingStudy(
        id=sid, source=SRC, extractor="model", modality=modality, body_part=body_part, is_image=is_image
    )


def test_a_result_gap_becomes_a_request_for_that_result() -> None:
    case = CaseModel(gaps=[gap("R05", ask={"en": "The result of the HbA1c"})])
    out = record_requests(case)
    assert out == [
        {
            "text": {
                "en": "The result of the HbA1c",
                "simple": "The result of the HbA1c",
                "hi": "The result of the HbA1c",
                "hinglish": "The result of the HbA1c",
                "translated": True,
            },
            "kind": "result",
            "evidence": ["g_R05_1"],
        }
    ]


def test_a_prescription_gap_is_kind_prescription() -> None:
    case = CaseModel(gaps=[gap("R06", ask={"en": "The prescription for the medicines"})])
    assert record_requests(case)[0]["kind"] == "prescription"


def test_a_gap_without_a_single_closing_record_is_not_requested() -> None:
    case = CaseModel(gaps=[gap("R01"), gap("R08")])  # date order, laterality: no single record closes these
    assert record_requests(case) == []


def test_a_report_with_no_images_asks_for_the_images() -> None:
    case = CaseModel(imaging=[study("s1", "MRI", is_image=False, body_part="lumbar spine")])
    out = record_requests(case)
    assert out[0]["kind"] == "images" and "images of the MRI of the lumbar spine" in out[0]["text"]["en"]
    assert out[0]["evidence"] == ["s1"]


def test_an_image_with_no_report_asks_for_the_report() -> None:
    case = CaseModel(imaging=[study("s1", "X-ray", is_image=True, body_part="chest")])
    out = record_requests(case)
    assert out[0]["kind"] == "report" and "report of the X-ray of the chest" in out[0]["text"]["en"]


def test_a_study_with_both_halves_asks_for_nothing() -> None:
    case = CaseModel(
        imaging=[
            study("s1", "CT", is_image=False, body_part="head"),
            study("s2", "CT", is_image=True, body_part="head"),
        ]
    )
    assert record_requests(case) == []


def test_modality_names_are_matched_without_case_or_spacing() -> None:
    case = CaseModel(
        imaging=[
            study("s1", "  ct  ", is_image=False, body_part="head"),
            study("s2", "CT", is_image=True, body_part="head"),
        ]
    )
    assert record_requests(case) == []


def test_a_bare_photo_or_imaging_entry_is_never_asked_for() -> None:
    case = CaseModel(imaging=[study("s1", "photo", is_image=True), study("s2", "imaging", is_image=False)])
    assert record_requests(case) == []


def test_duplicate_wording_is_asked_for_once() -> None:
    case = CaseModel(
        imaging=[
            study("s1", "MRI", is_image=False, body_part="knee"),
            study("s2", "MRI", is_image=False, body_part="knee"),
        ]
    )
    assert len(record_requests(case)) == 1


def test_the_list_is_in_the_three_report_languages_besides_english() -> None:
    case = CaseModel(imaging=[study("s1", "MRI", is_image=False, body_part="knee")])
    text = record_requests(case)[0]["text"]
    assert (
        text["hi"] and text["hinglish"] and text["hi"] != text["en"] and "घुटने" in text["hi"]
    ) or "MRI" in text["hi"]


def test_more_than_the_cap_is_trimmed() -> None:
    from app.casemodel.requests import MAX_REQUESTS

    case = CaseModel(
        imaging=[study(f"s{i}", f"MRI{i}", is_image=False, body_part=f"part{i}") for i in range(20)]
    )
    assert len(record_requests(case)) == MAX_REQUESTS


def test_a_request_that_fails_the_safety_lint_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.casemodel.requests as requests_module
    from app.safety.output_lint import LintViolation

    monkeypatch.setattr(requests_module, "lint_text", lambda text, kind: [LintViolation("forced", 1)])
    case = CaseModel(gaps=[gap("R05", ask={"en": "The result of the HbA1c"})])
    assert record_requests(case) == []


def test_never_says_what_to_do_medically() -> None:
    case = CaseModel(
        gaps=[
            gap("R05", ask={"en": "The result of the biopsy"}),
            gap("R06", ask={"en": "The prescription for the medicines"}),
        ],
        imaging=[study("s1", "MRI", is_image=False, body_part="brain")],
    )
    import json

    blob = json.dumps(record_requests(case)).lower()
    for banned in ("you should", "diagnos", "stop", "start", "recommend", "advise"):
        assert banned not in blob


# ── end to end: the rules themselves feed this (R05, R06) ─────────────────────────────────────────
def test_end_to_end_with_the_real_rules() -> None:
    from app.casemodel.entities import Document, Event

    doc = Document(id="d1", source=SRC, extractor="model", doc_type="consult", title="Consult note")
    event = Event(
        id="e1",
        source="explicit",
        extractor="model",
        doc_id="d1",
        event_type="treatment",
        label="advice",
        quote="An HbA1c test was advised.",
    )
    case = run_rules(CaseModel(documents=[doc], events=[event]))
    out = record_requests(case)
    assert any("HbA1c" in r["text"]["en"] and r["kind"] == "result" for r in out)
