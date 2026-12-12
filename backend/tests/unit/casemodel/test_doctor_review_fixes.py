"""The eight problems the simulated doctor review of the live-model reports found (company/doctor-validation/results/
SIMULATED-REVIEW-SUMMARY.md), each pinned at the unit level. The end-to-end versions are the regression cases
SEVO-REG-PREG-002, -DAY-001, -NAMES-001, -DM-002, -KID-002, -TB-001, -SUMMARY-001, -FOOT-001 and -WORDING-001."""

from datetime import date
from pathlib import Path

from app.casemodel import dangersigns, labs, mainfindings
from app.casemodel.advice import build_advice
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.questions import _an, _topic
from app.casemodel.report import build_report

CASES = Path(__file__).resolve().parents[4] / "evals" / "casemodel"
TODAY = date(2026, 12, 12)


def _case(case_id: str):  # type: ignore[no-untyped-def]
    return case_from_input(read_input(CASES / case_id / "input.json"))


def _bullets(case_id: str) -> list[str]:
    case, src = _case(case_id)
    return [b["text"]["en"] for b in build_report(case, source_text=src, today=TODAY)["bullets"]]


def test_pregnancy_danger_combination_turns_on_the_banner_and_leads() -> None:
    case, src = _case("SEVO-SYN-PRE-010")
    found = dangersigns.find(case, src)
    assert found and "150/98" in found[0].bullet
    report = build_report(case, source_text=src, today=TODAY)
    assert report["urgent"]["show"] and "today" in report["urgent"]["text"]["en"]
    assert "150/98" in report["bullets"][0]["text"]["en"]


def test_no_pregnancy_danger_without_high_blood_pressure() -> None:
    case, _ = _case("SEVO-SYN-PRE-009")
    assert dangersigns.find(case, "20 weeks pregnant. Blood pressure 118/76 mmHg.") == []


def test_old_records_are_not_counted_to_today() -> None:
    case, _ = _case("SEVO-SYN-PAE-015")
    adv = build_advice(case, TODAY)
    assert not adv.anchor_is_today and adv.day_of_illness == 4
    assert not any("Today is day" in b for b in _bullets("SEVO-SYN-PAE-015"))


def test_scan_finding_and_trend_lead_the_summary() -> None:
    assert "undisplaced fracture of the distal radius" in _bullets("SEVO-SYN-PAE-016")[0]
    case, _ = _case("SEVO-SYN-KID-013")
    trend = mainfindings.trend_findings(case)
    assert trend and "1.6, then 1.9, then 2.3" in trend[0].text


def test_note_contradicted_by_the_report_is_said() -> None:
    case, _ = _case("SEVO-SYN-DIA-006")
    found = mainfindings.history_vs_report(case)
    assert found is not None and "sore" in found.text


def test_tests_before_a_long_term_diagnosis_are_not_a_date_conflict() -> None:
    assert not any("before the injury" in b for b in _bullets("SEVO-SYN-DIA-005"))


def test_another_persons_values_are_never_called_yours() -> None:
    bullets = " ".join(_bullets("SEVO-SYN-CAR-004"))
    assert "another person's name" in bullets
    assert "blood pressure is raised" not in bullets.lower()


def test_impossible_values_are_never_called_raised() -> None:
    for cid in ("SEVO-SYN-CAR-003", "SEVO-SYN-THY-008"):
        text = " ".join(_bullets(cid)).lower()
        assert "typing mistake" in text and "720" not in text and "4500" not in text


def test_glucose_in_mmol_is_not_called_impossible() -> None:
    assert labs.implausible("FBS", 7.0, "mmol/L", False) is None
    assert labs.implausible("FBS", 0.3, "mmol/L", False) == "value"


def test_long_cough_asks_about_tb() -> None:
    case, src = _case("SEVO-SYN-GEN-019")
    report = build_report(case, source_text=src, today=TODAY)
    qs = [q["text"] for aud in ("current", "second") for q in report["questions"][aud]]
    assert any("sputum test for TB" in q for q in qs)


def test_question_topics_read_as_plain_phrases() -> None:
    assert _topic("20 weeks pregnant") == "pregnancy"
    assert _topic("one seizure") == "seizure"
    assert _topic("diabetes diagnosed") == "diabetes"
    assert _topic("grip weak in the left hand") == "weak grip in the left hand"
    assert _topic("reduced ability to bend and straighten the") is None
    assert (_an("MRI of the knee"), _an("blood test"), _an("ultrasound")) == ("an", "a", "an")
