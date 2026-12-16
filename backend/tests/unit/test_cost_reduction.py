"""AI cost reduction (2026-12-16): the three changes and the settings that put each one back.

A. The v5 specialist `triage` section is checked item by item: one broken item no longer rejects the whole answer
   (on the release bench 44 % of specialist calls failed this way, ~43 % of all model spending).
B. The Interim Doctor's comparison runs at "medium" reasoning effort (setting: ADVISORAI_AI_REASONING_EFFORT_COMPARISON).
C. Routed mode can be set to 3 relevant specialists (ADVISORAI_MAX_ROUTED_SPECIALISTS); the default stays 4 because
   3 drops the specialist the case is about in 6 of 11 golden cases."""

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.ai.reasoning import effective_effort
from app.core.config import Settings
from app.orchestration.contracts import SpecialistModelOutput, keep_valid_triage

GOOD_ITEM: dict[str, Any] = {
    "text": "Ask a doctor whether X needs to be ruled out, because f1.",
    "fact_refs": ["f1"],
    "confidence": "medium",
}
UNCERTAINTY: dict[str, Any] = {"confidence": "medium", "would_change": "An ECG result."}


def _answer(triage: Any) -> dict[str, Any]:
    return {
        "status": "complete",
        "confidence": {"overall": "moderate", "reason": "The record is short."},
        "findings": [],
        "uncertainties": [],
        "missing_info": [],
        "contradictions": [],
        "considerations": [],
        "questions": [],
        "evidence_refs": [],
        "limitations": [],
        "triage": triage,
    }


def test_a_broken_triage_item_no_longer_rejects_the_whole_answer() -> None:
    broken = {"text": "", "fact_refs": [], "confidence": "certain"}
    triage = {
        "uncertainty": UNCERTAINTY,
        "must_rule_out": [GOOD_ITEM, broken],
        "suggested_tests": [],
        "med_risks": [],
    }
    out = SpecialistModelOutput.model_validate(_answer(triage))
    assert out.triage is not None
    assert [i.text for i in out.triage.must_rule_out] == [GOOD_ITEM["text"]]


def test_valid_items_are_kept_exactly_and_lists_keep_their_first_items() -> None:
    six = [{**GOOD_ITEM, "text": f"Ask a doctor whether X{n} needs to be ruled out."} for n in range(7)]
    got = keep_valid_triage(
        {"uncertainty": UNCERTAINTY, "must_rule_out": six, "suggested_tests": six, "med_risks": []}
    )
    assert got is not None
    assert [i["text"] for i in got["must_rule_out"]] == [i["text"] for i in six[:5]]
    assert len(got["suggested_tests"]) == 6
    assert got["empty_reasons"] == {"med_risks": "no_reason_given"}  # a fixed code, never invented words


def test_only_the_confidence_word_is_normalised_never_the_text() -> None:
    section: dict[str, Any] = {
        "uncertainty": {**UNCERTAINTY, "confidence": "High"},
        "must_rule_out": [{**GOOD_ITEM, "confidence": "LOW"}],
    }
    got = keep_valid_triage(section)
    assert got is not None
    assert got["uncertainty"]["confidence"] == "high" and got["must_rule_out"][0]["confidence"] == "low"
    assert got["must_rule_out"][0]["text"] == GOOD_ITEM["text"]


def test_a_triage_without_a_valid_uncertainty_is_left_out_not_guessed() -> None:
    assert keep_valid_triage({"must_rule_out": [GOOD_ITEM]}) is None
    assert keep_valid_triage("not a section") is None
    assert keep_valid_triage(None) is None


def test_a_given_empty_reason_is_kept_and_invalid_items_are_coded() -> None:
    got = keep_valid_triage(
        {
            "uncertainty": UNCERTAINTY,
            "must_rule_out": [{"text": "x"}],
            "med_risks": [],
            "empty_reasons": {"med_risks": "No medicines are recorded.", "other": "ignored"},
        }
    )
    assert got is not None
    assert got["empty_reasons"] == {
        "must_rule_out": "invalid_items_dropped",
        "suggested_tests": "no_reason_given",
        "med_risks": "No medicines are recorded.",
    }
    json.dumps(got)  # stored as an artifact extension


def test_the_comparison_runs_at_medium_by_default_and_high_by_setting() -> None:
    assert Settings(environment="test", _env_file=None).ai_reasoning_effort_comparison == "medium"
    lowered = {"specialist": "low", "comparison": "medium"}
    assert effective_effort("review", "review.interim_comparison", "medium", lowered) == "medium"
    assert (
        effective_effort("review", "review.interim_comparison", "medium", {**lowered, "comparison": "high"})
        == "high"
    )
    # the first pass keeps its own floor
    assert effective_effort("review", "review.interim_assessment", "medium", lowered) == "medium"
    # without the owner's setting (tests, tools) the comparison keeps its earlier floor
    assert effective_effort("review", "review.interim_comparison", "medium", None) == "high"


def test_the_routed_cap_is_four_by_default_and_three_by_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings(environment="test", _env_file=None).max_routed_specialists == 4
    monkeypatch.setenv("ADVISORAI_MAX_ROUTED_SPECIALISTS", "3")
    assert Settings(environment="test", _env_file=None).max_routed_specialists == 3
    monkeypatch.setenv("ADVISORAI_MAX_ROUTED_SPECIALISTS", "6")
    with pytest.raises(ValidationError):
        Settings(environment="test", _env_file=None)
