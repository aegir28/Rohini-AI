"""Report readability fixes that must not change what the records say: one conflict is stated once with both values,
words are never cut in the middle, a blank date is no date, a question never quotes a sentence as a thing 'not found',
and a result with no date of its own shows the sample date its own document states."""

import json

import pytest

from app.orchestration import questions
from app.orchestration.conflict_text import clip, doses, restates
from app.orchestration.contracts import ModelQuestion
from app.orchestration.journey import is_sentence_like
from app.orchestration.journey_models import JourneyQuestion
from app.schemas.synthesis import Synthesis, SynthesisReviewer
from tests.docs_support import make_pdf
from tests.orch_support import Rig, drive, make_rig

pytestmark = pytest.mark.anyio

METFORMIN = "The records disagree on the dose of the same medicine (metformin). The records say: dose: 500 mg and 1000 mg."


def test_doses_are_read_in_one_spelling() -> None:
    assert doses("Metformin 500 mg then 1000mg, and 0.50 g") == {"500 mg", "1000 mg", "0.5 g"}


def test_a_restated_conflict_is_a_repeat_but_a_new_dose_or_medicine_is_not() -> None:
    shown = [METFORMIN]
    names = ["Metformin", "Atorvastatin"]
    assert restates(
        "Metformin 500 mg twice daily versus 1000 mg twice daily; neither is chosen", shown, names
    )
    assert not restates("Metformin is listed at 500 mg and 850 mg", shown, names)
    assert not restates("Atorvastatin 20 mg versus 40 mg", shown, names)
    assert not restates("Metformin 500 mg and Atorvastatin 20 mg", shown, names)
    assert not restates("The dose differs between the lists", shown, names)  # no dose stated: never dropped
    assert not restates("Metformin 500 mg versus 1000 mg", [], names)


def test_clip_never_cuts_a_word() -> None:
    text = "The record does not identify which is current for the patient at this time"
    out = clip(text, 40)
    assert len(out) <= 40 and out.endswith("…")
    assert text.startswith(out[:-1].rstrip())
    assert out[:-1].split()[-1] in text.split()
    assert clip("short text", 40) == "short text"


@pytest.mark.parametrize(
    "text",
    [
        "no stress test, heart imaging, or heart-function result is documented",
        "kidney results are included, but no procedure-specific plan is documented",
        "No knee imaging is recorded",
        "the records do not state the intended purpose of several medicines",
        "The pantoprazole dose is not listed",
    ],
)
def test_a_statement_is_not_the_name_of_something_to_look_for(text: str) -> None:
    assert is_sentence_like(text)


@pytest.mark.parametrize("name", ["urine albumin result", "ECG", "eye and foot screening results"])
def test_the_name_of_a_test_is_not_a_statement(name: str) -> None:
    assert not is_sentence_like(name)


def _synthesis() -> Synthesis:
    return Synthesis(
        id="syn_test",
        reviewer=SynthesisReviewer(label="AI reviewer (not a doctor)", tier=2, escalated=False),
        items=[],
        rubric=[],
    )


def test_a_disagreement_question_that_repeats_an_asked_conflict_is_not_asked_again() -> None:
    asked = f"{METFORMIN} Which one is correct for me?"
    floor = ModelQuestion(
        audience="current_doctor",
        priority=1,
        category="disagreement",
        text="My records or the reviews of them differ: metformin 500 mg twice daily versus 1000 mg twice daily. "
        "Could you explain why, and what would help settle it?",
        trigger_kind="disagreement",
        linked_item_ids=["s1"],
    )
    out = questions.combine([_journey_question(asked)], [floor], _synthesis(), "abcdefgh12", ["Metformin"])
    assert [q.text for q in out] == [asked]


def _journey_question(text: str) -> JourneyQuestion:
    return JourneyQuestion(
        audience="current_doctor", priority=1, category="differing_records", text=text, linked_item_ids=["s1"]
    )


PAGE = (
    "Sample collected 12 March 2026\n"
    "HbA1c 8.2 %\n"
    "Metformin 500 mg twice daily\n"
    "Increased thirst for three months."
)


def _facts() -> str:
    def fact(category: str, text: str, snippet: str, **extra: object) -> dict[str, object]:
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
                fact("medication", "Metformin", "Metformin 500 mg twice daily", value="500", unit="mg"),
                fact("lab_result", "HbA1c", "HbA1c 8.2 %", value="8.2", unit="%", date=""),
                fact("symptom", "Increased thirst", "Increased thirst for three months"),
                fact(
                    "encounter",
                    "Sample collected",
                    "Sample collected 12 March 2026",
                    value="12 March 2026",
                    date="12 March 2026",
                ),
            ]
        }
    )


async def _report_text(rig: Rig) -> str:
    report = await rig.service.final_report(rig.run_id)
    assert report is not None
    return " ".join(i.text for s in report.sections for i in s.items)


async def test_a_blank_date_is_missing_not_unreadable_and_the_document_sample_date_is_shown() -> None:
    rig = await make_rig(pdf=make_pdf([PAGE]), responders={"FactsModelOutput": lambda _: _facts()})
    await drive(rig)
    text = await _report_text(rig)
    assert "could not be read without guessing" not in text
    assert "None" not in text
    report = await rig.service.final_report(rig.run_id)
    assert report is not None
    dated = [
        i for s in report.sections for i in s.items if "HbA1c" in json.dumps(i.model_dump(), default=str)
    ]
    shown = "12 March 2026 (the sample date written in the same document)"
    assert any(shown in json.dumps(i.model_dump(), default=str) for i in dated)


async def test_the_question_list_is_asked_for_with_room_to_finish_and_the_medicine_review_fits_every_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live finding: both calls ended with `finish=length` (cut-off JSON, then schema_validation_failed)."""
    import yaml

    from app.agents.registry import SpecialtyRegistry
    from app.orchestration.service import QUESTIONS_MAX_OUTPUT_TOKENS

    # The question model is a top-up now, asked only when the case's own questions are fewer than the minimum; force
    # it here, because what is pinned is the room it is given when it IS asked.
    monkeypatch.setattr("app.orchestration.service.MIN_QUESTIONS", 99)
    rig = await make_rig()
    await drive(rig)
    asked = [r for r in rig.provider.requests if r.schema_name == "QuestionsModelOutput"]
    assert asked and all(r.max_output_tokens >= QUESTIONS_MAX_OUTPUT_TOKENS >= 3000 for r in asked)

    spec = next(s for s in SpecialtyRegistry.from_file().specs() if s.id == "medication_safety")
    models = yaml.safe_load(
        (__import__("pathlib").Path(__file__).parents[3] / "registry" / "models.yaml").read_text()
    )
    assert spec.max_output_tokens >= 8192
    assert all(m["max_output_tokens"] >= spec.max_output_tokens for m in models["models"].values())
