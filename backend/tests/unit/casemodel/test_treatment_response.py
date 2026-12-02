"""The questions a person asks a new doctor when the treatment so far has not helped (questions._treatment_response):
only when the case shows it, with the same day count as the rest of the report, short, and never a guess."""

import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.casemodel import quality, regress
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

REG = Path(__file__).resolve().parents[4] / "evals" / "regressions"
TODAY = date(2026, 10, 13)


def report_for(name: str) -> dict[str, Any]:
    d = REG / name
    spec = regress.load(d)
    case, src = case_from_input(read_input((d / spec.get("input", "input.json")).resolve()))
    return build_report(case, source_text=src, lang="en", today=TODAY)


def texts(report: dict[str, Any], audience: str) -> list[str]:
    return [q["text"] for q in report["questions"][audience]]


@pytest.mark.parametrize(
    ("name", "meds", "symptom"),
    [
        ("SEVO-REG-FEVER-001", ("Azithromycin", "Cetirizine"), "fever"),
        ("SEVO-REG-HEART-001", ("Amlodipine", "Aspirin"), "chest discomfort"),
    ],
)
def test_a_lasting_symptom_on_named_medicines_asks_what_could_explain_it(
    name: str, meds: tuple[str, ...], symptom: str
) -> None:
    report = report_for(name)
    current = [t for t in texts(report, "current") if "has lasted" in t]
    second = [t for t in texts(report, "second") if "despite" in t]
    assert len(current) == 1 and len(second) == 1
    for med in meds:
        assert med in current[0] and med in second[0]
    assert symptom in current[0].lower() and symptom in second[0].lower()
    # one question for each doctor, short, and clean under the question rules
    for t in (*current, *second):
        assert quality.question_problems(t) == []


def test_the_day_count_is_the_one_the_rest_of_the_report_uses() -> None:
    report = report_for("SEVO-REG-FEVER-001")
    asked = next(t for t in texts(report, "current") if "has lasted" in t)
    found = re.search(r"lasted (\d+) days", asked)
    assert found is not None
    days = int(found.group(1))
    others = " ".join(t for t in texts(report, "current") if "has lasted" not in t)
    assert f"about {days} days" in others or report["day_of_illness"]["day"] == days


@pytest.mark.parametrize(
    "name", ["SEVO-REG-ACC-001", "SEVO-REG-DM-001", "SEVO-REG-KID-001", "SEVO-REG-PREG-001"]
)
def test_no_such_question_when_the_case_does_not_show_a_lasting_symptom_on_medicines(name: str) -> None:
    report = report_for(name)
    for audience in ("current", "second"):
        assert not [t for t in texts(report, audience) if "has lasted" in t or "despite" in t]


def test_every_regression_case_keeps_five_questions_each_with_no_repeats() -> None:
    for d in sorted(REG.iterdir()):
        if not (d / "regression.yaml").is_file():
            continue
        report = report_for(d.name)
        for audience in ("current", "second"):
            got = texts(report, audience)
            assert len(got) == 5, (d.name, audience)
            assert len({g.lower() for g in got}) == 5, (d.name, audience)
