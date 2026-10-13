"""Unit traps, range sources, critical results, duplicates, and symptoms that keep their own wording and links."""

import pytest

from app.casemodel import labs, ranges, symptoms
from app.casemodel.build import FactIn, SourceDoc, build_case
from app.casemodel.labparse import parse_lab_text


@pytest.mark.parametrize(
    ("line", "lo", "hi"),
    [
        ("Absolute Lymphocyte Count 2,071 cells/µL 1.0 - 3.0", 1000, 3000),
        ("Absolute Monocyte Count 545 /µL 0.2 - 1.0", 200, 1000),
        ("Absolute Eosinophil Count 218 cells/cumm 0.02-0.5", 20, 500),
        ("Absolute Neutrophil Count 4.1 x10^3/µL 2.0-7.0", 2.0, 7.0),
        ("Platelet Count 242000 /cumm Ref: 1.5 - 4.1 lakh", 150000, 410000),
        ("RBC Count 4.92 x10^6/µL 4.50 - 5.50", 4.5, 5.5),
        ("RBC Count 4.92 x10^12/L 4.50 - 5.50", 4.5, 5.5),
    ],
)
def test_ranges_land_in_the_unit_of_the_value(line: str, lo: float, hi: float) -> None:
    p = parse_lab_text(line).results[0]
    assert (p.ref_low, p.ref_high) == (lo, hi)
    assert (
        ranges.resolve(
            p.label,
            p.value_num,
            p.value,
            p.unit,
            labs.PrintedRange("", p.ref_low, p.ref_high),
            None,
            "",
            38,
            "male",
        ).status
        == "normal"
    )


def test_a_range_on_the_next_line_or_in_a_table_elsewhere_is_found() -> None:
    nxt = parse_lab_text("Haemoglobin 13.2 g/dL\n(13.0 - 17.0)\n").results[0]
    assert (nxt.ref_low, nxt.ref_high) == (13.0, 17.0)
    two = parse_lab_text("Total Leucocyte Count (TLC)\n11,800 cells/cumm\nRef: 4000-11000\n").results[0]
    assert (two.ref_low, two.ref_high) == (4000, 11000)
    foot = parse_lab_text(
        "RBC Count 4.92 x10^6/µL\nReference Ranges: Platelet Count 1.5-4.1 lakh/cumm; RBC 4.5-5.5 x10^6/µL\n"
    ).results[0]
    assert (foot.ref_low, foot.ref_high) == (4.5, 5.5)


def test_a_printed_range_a_power_of_ten_off_is_rechecked() -> None:
    off = labs.PrintedRange(
        "1.0-3.0", 1.0, 3.0
    )  # a count in cells/uL printed in thousands, parsed with no unit
    got = ranges.resolve("Absolute Lymphocyte Count", 2071, "2071", "cells/µL", off, None, "", 38, "male")
    assert got.status == "normal" and got.rechecked and got.high == 3000


def test_the_lab_own_range_stands_when_it_is_not_a_unit_slip() -> None:
    own = labs.PrintedRange("13.0-14.0", 13.0, 14.0)
    got = ranges.resolve("Haemoglobin", 15.0, "15.0", "g/dL", own, None, "", 38, "male")
    assert got.status == "high" and not got.rechecked


def test_a_critical_result_is_marked_critical() -> None:
    printed = labs.PrintedRange("13-17", 13.0, 17.0)
    assert ranges.resolve("Haemoglobin", 5.2, "5.2", "g/dL", printed, None, "", 38, "male").critical
    assert not ranges.resolve("Haemoglobin", 11.5, "11.5", "g/dL", printed, None, "", 38, "male").critical
    assert ranges.resolve("Platelet Count", 15000, "15000", "cells/cumm", None, None, "", 38, "male").critical


def test_the_same_test_on_the_same_date_is_one_result() -> None:
    doc = SourceDoc("lab", "lab", ["Haemoglobin 13.2 g/dL 13-17\n"])

    def f(i):
        return FactIn(
            f"f{i}",
            "lab",
            1,
            "Haemoglobin 13.2 g/dL 13-17",
            "lab_result",
            "Haemoglobin",
            "13.2",
            "g/dL",
            date_iso="2026-10-01",
        )

    case = build_case("c", [doc], [f(1), f(2)])
    assert len(case.observations) == 1


def finds(text: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for f in symptoms.scan_text(text, None, None, narrative=True):
        if f.key:
            out[f.key] = symptoms.merge_how(out.get(f.key), f.how)
    return out


def test_each_symptom_keeps_its_own_wording() -> None:
    got = finds("My fever comes and goes. My cough is persistent. I get a headache occasionally.")
    assert got == {"fever": "comes and goes", "cough": "persistent", "headache": "occasional"}


def test_a_symptom_with_no_frequency_word_shows_none() -> None:
    assert finds("I have fever and cough since 3 days.") == {"fever": None, "cough": None}


def test_poor_sleep_because_of_the_cough_is_linked() -> None:
    got = finds("My cough is persistent and I sleep badly because of the cough.")
    assert got["cough"] == "persistent" and got["sleep_trouble"] == "because of the cough"


def test_the_effect_of_a_symptom_stays_with_that_symptom() -> None:
    assert finds("My cough is persistent and it affects my sleep.")["cough"] == "persistent, affects sleep"
