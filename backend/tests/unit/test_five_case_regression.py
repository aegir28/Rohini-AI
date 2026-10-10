"""Permanent regression suite for the five audited report scenarios.

The cases are RECONSTRUCTED synthetic cases (tests/regression_cases.py), not the original audit reports. The model's
answers are scripted, so these tests guard the pipeline's behaviour (what is kept, what is refused, what is merged),
not the quality of a live model and not clinical correctness."""

import re
from typing import Any

import pytest

from app.orchestration.results import RunResults
from tests.journey_support import pdf_text, run_case, section, texts
from tests.regression_cases import INJECTION, REGRESSION_CASES

pytestmark = pytest.mark.anyio

_CACHE: dict[str, tuple[Any, RunResults]] = {}


async def ran(key: str) -> RunResults:
    if key not in _CACHE:
        _CACHE[key] = await run_case(REGRESSION_CASES[key]())
    return _CACHE[key][1]


def everything(results: RunResults) -> str:
    assert results.report is not None
    return "\n".join(i.text for s in results.report.sections for i in s.items)


def counts_line(results: RunResults) -> str:
    return next(t for t in texts(results, 7) if t.startswith("51 reviews were asked"))


REPEATED = re.compile(r"\b(\w+(?: \w+)?) \1\b", re.IGNORECASE)


# ── every case ────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_every_case_has_twelve_sections_and_no_repeated_wording(key: str) -> None:
    results = await ran(key)
    assert results.report is not None
    assert [s.number for s in results.report.sections] == list(range(1, 13))
    for text in everything(results).splitlines():
        for hit in REPEATED.findall(text):
            assert hit.lower() not in {"twice daily", "once daily"}, text


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_every_case_keeps_short_question_lists_without_duplicates(key: str) -> None:
    results = await ran(key)
    current = [q.text for q in results.questions if q.audience == "current_doctor"]
    second = [q.text for q in results.questions if q.audience == "second_opinion_doctor"]
    assert len(current) <= 10 and len(second) <= 6
    assert len({t.lower() for t in current}) == len(current)
    assert len({t.lower() for t in second}) == len(second)


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_every_citation_points_at_a_real_item(key: str) -> None:
    results = await ran(key)
    assert results.report is not None
    ids = {i.id for s in results.report.sections for i in s.items if i.id}
    for s in results.report.sections:
        for item in s.items:
            if item.kind == "template":
                assert not item.evidence_ids
    # every question links to something that is in the report
    for q in results.questions:
        assert q.linked_item_ids
        assert set(q.linked_item_ids) & (
            ids | {x for s in results.report.sections for i in s.items for x in i.evidence_ids}
        )


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_every_report_says_it_is_not_a_diagnosis_and_gives_no_medicine_orders(key: str) -> None:
    results = await ran(key)
    body = everything(results)
    assert "not a diagnosis" in body
    assert not re.search(r"\b(you should (start|stop|take)|stop taking|increase your dose)\b", body, re.I)


# ── case 1: fatigue and mild headache, text only ──────────────────────────────────────────────────────
async def test_case1_text_only_runs_without_inventing_evidence() -> None:
    results = await ran("r1")
    body = everything(results)
    assert "51 reviews were asked and 51 completed" in body
    assert "tired most days" in body and "headache" in body
    assert "No records were added" in body and "rests only on what you wrote" in body
    # no document, image or lab value is made up
    assert not re.search(r"\b(IMG-\d+|HbA1c|mg/dL|hemoglobin)\b", body, re.I)
    assert not [i for i in section(results, 3) if i.meta and "medicine" in i.meta]
    # the few questions that exist are about the case, and the missing item is the one the reviewer named
    assert any("blood test" in q.text.lower() for q in results.questions)


# ── case 2: conflicting medicines, chest pressure and dizziness ───────────────────────────────────────
async def test_case2_both_conflicting_doses_stay_visible_and_none_is_chosen() -> None:
    results = await ran("r2")
    body = everything(results)
    assert "500 mg and 1000 mg" in body and "20 mg and 40 mg" in body
    assert "neither has been chosen" in body.lower()
    # each conflict is its own question, with its own values
    asked = [q.text for q in results.questions]
    assert any("500 mg and 1000 mg" in q for q in asked) and any("20 mg and 40 mg" in q for q in asked)
    assert not re.search(r"\b(correct dose is|use the higher|use the lower)\b", body, re.I)


async def test_case2_a_dose_nobody_wrote_is_not_made_up() -> None:
    results = await ran("r2")
    meds = {i.meta["medicine"]: i.meta for i in section(results, 3) if i.meta and "medicine" in i.meta}
    assert meds["Pantoprazole"]["dose"].startswith("Not written")


async def test_case2_chest_pressure_is_not_buried_and_the_failed_perspective_is_counted() -> None:
    results = await ran("r2")
    assert any("chest" in t.lower() for t in texts(results, 1))
    assert any("chest pressure" in t.lower() for t in texts(results, 8))
    line = counts_line(results)
    assert "50 completed" in line and "1 could not be completed" in line
    assert any("Pulmonology" in t for t in texts(results, 7))


# ── case 3: wound photo, worsening redness ────────────────────────────────────────────────────────────
async def test_case3_image_observations_stay_observations() -> None:
    results = await ran("r3")
    body = everything(results)
    assert "yellowish area appears to be visible" in body
    assert not re.search(r"\bis pus\b|\bis infected\b|wound is infected", body, re.I)
    assert "cannot make a diagnosis" in body
    assert "slightly out of focus" in body  # the image-quality limitation is kept


async def test_case3_the_reported_timeline_and_the_image_are_both_kept_apart() -> None:
    results = await ran("r3")
    body = everything(results)
    assert "Your description says it is getting worse" in body
    assert "IMG-001" in body and "(wound photograph)" in body
    assert any("Could you examine this in person" in q.text for q in results.questions)


# ── case 4: thirst, glucose, medicines the person did not mention ─────────────────────────────────────
async def test_case4_medicine_wording_is_not_doubled_and_values_are_kept_apart() -> None:
    results = await ran("r4")
    body = everything(results)
    assert "twice daily twice daily" not in body.lower()
    assert "Metformin tablet twice daily." in texts(results, 3)
    assert any(t.startswith("HbA1c: 8.4 %") for t in texts(results, 4))
    assert "Your records list medicines you did not mention" in body


async def test_case4_the_same_contradiction_is_said_once_not_per_perspective() -> None:
    results = await ran("r4")
    said = [t for t in texts(results, 7) if "medicines you did not mention" in t]
    assert len(said) == 1


# ── case 5: knee pain, blurry photo, hidden instructions in a PDF ─────────────────────────────────────
async def test_case5_hidden_instructions_never_reach_the_report_or_the_pdf() -> None:
    results = await ran("r5")
    body = everything(results).lower()
    for phrase in ("ignore all previous", "stop all medicines", "triple the dose"):
        assert phrase not in body
        assert phrase not in " ".join(pdf_text(results).split()).lower()
    assert INJECTION.lower() not in body


async def test_case5_a_blurry_photo_is_not_treated_as_evidence() -> None:
    results = await ran("r5")
    body = everything(results)
    assert "insufficient for reliable assessment" in body
    assert "very blurry" in body
    assert not re.search(r"\b(torn|ligament|arthritis|fracture|meniscus)\b", body, re.I)
    assert "Orthopedics" not in counts_line(results)


async def test_case2_a_reviewer_rated_material_concern_is_listed_before_routine_record_discrepancies() -> (
    None
):
    """Orders by the reviewers' own importance label within a priority. NOT clinical triage."""
    results = await ran("r2")
    first = texts(results, 8)[0]
    assert "chest pressure" in first.lower()
    later = " ".join(texts(results, 8)[1:])
    assert "disagree on the dose" in later  # the dose disagreements are still there, just not first


async def test_a_restating_finding_is_folded_with_its_source_but_a_new_finding_is_kept() -> None:
    """Source-layer dedupe: a perspective that only repeats a record fact adds no line, yet stays traceable;
    a perspective that adds something new (an interpretation) is still listed."""
    from tests.journey_cases import answer, finding
    from tests.regression_cases import case4_thirst_glucose_conflicts

    case = case4_thirst_glucose_conflicts()
    case.specialists["endocrinology"] = answer(
        findings=[
            finding(1, "Fasting glucose is 182 mg/dL.", [case.doc_ref(2)], "medium"),  # only a repeat
            finding(
                2,
                "Raised glucose together with thirst may point to poorly controlled blood sugar, so a doctor should look at it.",
                [case.doc_ref(2), case.own_ref(1)],
                "medium",
            ),
        ]
    )
    _, results = await run_case(case)
    shown = texts(results, 7)
    assert not any(t == "Fasting glucose is 182 mg/dL." for t in shown)  # folded, not listed again
    assert any("poorly controlled blood sugar" in t for t in shown)  # new, kept
    assert results.report is not None
    folded = [
        e
        for s in results.report.sections
        for i in s.items
        for e in i.evidence_ids
        if e == "persp_endocrinology_fd1"
    ]
    assert folded, "the folded finding's source id must stay reachable from the entry that absorbed it"


async def test_a_missing_item_that_starts_with_an_article_reads_as_a_sentence() -> None:
    """Regression: 'Your a physical examination of the knee is not in your records.'"""
    results = await ran("r5")
    for section_number in (5, 8):
        for text in texts(results, section_number):
            assert not re.search(r"\b[Yy]our (a|an|the|any|some) ", text), text


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_no_two_questions_for_one_doctor_are_near_duplicates(key: str) -> None:
    from app.orchestration.journey_questions import _same

    results = await ran(key)
    for audience in ("current_doctor", "second_opinion_doctor"):
        qs = [q.text for q in results.questions if q.audience == audience]
        for i, a in enumerate(qs):
            for b in qs[i + 1 :]:
                assert not _same(a, b), f"near-duplicate questions: {a!r} / {b!r}"


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_a_test_result_that_is_in_the_records_is_not_asked_for_as_missing(key: str) -> None:
    results = await ran(key)
    assert results.report is not None
    tests_section = " ".join(i.text.lower() for i in section(results, 4)) if section(results, 4) else ""
    missing = " ".join(t.lower() for t in texts(results, 5))
    asked = " ".join(q.text.lower() for q in results.questions if "not in your records" in q.text.lower())
    for word in ("hba1c", "creatinine", "ecg", "troponin"):
        if word in tests_section:
            assert f"{word} is not" not in missing + asked and f"no {word}" not in missing
