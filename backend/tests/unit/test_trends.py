"""One lab value across a person's reports: only real repeats, only what the numbers did, never advice."""

from typing import Any

from app.casemodel.trends import collect, describe, person_trends


def board(date: str, *rows: tuple[str, float, str, float | None, float | None, str]) -> dict[str, Any]:
    return {
        "type": "range_bullets",
        "data": {
            "date": date,
            "rows": [
                {"name": n, "value": v, "unit": u, "low": lo, "high": hi, "status": st}
                for n, v, u, lo, hi, st in rows
            ],
        },
    }


HB = "Haemoglobin"


def test_the_same_test_months_apart_in_two_reports_becomes_a_series() -> None:
    old = {"visuals": [board("2026-01-10", (HB, 9.1, "g/dL", 12.0, 15.0, "low"))]}
    new = {"visuals": [board("2026-05-12", (HB, 10.4, "g/dL", 12.0, 15.0, "low"))]}
    out = person_trends([("c2", new), ("c1", old)])
    assert len(out) == 1
    s = out[0]
    assert [p["date"] for p in s["points"]] == ["2026-01-10", "2026-05-12"]
    assert s["change"]["absolute"] == 1.3 and s["versus_printed_range"] == "closer"
    assert "went up from 9.1 to 10.4 g/dL" in s["summary"]
    assert "closer to it than before" in s["summary"]


def test_a_single_date_is_not_a_trend() -> None:
    assert person_trends([("c1", {"visuals": [board("2026-01-10", (HB, 9.1, "g/dL", 12, 15, "low"))]})]) == []


def test_the_same_date_twice_counts_once_and_the_newest_report_wins() -> None:
    a = {"visuals": [board("2026-01-10", (HB, 9.1, "g/dL", 12, 15, "low"))]}
    b = {
        "visuals": [
            board("2026-01-10", (HB, 7.7, "g/dL", 12, 15, "low")),
            board("2026-03-01", (HB, 11, "g/dL", 12, 15, "low")),
        ]
    }
    s = collect([("new", b), ("old", a)])[0]
    assert [p.value for p in s.points] == [7.7, 11.0]


def test_different_units_are_never_mixed() -> None:
    a = {"visuals": [board("2026-01-10", ("Glucose", 90, "mg/dL", None, None, "no_range"))]}
    b = {"visuals": [board("2026-02-10", ("Glucose", 5.0, "mmol/L", None, None, "no_range"))]}
    assert person_trends([("a", a), ("b", b)]) == []


def test_a_trend_line_inside_one_report_joins_the_others() -> None:
    line = {
        "type": "trend_line",
        "unit": "mmol/L",
        "series": [{"label": "HbA1c"}],
        "reference_band": [None, 6.0],
        "data": {
            "points": [
                {"date": "2026-01-01", "value": 8.0, "status": "high"},
                {"date": "2026-03-01", "value": 7.0, "status": "high"},
            ]
        },
    }
    later = {"visuals": [board("2026-06-01", ("HbA1c", 6.4, "mmol/L", None, 6.0, "high"))]}
    s = collect([("c2", later), ("c1", {"visuals": [line]})])[0]
    assert len(s.points) == 3 and s.high == 6.0


def test_the_words_never_judge_or_advise() -> None:
    a = {"visuals": [board("2026-01-10", (HB, 13.0, "g/dL", 12, 15, "normal"))]}
    b = {"visuals": [board("2026-05-10", (HB, 8.0, "g/dL", 12, 15, "low"))]}
    text = person_trends([("a", a), ("b", b)])[0]["summary"].lower()
    for banned in (
        "better",
        "worse",
        "improv",
        "deteriorat",
        "you should",
        "stop",
        "start taking",
        "diagnos",
    ):
        assert banned not in text
    assert "further from it than before" in text and "a doctor can say" in text


def test_bad_rows_are_ignored_not_fatal() -> None:
    junk = {
        "visuals": [
            {
                "type": "range_bullets",
                "data": {"date": "yesterday", "rows": [{"name": "X", "value": "high"}]},
            },
            {"type": "trend_line"},
            {},
        ]
    }
    assert person_trends([("a", junk), ("b", {})]) == []
    assert describe.__name__ == "describe"


def test_the_sentence_is_written_in_hindi_and_hinglish_with_the_same_numbers() -> None:
    old = {"visuals": [board("2026-01-10", (HB, 9.1, "g/dL", 12.0, 15.0, "low"))]}
    new = {"visuals": [board("2026-05-12", (HB, 10.4, "g/dL", 12.0, 15.0, "low"))]}
    en = person_trends([("c2", new), ("c1", old)], "en")[0]["summary"]
    hi = person_trends([("c2", new), ("c1", old)], "hi")[0]["summary"]
    hl = person_trends([("c2", new), ("c1", old)], "hinglish")[0]["summary"]
    assert hi != en and hl != en and hi != hl
    for text in (en, hi, hl):
        assert all(x in text for x in ("9.1", "10.4", "g/dL", "2026", HB))
    assert "10 Jan 2026" in en and "12 May 2026" in en and "10 Jan 2026" in hl
    assert "10 जनवरी 2026" in hi and "12 मई 2026" in hi
    assert "बढ़कर" in hi and "badhkar" in hl
    assert (
        person_trends([("c2", new), ("c1", old)], "fr")[0]["summary"] == en
    )  # an unknown language is English


def test_dates_read_the_human_way_and_a_bad_date_is_left_alone() -> None:
    from app.casemodel.trends import human_date

    assert human_date("2026-05-12") == "12 May 2026"
    assert human_date("2026-12-01", "hi") == "1 दिसंबर 2026"
    assert human_date("2026-13-40") == "2026-13-40" and human_date("soon") == "soon"
