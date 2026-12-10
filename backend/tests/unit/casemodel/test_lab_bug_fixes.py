"""Four lab bugs: decimal durations, haemolysed potassium, repeated results in the report, age listed as a lab.

The haemolysed-potassium wording is a DRAFT: reviewed: false (needs doctor review)."""

from app.casemodel import symptoms
from app.casemodel.build import HAEMOLYSED_K_LINE, FactIn, SourceDoc, build_case
from app.casemodel.guard import find_red_flags
from app.casemodel.report import _unique_results


def _fact(i: int, label: str, value: str, unit: str | None, quote: str, date: str = "2026-10-01") -> FactIn:
    return FactIn(f"f{i}", "lab", 1, quote, "lab_result", label, value, unit, date_iso=date)


def test_days_in_parses_decimals() -> None:
    assert symptoms.days_in("fever for 3.5 days") == 3.5
    assert symptoms.days_in("5 days") == 5
    assert symptoms.days_in("2 weeks") == 14


def _potassium(text: str):  # type: ignore[no-untyped-def]
    doc = SourceDoc("lab", "lab", [text])
    return build_case("c", [doc], [_fact(1, "Potassium", "7.2", "mmol/L", "Potassium 7.2 mmol/L 3.5-5.1")])


def test_critical_potassium_is_an_emergency_without_haemolysis() -> None:
    case = _potassium("Potassium 7.2 mmol/L 3.5-5.1\n")
    assert case.observations[0].critical
    assert find_red_flags(case)


def test_haemolysed_potassium_raises_no_emergency_and_says_repeat() -> None:
    case = _potassium("Sample: haemolysed\nPotassium 7.2 mmol/L 3.5-5.1\n")
    o = case.observations[0]
    assert not o.critical
    assert not find_red_flags(case)
    assert o.note == HAEMOLYSED_K_LINE
    assert "falsely high (haemolysed sample); repeat the test" in o.note


def test_the_same_result_is_listed_once() -> None:
    doc = SourceDoc("lab", "lab", ["eGFR 88\n"])
    case = build_case("c", [doc], [_fact(1, "eGFR", "88", "mL/min", "eGFR 88")])
    case.observations.append(case.observations[0].model_copy(update={"id": "dup"}))
    assert len(case.observations) == 2
    assert len(_unique_results(case.observations)) == 1


def test_age_is_not_a_lab_value() -> None:
    doc = SourceDoc("lab", "lab", ["Age: 45\nHaemoglobin 13.2 g/dL 13-17\n"])
    case = build_case(
        "c",
        [doc],
        [
            _fact(1, "Age", "45", "years", "Age: 45"),
            _fact(2, "Haemoglobin", "13.2", "g/dL", "Haemoglobin 13.2 g/dL 13-17"),
        ],
    )
    assert [o.name for o in case.observations] == ["Haemoglobin"]
