"""A combination strength ("49/51 mg") is one strength and must be kept verbatim, never cut to its last number
("51 mg"), which would be a different dose. All names and text are invented."""

from typing import Any

import pytest

from app.casemodel.rxparse import parse_line
from app.docintel.normalize import MedicationDetail
from tests.unit.test_normalization_regressions import only

CASES = [
    ("Sacubitril valsartan 49/51 mg twice daily", "49/51", "mg"),
    ("Amlodipine valsartan hydrochlorothiazide 5/160/12.5 mg once daily", "5/160/12.5", "mg"),
    ("Glimepiride metformin 1/500 mg twice daily", "1/500", "mg"),
    ("Syrup paracetamol 0.5 mg/5 ml three times a day", "0.5", "mg/5 ml"),
    ("Tablet metformin 500 mg twice daily", "500", "mg"),
    ("Tablet metformin 500-1000 mg twice daily", "500-1000", "mg"),
]


@pytest.mark.parametrize(("text", "dose", "unit"), CASES)
def test_normalizer_keeps_combination_strength(text: Any, dose: Any, unit: Any) -> None:
    d = only("medication", text)
    assert isinstance(d, MedicationDetail)
    assert (d.dose, d.unit) == (dose, unit)


@pytest.mark.parametrize(
    ("line", "dose_text"),
    [
        ("Tab Sacubitril valsartan 49/51 mg twice daily", "49/51 mg"),
        ("Tab Telmisartan amlodipine 40/5 mg OD", "40/5 mg"),
        ("Tab Amlodipine/Valsartan/HCTZ 5/160/12.5 mg OD x 5 days", "5/160/12.5 mg"),
        ("Tab Glimepiride 10/20 mg BD", "10/20 mg"),
        ("Syp Paracetamol 0.5 mg/5 ml TDS", "0.5 mg/5ml"),
        ("Tab Metformin 500 mg BD", "500 mg"),
    ],
)
def test_prescription_parser_keeps_combination_strength(line: Any, dose_text: Any) -> None:
    rx = parse_line(line, 1)
    assert rx is not None
    assert rx.dose == dose_text


def test_combination_strength_is_not_read_as_a_duration_or_single_number() -> None:
    rx = parse_line("Tab Amlodipine/Valsartan/HCTZ 5/160/12.5 mg OD", 1)
    assert rx is not None
    assert rx.days is None
    assert rx.dose_num is None  # no single number stands for a combination
    week = parse_line("Tab Metformin 500 mg BD x 7/7", 1)
    assert week is not None and week.days == 7
