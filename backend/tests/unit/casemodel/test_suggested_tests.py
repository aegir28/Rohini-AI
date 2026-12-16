"""registry/suggested_tests.yaml and the must-not-miss Hindi lines: schema-checked loading, each rule fires on its own
example, and the report carries the tests deterministically. Clinical content is a DRAFT (reviewed: false)."""

from typing import Any

import pytest

from app.casemodel import registries, suggested
from app.casemodel.entities import CaseModel, Symptom
from app.casemodel.glossary import RegistryError
from app.casemodel.report import build_report

RULES = registries.suggested_tests()


def test_the_table_loads_and_every_line_has_hindi() -> None:
    assert len(RULES) >= 25
    for rule in RULES.values():
        assert rule["reviewed"] is False
        for t in rule["tests"]:
            assert t["question"].startswith("Ask your doctor whether ")
            assert any("ऀ" <= ch <= "ॿ" for ch in t["hi"])


@pytest.mark.parametrize("key", sorted(RULES))
def test_each_rule_fires_on_its_example(key: str) -> None:
    rule = RULES[key]
    got = {t.key.rsplit("_", 1)[0] for t in suggested.matching(rule["example"])}
    names = {t.name for t in suggested.matching(rule["example"])}
    assert key in got or {t["name"] for t in rule["tests"]} <= names, key


def test_quiet_case_suggests_nothing() -> None:
    assert suggested.matching("I want to understand my vitamin report.") == []


def test_no_test_is_listed_twice() -> None:
    got = suggested.matching(
        "chest pain and short of breath, can't breathe lying flat, swelling of both legs"
    )
    names = [t.name for t in got]
    assert len(names) == len(set(names)) and "ECG" in names


def test_schema_errors_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    good: dict[str, Any] = {
        "all": ["x"],
        "tests": [
            {
                "name": "ECG",
                "hi_name": "ईसीजी",
                "question": "Ask your doctor whether an ECG is needed.",
                "hi": "डॉक्टर से पूछें",
            }
        ],
        "example": "x",
        "src": ["nice"],
    }
    bad_cases = [
        {**good, "src": ["unknown_source"]},
        {**good, "example": ""},
        {**good, "tests": [{**good["tests"][0], "hi": "no hindi here"}]},
        {**good, "tests": [{**good["tests"][0], "question": "Get an ECG."}]},
        {**good, "all": ["("]},
        {**good, "extra": 1},
    ]
    for bad in bad_cases:
        registries.suggested_tests.cache_clear()
        monkeypatch.setattr(registries, "_load", lambda name, b=bad: {"version": 1, "rules": {"r": b}})
        with pytest.raises(RegistryError):
            registries.suggested_tests()
    registries.suggested_tests.cache_clear()
    monkeypatch.undo()
    registries.suggested_tests()


def test_every_must_not_miss_condition_has_hindi() -> None:
    reg = registries.must_not_miss()
    for rule in reg["rules"].values():
        for c in rule["conditions"]:
            assert c["hi"]["name"] and c["hi"]["check"]


def _case(*words: str) -> CaseModel:
    return CaseModel(
        symptoms=[
            Symptom(id=f"sym_{i}", name=w, source="user_reported", confidence=0.9)
            for i, w in enumerate(words)
        ],
        patient_concerns=list(words),
    )


def test_report_carries_tests_to_discuss_with_hindi() -> None:
    report = build_report(_case("burning while passing urine", "passing urine often"))
    lines = report["tests_to_discuss"]
    assert [i["name"] for i in lines] == ["urine dipstick test", "pregnancy test (if pregnancy is possible)"]
    assert lines[0]["text"]["en"].startswith("Ask your doctor whether")
    assert "डॉक्टर" in lines[0]["text"]["hi"]
    assert "tests_to_discuss" in report["section_order"]
    again = build_report(_case("burning while passing urine", "passing urine often"))["tests_to_discuss"]
    assert [i["name"] for i in again] == [i["name"] for i in lines]


def test_must_not_miss_lines_carry_hindi() -> None:
    from app.casemodel.conditions import must_not_miss

    items = must_not_miss(_case("chest pain since morning"))
    assert items and "तुरंत" in items[0]["name"]["hi"] and items[0]["confirm"]["hi"].startswith("डॉक्टर")
