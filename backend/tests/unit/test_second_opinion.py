"""Second opinion: agreement, difference, new information, change and open items, side by side. Never a winner.

Pure comparison tests over invented contexts, then the whole second-opinion run through the real stages and the same
reference orchestrator as the first analysis (offline provider), with a different specialist set on each side."""

import json
import re
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration.context import build_case_context
from app.orchestration.second_opinion import LABEL_A, LABEL_B, NEUTRAL, compare, merge_model_rows
from app.safety.output_lint import lint_text
from app.schemas.comparison import Comparison
from tests.medical_fixtures import INPUTS, fx, texts_for
from tests.orch_support import DOC_B8, drive, make_rig, second_opinion_rig
from tests.specialist_support import relaxed_reading_policy, specialist_responder

pytestmark = pytest.mark.anyio

WINNER_WORDS = re.compile(
    r"\b(?:better|worse|wins?|winner|correct|incorrect|wrong|right|best|switch|trust|score)\b", re.I
)


def ctx(facts: list) -> Any:  # type: ignore[type-arg]
    return build_case_context(INPUTS, facts, [], 0, texts_for(facts))


def rows_by_topic(c: Comparison) -> dict[str, Any]:
    return {r.topic: r for r in c.rows}


# ══ the comparison itself ═════════════════════════════════════════════════════════════════════════════
def test_agreement_difference_change_new_information_and_open_items_are_each_found() -> None:
    first = ctx(
        [
            fx("a1", "doc_a", "medication", "Metformin 500 mg twice daily"),
            fx("a2", "doc_a", "medication", "Atorvastatin 20 mg at night"),
            fx("a3", "doc_a", "lab_result", "HbA1c 8.2 %", date="12 April 2026"),
            fx("a4", "doc_a", "diagnosis", "Type 2 diabetes"),
            fx("a5", "doc_a", "symptom", "Increased thirst"),
        ]
    )
    second = ctx(
        [
            fx("b1", "doc_b", "medication", "Metformin 1000 mg twice daily"),
            fx("b2", "doc_b", "medication", "Atorvastatin 20 mg at night"),
            fx("b3", "doc_b", "lab_result", "HbA1c 7.1 %", date="12 April 2026"),
            fx("b4", "doc_b", "diagnosis", "Type 2 diabetes"),
            fx("b5", "doc_b", "imaging_finding", "Ultrasound of abdomen shows fatty liver", date="May 2026"),
        ]
    )
    c, _ = compare(first, second)
    by = rows_by_topic(c)
    assert by["Metformin"].relationship == "changed"  # a documented dose differs
    assert (
        by["Atorvastatin"].relationship == "agreement"
        and by["Atorvastatin"].evidence_a
        and by["Atorvastatin"].evidence_b
    )
    assert by["HbA1c"].relationship == "differs"
    assert by["Type 2 diabetes"].relationship == "agreement"
    assert by["Increased thirst"].relationship == "unresolved"  # only the first opinion mentions it
    new = next(r for r in c.rows if r.relationship == "new_info")
    assert new.evidence_a == [] and new.evidence_b == ["ev_b5"]
    assert {r.relationship for r in c.rows} == {"agreement", "differs", "changed", "new_info", "unresolved"}
    assert (c.opinion_a_label, c.opinion_b_label) == (LABEL_A, LABEL_B)


def test_a_scan_row_is_named_after_the_study_not_after_one_records_sentence() -> None:
    first = ctx(
        [
            fx(
                "a1",
                "doc_a",
                "imaging_finding",
                "Angiogram reported. Impression: 70 percent narrowing of the LAD artery",
            ),
            fx(
                "a2",
                "doc_a",
                "imaging_finding",
                "MRI of the lumbar spine shows a disc bulge. Impression: L4-L5 disc bulge",
            ),
        ]
    )
    second = ctx(
        [
            fx(
                "b1",
                "doc_b",
                "imaging_finding",
                "Angiogram reported. Impression: 50 percent narrowing of the LAD artery",
            ),
            fx(
                "b2",
                "doc_b",
                "imaging_finding",
                "MRI of the lumbar spine shows a disc bulge. Impression: L4-L5 disc bulge",
            ),
        ]
    )
    c, _ = compare(first, second)
    by = rows_by_topic(c)
    assert by["Angiogram"].relationship == "differs"
    # both sentences are still quoted in full underneath, each with its own number
    assert "70 percent" in by["Angiogram"].opinion_a and "50 percent" in by["Angiogram"].opinion_b
    assert by["MRI of the lumbar spine"].relationship == "agreement"
    assert all(len(r.topic) < 40 for r in c.rows)


def test_both_sides_are_quoted_with_their_own_values_and_neither_is_preferred() -> None:
    first = ctx([fx("a", "doc_a", "lab_result", "HbA1c 8.2 %", date="12 April 2026")])
    second = ctx([fx("b", "doc_b", "lab_result", "HbA1c 7.1 %", date="12 April 2026")])
    (row,) = compare(first, second)[0].rows
    assert row.relationship == "differs" and "8.2" in row.opinion_a and "7.1" in row.opinion_b
    assert row.evidence_a == ["ev_a"] and row.evidence_b == ["ev_b"] and set(row.item_ids) == {"a", "b"}


def test_a_result_on_a_different_date_is_new_information_not_a_disagreement() -> None:
    first = ctx([fx("a", "doc_a", "lab_result", "HbA1c 8.2 %", date="12 April 2026")])
    second = ctx([fx("b", "doc_b", "lab_result", "HbA1c 7.1 %", date="15 June 2026")])
    assert compare(first, second)[0].rows[0].relationship == "new_info"


def test_two_mentions_with_nothing_comparable_are_unresolved_never_agreement() -> None:
    first = ctx([fx("a", "doc_a", "medication", "Ramipril")])
    second = ctx([fx("b", "doc_b", "medication", "Ramipril 5 mg daily")])
    assert compare(first, second)[0].rows[0].relationship == "unresolved"


def test_a_changed_recommendation_is_shown_side_by_side_without_choosing() -> None:
    first = ctx([fx("a", "doc_a", "recommendation", "Review in three months")])
    second = ctx([fx("b", "doc_b", "recommendation", "Repeat the scan this month")])
    c, _ = compare(first, second)
    (row,) = c.rows
    assert row.topic == "Recommended next steps" and row.relationship == "changed"
    assert "three months" in row.opinion_a and "this month" in row.opinion_b
    same = compare(first, ctx([fx("c", "doc_b", "recommendation", "Review in three months")]))[0]
    assert same.rows[0].relationship == "agreement"
    assert compare(first, ctx([]))[0].rows[0].relationship == "unresolved"
    assert compare(ctx([]), second)[0].rows[0].relationship == "new_info"


def test_nothing_in_the_comparison_names_a_winner_a_score_or_a_switch() -> None:
    first = ctx(
        [
            fx("a", "doc_a", "medication", "Metformin 500 mg twice daily"),
            fx("a2", "doc_a", "recommendation", "Review soon"),
        ]
    )
    second = ctx(
        [
            fx("b", "doc_b", "medication", "Metformin 1000 mg twice daily"),
            fx("b2", "doc_b", "recommendation", "Review later"),
        ]
    )
    c, _ = compare(first, second)
    assert set(Comparison.model_fields) == {
        "opinion_a_label",
        "opinion_b_label",
        "rows",
        "next_questions",
        "answered_by_opinion",
    }  # no field could carry a verdict
    text = json.dumps(c.model_dump(mode="json"))
    assert not WINNER_WORDS.search(text.replace("evidence", ""))
    for row in c.rows:
        assert not lint_text(f"{row.topic}. {row.opinion_a}. {row.opinion_b}", "patient_fact")
    for q in c.next_questions:
        assert q.text.endswith("?") and not lint_text(q.text, "question")


def test_a_quoted_instruction_in_a_document_is_not_echoed_as_our_wording() -> None:
    first = ctx([fx("a", "doc_a", "recommendation", "Stop taking aspirin now")])
    second = ctx([fx("b", "doc_b", "recommendation", "Continue as before")])
    c, notes = compare(first, second)
    assert notes == {"neutralised_rows": 1}
    (row,) = c.rows
    assert row.opinion_a == NEUTRAL and "Stop taking aspirin" not in json.dumps(c.model_dump(mode="json"))
    assert row.evidence_a == ["ev_a"]  # the quote is still reachable through its evidence id


def test_unverified_facts_never_take_part() -> None:
    texts = {"doc_a": texts_for([fx("a", "doc_a", "symptom", "Cough")])["doc_a"]}
    first = build_case_context(INPUTS, [fx("a", "doc_a", "symptom", "Cough")], [], 0, texts)
    second = build_case_context(
        INPUTS, [fx("b", "doc_b", "symptom", "Fever")], [], 0
    )  # page text not checked
    c, _ = compare(first, second)
    assert [r.relationship for r in c.rows] == [
        "unresolved"
    ]  # the unchecked second-opinion fact is not evidence


def test_a_topic_the_second_opinion_mentions_marks_a_first_question_partly_answered_never_answered() -> None:
    from app.schemas.questions import Question

    first = ctx([fx("a", "doc_a", "medication", "Metformin 500 mg twice daily")])
    second = ctx([fx("b", "doc_b", "medication", "Metformin 1000 mg twice daily")])
    q = Question(
        id="q_1",
        audience="current_doctor",
        priority=1,
        category="medication",
        text="Is this dose right?",
        trigger="medication",
        linked_item_ids=["a"],
        status="not_asked",
    )
    c, _ = compare(first, second, [q], {"q_1": {"a"}})
    assert [(a.question_id, a.status) for a in c.answered_by_opinion] == [("q_1", "partially_answered")]
    assert "Check that it answers" in c.answered_by_opinion[0].note


def test_model_rows_are_added_only_after_the_floor_and_never_duplicate_a_topic() -> None:
    first = ctx([fx("a", "doc_a", "medication", "Metformin 500 mg twice daily")])
    second = ctx([fx("b", "doc_b", "medication", "Metformin 1000 mg twice daily")])
    floor, _ = compare(first, second)
    from app.schemas.comparison import ComparisonRow

    model = floor.model_copy(
        update={
            "rows": [
                floor.rows[0].model_copy(update={"id": "cmp_9"}),
                ComparisonRow(
                    id="cmp_1",
                    topic="Follow-up plan",
                    opinion_a="x",
                    opinion_b="y",
                    evidence_a=["ev_a"],
                    evidence_b=["ev_b"],
                    relationship="unresolved",
                    item_ids=["a"],
                ),
            ]
        }
    )
    merged = merge_model_rows(floor, model)
    assert [r.topic for r in merged.rows] == ["Metformin", "Follow-up plan"]
    assert [r.id for r in merged.rows] == ["cmp_1", "cmp_2"]


# ══ the whole run ═════════════════════════════════════════════════════════════════════════════════════
def facts_b() -> str:
    def fact(category: str, text: str, snippet: str, **extra: Any) -> dict[str, Any]:
        return {
            "category": category,
            "text": text,
            "confidence": "high",
            "page": 1,
            "snippet": snippet,
            **extra,
        }

    return json.dumps(
        {
            "facts": [
                fact("medication", "Metformin", "Metformin 1000 mg twice daily", value="1000", unit="mg"),
                fact(
                    "lab_result",
                    "HbA1c",
                    "HbA1c was 7.1 % on 12 March 2026",
                    value="7.1",
                    unit="%",
                    date="12 March 2026",
                ),
                fact("recommendation", "review kidney function", "Recommendation: review kidney function"),
            ]
        }
    )


async def finished_pair() -> tuple[Any, Any]:
    first = await make_rig()
    assert (await drive(first))["finish"] == "complete"
    registry = SpecialtyRegistry.from_file()
    second = await second_opinion_rig(
        first,
        responders={"FactsModelOutput": lambda request: facts_b()} | specialist_responder(facts_b(), DOC_B8),
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        policy=relaxed_reading_policy(),
    )
    return first, second


async def test_the_second_run_reads_only_its_own_document_and_produces_the_comparison() -> None:
    first, second = await finished_pair()
    result = await drive(second)
    assert result["comparison"] == "ok" and result["finish"] == "complete"
    art = await second.store.get_artifact(second.run_id, "comparison")
    assert art is not None
    c = Comparison.model_validate(art.payload)
    by = rows_by_topic(c)
    assert by["Metformin"].relationship == "changed" and by["HbA1c"].relationship == "differs"
    assert (
        by["Increased thirst"].relationship == "unresolved"
        and by["Recommended next steps"].relationship == "new_info"
    )
    ctx_b = await second.store.get_artifact(second.run_id, "case_context")
    assert ctx_b is not None and {f["doc_id"] for f in ctx_b.payload["facts"]} == {
        "55555555-5555-4555-8555-555555555555"
    }
    first_ctx = await first.store.get_artifact(first.run_id, "case_context")
    assert first_ctx is not None and "55555555" not in json.dumps(
        first_ctx.payload
    )  # the first run never saw it


async def test_the_second_run_can_use_a_different_specialist_set_than_the_first() -> None:
    first, second = await finished_pair()
    await drive(second)
    a = {x.key for x in await first.store.list_artifacts(first.run_id, "specialist")}
    b = {x.key for x in await second.store.list_artifacts(second.run_id, "specialist")}
    assert a == {"general_medicine", "medication_safety"}  # the first rig enabled just two
    assert b and b != a and len(b) > len(a)  # the second run's own case selected from the whole registry
    assert (
        await second.store.get_artifact(second.run_id, "comparison")
    ) is not None  # and the comparison is unaffected


async def test_the_comparison_exists_even_when_no_perspective_can_run_and_the_run_is_partial_not_failed() -> (
    None
):
    first = await make_rig()
    await drive(first)
    second = await second_opinion_rig(
        first, responders={"FactsModelOutput": lambda request: facts_b()}, enabled=()
    )  # nothing enabled: routing finds nobody
    result = await drive(second)
    assert result["routing"] in {"failed", "unavailable"} and result["specialist_collect"] != "ok"
    assert result["comparison"] == "ok" and result["finish"] == "partial"  # honest: no perspective took part
    assert (await second.store.get_artifact(second.run_id, "comparison")) is not None


async def test_the_second_run_asks_a_model_only_through_the_gateway_with_structured_text() -> None:
    _, second = await finished_pair()
    await drive(second)
    asked = [r for r in second.provider.requests if r.schema_name == "ComparisonModelOutput"]
    assert asked  # (a re-ask after an invalid answer is another request through the same gateway)
    text = "\n".join(m.content for m in asked[0].messages)
    assert "ev_f_33333333_1" in text and "ev_f_55555555_1" in text and "%PDF" not in text


async def test_a_second_opinion_without_a_baseline_fails_honestly() -> None:
    first = await make_rig()
    second = await second_opinion_rig(
        first, baseline=False, responders={"FactsModelOutput": lambda request: facts_b()}
    )
    result = await drive(second)
    assert result["comparison"] == "failed" and result["finish"] == "failed"
    assert (await second.store.get_artifact(second.run_id, "comparison")) is None


async def test_a_valid_model_row_is_added_after_the_floor_and_unknown_ids_are_dropped() -> None:
    first = await make_rig()
    await drive(first)
    good = {
        "topic": "Kidney checks",
        "opinion_a": "Nothing is recorded.",
        "opinion_b": "A review is recorded.",
        "evidence_a": [],
        "evidence_b": ["ev_f_55555555_3"],
        "relationship": "new_info",
        "item_ids": ["f_55555555_3"],
    }
    bad = {**good, "topic": "Invented", "evidence_b": ["ev_not_real"]}
    reply = json.dumps({"rows": [good, bad], "next_questions": []})
    second = await second_opinion_rig(
        first,
        responders={
            "FactsModelOutput": lambda request: facts_b(),
            "ComparisonModelOutput": lambda request: reply,
        },
    )
    await drive(second)
    art = await second.store.get_artifact(second.run_id, "comparison")
    assert art is not None
    topics = [r["topic"] for r in art.payload["rows"]]
    assert "Kidney checks" in topics and "Invented" not in topics
    stage = await second.store.get_artifact(second.run_id, "stage", "comparison")
    assert stage is not None and stage.payload["counts"]["model_unknown_id"] == 1


async def test_a_model_row_claiming_a_winner_is_dropped() -> None:
    first = await make_rig()
    await drive(first)
    row = {
        "topic": "Dose",
        "opinion_a": "The first doctor is wrong about this.",
        "opinion_b": "Fine.",
        "evidence_a": ["ev_f_33333333_1"],
        "evidence_b": ["ev_f_55555555_1"],
        "relationship": "differs",
        "item_ids": ["f_33333333_1"],
    }
    reply = json.dumps({"rows": [row], "next_questions": []})
    second = await second_opinion_rig(
        first,
        responders={
            "FactsModelOutput": lambda request: facts_b(),
            "ComparisonModelOutput": lambda request: reply,
        },
    )
    await drive(second)
    art = await second.store.get_artifact(second.run_id, "comparison")
    assert art is not None and "wrong" not in json.dumps(art.payload)
    stage = await second.store.get_artifact(second.run_id, "stage", "comparison")
    assert stage is not None and stage.payload["counts"]["model_unsafe_text"] == 1
