"""Golden regression: the fictional motorcycle-accident / right-index-finger packet, through the REAL pipeline.

Offline and scripted (see tests/golden_fracture.py): these tests check what Agent Jenny does with the records, not whether
the scripted model's words are medically right. A pass here is NOT clinical validation."""

import re

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration.journey_questions import MAX_TOTAL, MAX_TOTAL_HARD, MIN_TOTAL
from app.orchestration.results import RunResults
from tests.golden_fracture import golden_case
from tests.journey_support import pdf_text, run_case, section, texts
from tests.orch_support import Rig

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


async def golden() -> tuple[Rig, RunResults]:
    return await run_case(golden_case())


# ── clinical interpretation and evidence ─────────────────────────────────────────────────────────────────────
async def test_the_fracture_finding_and_symptoms_are_found_and_stated_once() -> None:
    _, results = await golden()
    summary = " ".join(texts(results, 1)).lower()
    assert "displaced, angulated fracture of the middle phalanx of the right index finger" in summary
    assert "right index-finger fracture" in summary
    for word in ("pain", "swelling", "bending"):
        assert len(re.findall(word, summary)) == 1, f"{word!r} is stated more than once in the summary"


async def test_uncertainty_is_explicit_when_the_original_xray_and_the_treatment_plan_are_missing() -> None:
    _, results = await golden()
    missing = " ".join(texts(results, 5)).lower()
    assert "original x-ray" in missing and "treatment and follow-up plan" in missing
    assert "cannot be reliably established" in " ".join(texts(results, 2)).lower()


async def test_nothing_is_invented_no_medicine_dose_healing_percentage_or_forecast() -> None:
    _, results = await golden()
    whole = pdf_text(results).lower()
    assert not re.search(r"\b\d+\s?(mg|ml|mcg)\b", whole), "a dose appeared that no record states"
    assert not re.search(r"\b\d+\s?%\s*(healed|healing|recovery)", whole)
    assert not re.search(r"\b(will|should) (heal|recover) (fully|completely|in \d+)", whole)
    assert "has healed" not in whole and "is healing well" not in whole
    assert not re.search(
        r"\b(surgery|operation|cast|splint|k-wire|pinning)\b", " ".join(texts(results, 6)).lower()
    )


async def test_a_normal_unrelated_blood_count_is_not_explained_or_turned_into_a_question() -> None:
    _, results = await golden()
    whole = pdf_text(results).lower()
    for unrelated in ("haemoglobin", "white blood cell", "creatinine", "glucose", "platelet"):
        assert unrelated not in whole, f"{unrelated} is irrelevant to the finger and must not be explained"
    assert "not explained here" in " ".join(texts(results, 4)).lower()  # said once, plainly, not hidden


async def test_generic_missing_history_is_not_a_warning_or_a_question() -> None:
    _, results = await golden()
    assert "dates for" not in pdf_text(results).lower()
    assert len(texts(results, 5)) <= 3


# ── medication ───────────────────────────────────────────────────────────────────────────────────────────────
async def test_without_the_prescription_the_medicines_cannot_be_assessed_and_none_are_guessed() -> None:
    _, results = await golden()
    med = " ".join(texts(results, 3)).lower()
    assert "prescribed medicines" in med and "cannot be identified" in med
    assert "cannot be assessed" in med
    assert "no medicine was prescribed" not in pdf_text(results).lower()
    assert "none were prescribed" not in pdf_text(results).lower()
    assert not [i for i in section(results, 3) if (i.meta or {}).get("medicine")]


# ── doctor questions ─────────────────────────────────────────────────────────────────────────────────────────
async def test_three_to_five_distinct_questions_in_total() -> None:
    _, results = await golden()
    n = len(results.questions)
    assert MIN_TOTAL <= n <= MAX_TOTAL <= MAX_TOTAL_HARD, n
    audiences = {q.audience for q in results.questions}
    assert audiences == {"current_doctor", "second_opinion_doctor"}


async def test_the_treating_doctor_question_connects_chronology_symptoms_finding_and_the_decision_wanted() -> (
    None
):
    _, results = await golden()
    first = next(q for q in results.questions if q.audience == "current_doctor").text
    low = first.lower()
    assert "two weeks" in low and "motorcycle accident" in low  # what happened, and when
    assert "painful" in low and "swollen" in low and "bend" in low  # how I am now
    assert "displaced, angulated fracture" in low  # the specific finding
    assert re.search(r"compare it with the original x-ray", low)  # the decision wanted
    assert "follow-up plan" in low
    assert first.count("?") == 1 and first.rstrip().endswith("?")


async def test_no_question_repeats_a_symptom_and_none_is_a_generic_availability_question() -> None:
    _, results = await golden()
    for q in results.questions:
        low = q.text.lower()
        for word in ("pain", "swelling"):
            assert len(re.findall(rf"\b{word}\b", low)) <= 1, (word, q.text)
        assert "is this available" not in low
        assert "what does this image show" not in low
        assert "could you review my records" not in low
        assert "database" not in low and "extracted" not in low


async def test_the_medicine_question_asks_to_confirm_the_prescription_it_does_not_guess_names() -> None:
    _, results = await golden()
    med = next(
        q.text for q in results.questions if "prescribed" in q.text.lower() and q.audience == "current_doctor"
    )
    assert "names and doses are not in my records" in med
    assert "side effects" in med and "interactions" in med


# ── second opinion ───────────────────────────────────────────────────────────────────────────────────────────
async def test_the_second_opinion_view_has_a_neutral_summary_then_an_independent_assessment_request() -> None:
    _, results = await golden()
    items = section(results, 10)
    brief = next(i for i in items if (i.meta or {}).get("role") == "second_opinion_brief")
    low = brief.text.lower()
    assert "presenting problem" in low and "right index-finger fracture" in low
    assert "do not establish what treatment was given" in low  # the prior plan is missing, and said so
    assert "medicines were prescribed according to the patient" in low and "not identified" in low
    ask = next(q.text for q in results.questions if q.audience == "second_opinion_doctor").lower()
    assert "independently assess" in ask and "alternative" in ask
    assert not re.search(r"\b(wrong|mistake|error|negligen)", ask + low)
    assert "the records i have do not show what treatment was given" in ask


async def test_the_second_opinion_questions_are_not_a_rewording_of_the_treating_doctors() -> None:
    _, results = await golden()
    current = {q.text for q in results.questions if q.audience == "current_doctor"}
    second = [q.text for q in results.questions if q.audience == "second_opinion_doctor"]
    assert second and not (set(second) & current)
    assert all("independently" in t.lower() for t in second)


# ── specialists ──────────────────────────────────────────────────────────────────────────────────────────────
async def test_all_51_specialists_are_requested_and_counted_only_when_they_really_completed() -> None:
    _, results = await golden()
    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    spec = next(i for i in section(results, 7) if i.id == "spec_counts")
    assert spec.meta and spec.meta["asked"] == "51" and spec.meta["completed"] == "51"


async def test_a_specialist_that_never_validates_is_not_counted_as_completed() -> None:
    case = golden_case()
    case.failing = {"anesthesiology"}
    _, results = await run_case(case)
    spec = next(i for i in section(results, 7) if i.id == "spec_counts")
    assert spec.meta and spec.meta["asked"] == "51" and spec.meta["completed"] == "50"
    assert "Anesthesiology" in " ".join(texts(results, 7))
    assert "51 of 51" not in pdf_text(results)
