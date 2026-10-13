"""Strict grounding: a report that disagrees with the extracted data is fixed from the data."""

import copy
from pathlib import Path
from typing import Any

import pytest

from app.casemodel import grounding
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "regressions" / "SEVO-REG-ACC-002"


@pytest.fixture(scope="module")
def built() -> tuple[dict[str, Any], Any, str]:
    case, src = case_from_input(read_input(ROOT / "input.json"))
    return build_report(case, source_text=src, lang="en"), case, src


def codes(fixes: list[Any]) -> list[str]:
    return [f.code for f in fixes]


def test_a_clean_report_needs_no_fix(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = built
    assert grounding.verify(copy.deepcopy(report), case, src) == []


def test_a_wrong_value_range_and_status_are_fixed_from_the_data(
    built: tuple[dict[str, Any], Any, str],
) -> None:
    report, case, src = copy.deepcopy(built[0]), built[1], built[2]
    crp = next(t for g in report["test_cards"] for t in g["tests"] if t["name"] == "CRP")
    crp["value"], crp["range"], crp["status"] = "1.2 mg/L", "0-50", "normal"
    got = codes(grounding.verify(report, case, src))
    assert {"test_value_fixed", "test_range_fixed", "test_status_fixed"} <= set(got)
    assert (crp["value"], crp["range"], crp["status"]) == ("18.4 mg/L", "< 6", "high")


def test_a_medicine_purpose_always_comes_from_the_reviewed_list(
    built: tuple[dict[str, Any], Any, str],
) -> None:
    report, case, src = copy.deepcopy(built[0]), built[1], built[2]
    card = next(c for c in report["prescription_cards"] if c["name"] == "Dextromethorphan")
    card["purpose"]["en"] = "Loosens phlegm."
    assert "medicine_purpose_fixed" in codes(grounding.verify(report, case, src))
    assert "does not loosen phlegm" in card["purpose"]["en"]


def test_a_medicine_not_in_the_records_is_removed(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = copy.deepcopy(built[0]), built[1], built[2]
    report["prescription_cards"].append({**report["prescription_cards"][0], "name": "Imaginol"})
    assert "medicine_card_without_source" in codes(grounding.verify(report, case, src))
    assert all(c["name"] != "Imaginol" for c in report["prescription_cards"])


def test_a_wrong_count_is_rewritten(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = copy.deepcopy(built[0]), built[1], built[2]
    line = next(i for i in report["in_short"] if "medicines" in i["text"]["en"])
    line["text"]["en"] = "Your prescription has 9 medicines."
    assert "medicine_count_fixed" in codes(grounding.verify(report, case, src))
    assert "5 medicines" in line["text"]["en"]


def test_a_number_that_is_nowhere_in_the_records_is_removed(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = copy.deepcopy(built[0]), built[1], built[2]
    report["in_short"].append(
        {
            "text": {
                "en": "Take 777 mg every day.",
                "simple": "Take 777 mg every day.",
                "hi": "",
                "hinglish": "",
            },
            "evidence": [],
        }
    )
    assert "untraceable_number_removed" in codes(grounding.verify(report, case, src))
    assert all("777" not in i["text"]["en"] for i in report["in_short"])
