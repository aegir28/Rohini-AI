"""The doctor brief (doctor_brief.py): built in plain code from the stored case report, short, in a clinician's
register, and free of other clinicians' and facilities' names. Offline, no model."""

import copy
import json
from typing import Any

import pytest

from app.casemodel import doctor_brief
from app.casemodel.doctor_brief import LIMITS, PatientBasics, build_doctor_brief, redact
from app.schemas.doctor_brief import DoctorBrief
from tests.unit.casemodel.test_short_report import IDS, INPUTS, build, reg


def _wire(brief: dict[str, Any]) -> DoctorBrief:
    return DoctorBrief.model_validate({k: v for k, v in brief.items() if v is not None})


@pytest.mark.parametrize("path", INPUTS, ids=IDS)
def test_every_case_gives_a_short_valid_brief(path: Any) -> None:
    _, _, rep = build(path)
    stored = json.loads(json.dumps(rep))  # what the database hands back
    brief = build_doctor_brief(stored, PatientBasics(age_years=40, sex="F"))
    _wire(brief)
    for name, limit in LIMITS.items():
        assert len(brief[name]) <= limit, name
    assert brief["words"] <= 320, "about one phone screen"
    for key, value in brief.items():
        for line in value if isinstance(value, list) else [value] if isinstance(value, str) else []:
            if key == "caveat":
                continue
            assert len(line.split()) <= doctor_brief.MAX_LINE_WORDS + 1, line


def test_a_heart_case_reads_like_a_clinical_summary() -> None:
    _, _, rep = reg("SEVO-REG-HEART-001")
    brief = build_doctor_brief(
        rep, PatientBasics(age_years=54, sex="M"), visit={"date": "2026-10-20", "slot": "morning"}
    )
    assert brief["patient"] == "54 y, Male"
    assert brief["problems"] == ["Hypertension"]
    assert any(r.startswith("LDL Cholesterol: 158 mg/dL (H; ref") for r in brief["abnormal_results"])
    assert brief["normal_results_count"] == 4
    assert "Atorvastatin 20 mg 0-0-1" in brief["medicines"]
    assert any("ECG" in i for i in brief["imaging"])
    assert brief["patient_questions"], "what the patient wants to ask"
    assert brief["referred_for"] and brief["referred_for"].startswith("Cardiologist")
    assert brief["visit"] == {"date": "2026-10-20", "slot": "morning"}
    # The identity check quotes the patient's name on the documents: never shown to the clinic.
    assert not any("NAIR" in line or "Nair" in line for line in brief["flags"])


def test_names_of_other_doctors_and_facilities_never_reach_the_clinic() -> None:
    _, _, rep = reg("SEVO-REG-HEART-001")
    rep = copy.deepcopy(rep)
    rep["doctor_view"]["timeline"] = [
        {"id": "evt_09", "text": "2026-09-01: Angiography at Sunrise Heart Hospital by Dr. A. K. Sharma"},
        {"id": "evt_10", "text": "2026-09-05: Seen by Dr Mehta at Lotus Clinic, phone 98765 43210"},
    ]
    rep["doctor_view"]["imaging"] = [{"id": "img_9", "text": "MRI at Metro Imaging Centre: disc bulge L4-L5"}]
    rep["alerts"].append({"text": {"en": "CBC at City Path Labs (UHID: AB12345) differs"}, "rule": "R12"})
    text = json.dumps(build_doctor_brief(rep))
    for leaked in ("Sunrise", "Sharma", "Mehta", "Lotus", "Metro", "City Path", "98765", "AB12345"):
        assert leaked not in text, leaked
    assert "Angiography at a hospital by a previous doctor" in text
    assert "disc bulge L4-L5" in text, "the clinical content stays"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Your ECG report says sinus rhythm", "The ECG report says sinus rhythm"),
        ("Mr. R. NAIR prescription", "prescription"),
        ("Referred to AIIMS Institute of Medical Sciences", "Referred to a hospital"),
        ("Review after 2 weeks with reports", "Review after 2 weeks with reports"),
        ("ECG report 2026-09-30: rate 82 per minute", "ECG report 2026-09-30: rate 82 per minute"),
    ],
)
def test_redact(raw: str, expected: str) -> None:
    assert redact(raw) == expected


def test_identity_and_authenticity_checks_are_dropped_but_clinical_disagreements_stay() -> None:
    rep: dict[str, Any] = {
        "alerts": [
            {"text": {"en": "Different names on two documents"}, "rule": "R02"},
            {"text": {"en": "The stamp looks edited"}, "rule": "R11"},
            {"text": {"en": "Left knee in one report, right knee in another"}, "rule": "R08"},
        ],
        "doctor_view": {"discrepancies": [{"id": "R02_01", "text": "Name differs"}]},
    }
    brief = build_doctor_brief(rep)
    assert brief["flags"] == ["Left knee in one report, right knee in another"]


def test_an_empty_or_old_report_still_gives_a_brief() -> None:
    brief = build_doctor_brief({})
    _wire(brief)
    assert brief["symptoms"] == [] and brief["urgent"] is False and brief["caveat"]
    old = {"doctor_view": {"key_results": [{"id": "o1", "text": "Hb 8.1 g/dL (low)"}], "medicines": []}}
    assert build_doctor_brief(old)["abnormal_results"] == ["Hb 8.1 g/dL (low)"]


def test_urgent_signs_are_named() -> None:
    rep = {
        "urgent": {"show": True, "evidence": ["sym_01"]},
        "doctor_view": {"symptoms": [{"id": "sym_01", "text": "chest pain on exertion"}]},
    }
    brief = build_doctor_brief(rep)
    assert brief["urgent"] is True and brief["warning_signs"] == ["Chest pain on exertion"]


def test_patient_line() -> None:
    assert build_doctor_brief({}, PatientBasics(28, "F", True))["patient"] == "28 y, Female, pregnant"
    assert build_doctor_brief({}, PatientBasics(None, None, None))["patient"] is None


def test_the_brief_makes_no_model_call() -> None:
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(doctor_brief))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not any(m.startswith(("app.ai", "app.orchestration", "app.chat")) for m in imported)
