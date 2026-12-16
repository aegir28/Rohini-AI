"""specialist_base_v5 triage: verified specialist possibilities flow into Possible conditions, Tests to discuss and
Medicine safety, deduped against the rules and the Interim Doctor, must-not-miss first, specialists kept."""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

from app.casemodel import team
from app.casemodel.ledger import Ledger
from app.orchestration import promptstore
from app.orchestration.contracts import SpecialistTriage

LED = Ledger.load(
    [
        {"id": "sym_1", "kind": "symptom", "label": "chest pain", "status": "verified", "fact_id": "f1"},
        {"id": "obs_1", "kind": "lab", "label": "Troponin", "status": "verified", "fact_id": "f2"},
        {"id": "med_1", "kind": "medicine", "label": "Ibuprofen", "status": "verified", "fact_id": "f3"},
        {"id": "x_1", "kind": "symptom", "label": "unverified", "status": "unverified", "fact_id": "f9"},
    ]
)


def _report() -> dict[str, Any]:
    def say(t: str) -> dict[str, Any]:
        return {"en": t, "simple": t, "hi": t, "hinglish": t, "translated": False}

    return {
        "conditions": [
            {
                "text": say("A heart attack (acute coronary syndrome) needs to be ruled out urgently"),
                "must_not_miss": True,
                "evidence": ["sym_1"],
                "rank": 1,
            },
            {
                "text": say("Muscle strain of the chest wall"),
                "must_not_miss": False,
                "evidence": ["sym_1"],
                "rank": 2,
            },
        ],
        "tests": [],
        "section_order": ["summary", "medicines", "tests", "gaps"],
    }


def _sp(name: str, **triage: Any) -> dict[str, Any]:
    t = {"must_rule_out": [], "suggested_tests": [], "med_risks": [], **triage}
    return {
        "report": {
            "name": name,
            "status": "complete",
            "findings": [],
            "considerations": [],
            "extensions": {"triage": t},
        }
    }


def _item(
    text: str, refs: list[str] | None = None, conf: str = "medium", urgent: bool = False
) -> dict[str, Any]:
    return {
        "text": text,
        "fact_refs": refs or ["f1"],
        "confidence": conf,
        "would_change": "an ECG result",
        "urgent": urgent,
    }


def test_duplicate_of_a_rule_item_is_not_repeated_but_gains_the_specialist() -> None:
    report = _report()
    team.merge(
        report,
        LED,
        [
            _sp(
                "Cardiology",
                must_rule_out=[
                    _item(
                        "Ask a doctor urgently whether a heart attack (acute coronary syndrome) needs to be ruled out, because of chest pain.",
                        urgent=True,
                    )
                ],
            )
        ],
    )
    texts = [c["text"]["en"] for c in report["conditions"]]
    assert len(texts) == 2
    assert (
        report["conditions"][0]["specialists"] == ["Cardiology"]
        and report["conditions"][0]["source"] == "rules"
    )


def test_must_not_miss_first_then_urgent_specialist_then_the_rest() -> None:
    report = _report()
    team.merge(
        report,
        LED,
        [
            _sp(
                "Cardiology",
                must_rule_out=[
                    _item(
                        "Ask a doctor whether stable angina (chronic coronary syndrome) needs to be ruled out, because of chest pain.",
                        conf="low",
                    ),
                    _item(
                        "Ask a doctor urgently whether a tear in the main artery (aortic dissection) needs to be ruled out, because of chest pain.",
                        urgent=True,
                    ),
                ],
            ),
        ],
    )
    names = [c["text"]["en"] for c in report["conditions"]]
    assert "acute coronary syndrome" in names[0]  # the rules' must-not-miss item stays first
    assert "aortic dissection" in names[1]  # then the urgent specialist rule-out
    assert "Muscle strain" in names[2]
    more = [c["text"]["en"] for c in report.get("conditions_more", [])]
    assert any("chronic coronary syndrome" in t for t in names + more)  # nothing verified is lost
    assert [c["rank"] for c in report["conditions"]] == list(range(1, len(report["conditions"]) + 1))


def test_the_same_point_from_two_specialists_is_one_line_with_both_names() -> None:
    report = _report()
    team.merge(
        report,
        LED,
        [
            _sp(
                "Cardiology",
                suggested_tests=[
                    _item(
                        "Ask your doctor whether a repeat troponin blood test is needed, because the first was borderline.",
                        ["f2"],
                    )
                ],
            ),
            _sp(
                "Emergency medicine",
                suggested_tests=[
                    _item(
                        "Ask your doctor whether a repeat troponin blood test is needed, because of ongoing chest pain.",
                        ["f1"],
                        conf="high",
                    )
                ],
            ),
            _sp(
                "Pulmonology",
                suggested_tests=[
                    _item("Ask your doctor whether a chest X-ray is needed, because of chest pain.")
                ],
            ),
        ],
    )
    tests = report["tests_to_discuss"]
    assert len(tests) == 2
    trop = next(t for t in tests if "troponin" in t["text"]["en"])
    assert trop["specialists"] == ["Cardiology", "Emergency medicine"] and trop["confidence"] == "high"
    assert set(trop["evidence"]) == {"obs_1", "sym_1"} and trop["source"] == "specialist"
    assert tests[0] is trop  # two specialists agreeing come first
    assert report["section_order"].index("tests_to_discuss") == report["section_order"].index("tests") + 1


def test_medicine_risks_go_to_medicine_safety_and_unverified_items_are_dropped() -> None:
    report = _report()
    fixes = team.merge(
        report,
        LED,
        [
            _sp(
                "Clinical pharmacology",
                med_risks=[
                    _item(
                        "Ask your doctor whether ibuprofen is safe with the kidney results, as NSAIDs can harm the kidneys.",
                        ["f3"],
                    ),
                    _item("A risk citing an unverified fact.", ["f9"]),
                    _item("A risk citing an unknown fact.", ["nope"]),
                ],
            ),
        ],
    )
    assert [m["text"]["en"][:30] for m in report["medicine_safety"]] == ["Ask your doctor whether ibupro"]
    assert report["medicine_safety"][0]["specialists"] == ["Clinical pharmacology"]
    assert "medicine_safety" in report["section_order"]
    assert any(f.code == "specialist_triage_unverified" for f in fixes)


def test_team_findings_are_still_kept_for_the_detail_view() -> None:
    report = _report()
    sp = _sp("Cardiology")
    sp["report"]["findings"] = [
        {"statement": "The troponin is borderline.", "importance": "low", "fact_refs": ["f2"]}
    ]
    team.merge(report, LED, [sp])
    assert report["team_findings"]["details"][0]["specialist"] == "Cardiology"


def test_merge_is_deterministic() -> None:
    sps = [
        _sp(
            "Cardiology",
            must_rule_out=[
                _item(
                    "Ask a doctor urgently whether a blood clot in the lung (pulmonary embolism) needs to be ruled out.",
                    urgent=True,
                )
            ],
        )
    ]
    a, b = _report(), _report()
    team.merge(a, LED, copy.deepcopy(sps))
    team.merge(b, LED, copy.deepcopy(sps))
    assert a == b


def test_an_empty_triage_list_needs_a_reason() -> None:
    ok = {
        "must_rule_out": [],
        "suggested_tests": [],
        "med_risks": [],
        "uncertainty": {"confidence": "low", "would_change": "an ECG"},
        "empty_reasons": {
            "must_rule_out": "No warning sign in my area.",
            "suggested_tests": "Nothing to add.",
            "med_risks": "No medicines are recorded.",
        },
    }
    SpecialistTriage.model_validate(ok)
    with pytest.raises(ValidationError):
        SpecialistTriage.model_validate({**ok, "empty_reasons": {}})
    with pytest.raises(ValidationError):  # an item must cite the record
        SpecialistTriage.model_validate(
            {**ok, "must_rule_out": [{"text": "x", "fact_refs": [], "confidence": "low"}]}
        )


def test_v4_and_v5_are_selectable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADVISORAI_SPECIALIST_PROMPT_VERSION", raising=False)
    assert promptstore.specialist_base_version() == 5
    assert "must_rule_out" in promptstore.specialist_prompt("cardiology", medication=False).text
    monkeypatch.setenv("ADVISORAI_SPECIALIST_PROMPT_VERSION", "4")
    assert promptstore.specialist_base_version() == 4
    assert "must_rule_out" not in promptstore.specialist_prompt("cardiology", medication=False).text
    monkeypatch.setenv("ADVISORAI_SPECIALIST_PROMPT_VERSION", "7")
    with pytest.raises(promptstore.PromptError):
        promptstore.specialist_base_version()
