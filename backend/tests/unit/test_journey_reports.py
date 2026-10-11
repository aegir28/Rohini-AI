"""The patient-journey report, end to end, on fictional cases.

Each case runs the REAL pipeline offline (document text, extraction, structuring, all 51 specialists, verification,
cross-review, synthesis, questions, report, trace, PDF) with a scripted provider (tests/journey_support.py). The
checks are the product requirements: medicines, tests, treatment and symptoms are reviewed; what is missing is said
and explained; nothing is invented; every statement traces to a page; uncertainty and failed perspectives are shown;
the questions are specific to the case; the wording is readable and safe."""

import re
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.report import report_safety
from app.orchestration.results import RunResults, trace_sources
from app.orchestration.trace import Tracer, enforce
from app.safety.output_lint import lint_text
from tests import journey_cases as jc
from tests.journey_support import Case, pdf_text, run_case, section, texts

pytestmark = pytest.mark.anyio

CASES = {
    "diabetes": jc.diabetes_case,
    "chronic": jc.chronic_case,
    "medication_heavy": jc.medication_heavy_case,
    "symptom_heavy": jc.symptom_heavy_case,
    "missing_tests": jc.missing_test_case,
    "insufficient": jc.insufficient_case,
    "conflicting": jc.disagreement_case,
}
_CACHE: dict[str, tuple[Any, RunResults]] = {}
N_SPECIALISTS = len(SpecialtyRegistry.from_file().enabled_ids())


async def ran(name: str) -> tuple[Any, RunResults]:
    if name not in _CACHE:
        _CACHE[name] = await run_case(CASES[name]())
    return _CACHE[name]


def cards(results: RunResults, number: int) -> dict[str, dict[str, str]]:
    return {
        (i.meta or {}).get("medicine") or (i.meta or {}).get("test") or i.text: (i.meta or {})
        for i in section(results, number)
    }


def medicines(results: RunResults) -> dict[str, dict[str, str]]:
    return {i.meta["medicine"]: i.meta for i in section(results, 3) if i.meta and "medicine" in i.meta}


def gaps(results: RunResults) -> list[dict[str, str]]:
    return [i.meta for i in section(results, 5) if i.meta and "question" in i.meta]


# ══ what every report must satisfy, whatever the case ═════════════════════════════════════════════════
@pytest.mark.parametrize("name", CASES)
async def test_every_case_yields_the_twelve_sections_in_order(name: str) -> None:
    _, results = await ran(name)
    assert results.report is not None
    assert [s.number for s in results.report.sections] == list(range(1, 13))
    assert all(s.items for s in results.report.sections), "an empty section carries its fixed honest note"


@pytest.mark.parametrize("name", CASES)
async def test_all_51_specialists_ran_independently_and_are_counted(name: str) -> None:
    rig, results = await ran(name)
    stored = [
        key
        for (rid, kind, key), _ in rig.store.artifacts.items()
        if rid == rig.run_id and kind == "specialist"
    ]
    assert len(stored) == len(set(stored)) == N_SPECIALISTS == 51
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert counts is not None and counts["asked"] == "51"
    parts = (
        "material_concern",
        "discussion_point",
        "needs_information",
        "no_material_concern",
        "unable_to_complete",
    )
    assert sum(int(counts.get(k, 0)) for k in parts) == 51, "every perspective is in exactly one outcome"


@pytest.mark.parametrize("name", CASES)
async def test_every_statement_traces_to_a_verified_page_and_nothing_is_removed(name: str) -> None:
    _, results = await ran(name)
    assert results.report is not None
    _, removed = enforce(results.report, Tracer(trace_sources(results)))
    assert removed == {}, "the traceability gate has nothing left to remove from the shipped report"
    tracer = Tracer(trace_sources(results))
    for s in results.report.sections:
        for item in s.items:
            if item.kind == "template" or item.id is None:
                continue
            if item.kind == "patient_fact":
                assert tracer.problem(item.id, "patient_fact") is None, item.id


@pytest.mark.parametrize("name", CASES)
async def test_the_report_is_safe_readable_and_ready(name: str) -> None:
    _, results = await ran(name)
    assert results.report is not None
    assert report_safety(results.report) == []
    assert results.report.review_status == "ready" and not results.report.review_reasons
    policy = OrchestrationPolicy.from_file().reading
    assert (policy.max_grade, policy.max_section_grade) == (8.0, 10.0), "the reading limits are not changed"
    text = pdf_text(results)
    assert not lint_text(" ".join(text.split()), "interpretation")
    for phrase in ("you should stop", "you must start", "stop taking", "start taking", "doctor is wrong"):
        assert phrase not in text.lower()


@pytest.mark.parametrize("name", CASES)
async def test_the_pdf_carries_every_part_of_the_required_structure(name: str) -> None:
    _, results = await ran(name)
    text = " ".join(pdf_text(results).split())
    for heading in (
        "Your case summary",
        "What your records actually show",
        "Your medicines: what the records say",
        "Tests already in your records",
        "What is missing, and why it matters",
        "Your symptoms and your current treatment",
        "What the specialist reviews found",
        "Important issues to talk about with a doctor",
        "Questions for your current doctor",
        "Questions for a second-opinion doctor",
        "Where this report comes from",
        "What cannot be determined, and safety",
    ):
        assert heading in text, heading
    assert "Do not start, stop or change any medicine" in text


@pytest.mark.parametrize("name", CASES)
async def test_every_missing_item_says_why_what_it_affects_and_what_to_ask(name: str) -> None:
    _, results = await ran(name)
    for g in gaps(results):
        assert g["why"] and g["decision"] and g["question"].endswith("?"), g
        assert g["raised_by"]


@pytest.mark.parametrize("name", CASES)
async def test_questions_are_real_questions_specific_to_the_case_and_never_instructions(name: str) -> None:
    _, results = await ran(name)
    case = CASES[name]()
    specifics = {
        w.lower()
        for f in [*case.doc_facts, *case.own_facts]
        for w in re.findall(r"[A-Za-z][A-Za-z0-9]{2,}", f["text"])
    } | {"records", "medicines", "results", "symptoms", "treatment", "tests"}
    for g in gaps(results):  # a missing item a perspective raised is as specific as a fact
        specifics |= set(re.findall(r"[a-z][a-z0-9]{2,}", g["item"].lower()))
    for audience in ("current_doctor", "second_opinion_doctor"):
        qs = [q for q in results.questions if q.audience == audience]
        assert qs, audience
        for q in qs:
            assert q.text.endswith("?") and q.linked_item_ids, q.text
            assert not lint_text(q.text, "interpretation"), q.text
            assert specifics & set(re.findall(r"[a-z][a-z0-9]{2,}", q.text.lower())), (
                f"generic question: {q.text}"
            )
        assert len({q.text for q in qs}) == len(qs), "no repeated question"


@pytest.mark.parametrize("name", CASES)
async def test_a_medicine_reason_is_shown_only_when_the_record_states_it(name: str) -> None:
    _, results = await ran(name)
    for med, meta in medicines(results).items():
        if meta["reason_documented"] == "yes":
            assert meta["reason"].lower() in meta["quote"].lower(), (
                f"{med}: reason is not in the record's own words"
            )
        else:
            assert meta["reason"] == "Not written in your records"
    case_text = " ".join(f["text"] for f in [*CASES[name]().doc_facts, *CASES[name]().own_facts]).lower()
    for med in medicines(results):
        assert med.lower() in case_text, f"{med} was never in the case"


# ══ case by case ════════════════════════════════════════════════════════════════════════════════════
async def test_diabetes_case_the_production_demo() -> None:
    _, results = await ran("diabetes")
    meds = medicines(results)
    assert set(meds) == {"Metformin", "Amlodipine", "Atorvastatin"}
    assert meds["Metformin"]["dose"] == "500 mg" and meds["Metformin"]["frequency"].lower() == "twice daily"
    assert all(m["reason_documented"] == "no" for m in meds.values())
    assert "did not mention" in meds["Amlodipine"]["note"], "a medicine only the records list is flagged"
    assert "Your own description" in " ".join(texts(results, 11))
    wanted = {g["item"] for g in gaps(results)}
    assert any("HbA1c" in w for w in wanted) and any("Kidney" in w for w in wanted)
    assert any("ECG" in w for w in wanted), "a perspective's missing item with its reason is kept"
    tests = {t["test"] for t in cards(results, 4).values() if "test" in t}
    assert "Hemoglobin" in tests
    relation = next(m for m in cards(results, 4).values() if m.get("test") == "Hemoglobin")["relation"]
    assert "general background" not in relation or "records do not say" in relation or "tired" in relation
    sym = " ".join(texts(results, 6))
    assert "cannot show whether your symptoms fit your treatment" in sym
    cannot = next(i.text for i in section(results, 12) if i.id == "unc_cannot")
    assert "cannot tell" in cannot
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert counts is not None and counts["unable_to_complete"] == "1" and counts["completed"] == "50"
    assert any("Pulmonology" in t and "could not be completed" in t for t in texts(results, 7)), (
        "a specialist that failed is named, never hidden"
    )
    text = " ".join(pdf_text(results).split())
    assert "Cardiology" in text and "Medication Safety" in text


async def test_chronic_case_documented_reasons_durations_and_results_are_used() -> None:
    _, results = await ran("chronic")
    meds = medicines(results)
    assert meds["Metformin"]["reason"] == "type 2 diabetes" and meds["Metformin"]["duration"] == "5 years"
    assert meds["Amlodipine"]["reason"] == "high blood pressure"
    assert "HbA1c: 8.2 %" in meds["Metformin"]["related_results"]
    tests = {m["test"]: m for m in cards(results, 4).values() if "test" in m}
    assert tests["HbA1c"]["marked"].endswith("high.") and "8.2" in tests["HbA1c"]["result"]
    assert "Creatinine" in tests
    wanted = " ".join(g["item"] for g in gaps(results))
    assert "Kidney" not in wanted, "a result that IS in the records is never listed as missing"
    assert "Liver" in wanted, "a statin without liver tests in the records is"
    issues = texts(results, 8)
    assert any("Diabetology" in " ".join((i.meta or {}).values()) for i in section(results, 8))
    assert any("HbA1c" in t for t in issues)
    assert not any(g["item"].startswith("The reason for using") for g in gaps(results)), (
        "no 'reason missing' gap when every reason is documented"
    )


async def test_medication_heavy_case_keeps_the_conflict_the_interaction_and_each_medicine() -> None:
    _, results = await ran("medication_heavy")
    meds = medicines(results)
    assert len(meds) == 6 and meds["Warfarin"]["dose"] == "5 mg"
    assert any("aspirin" in t.lower() and "disagree" in t.lower() for t in texts(results, 2)), (
        "two doses for the same medicine are both kept and flagged"
    )
    assert any(
        "Medication Safety" in (i.meta or {}).get("by", "") and "warfarin" in i.text.lower()
        for i in section(results, 7)
    )
    assert any("INR" in g["item"] for g in gaps(results)), "a warfarin review without a clotting test says so"
    high = [i.text for i in section(results, 8) if (i.meta or {}).get("priority") == "high"]
    assert any("aspirin" in t.lower() for t in high)
    asked = [q.text for q in results.questions]  # one deduplicated list across both audiences
    assert any("warfarin" in q.lower() for q in asked)
    assert any(q.audience == "second_opinion_doctor" for q in results.questions)
    assert not any(g["item"].lower().startswith("the dose") for g in gaps(results))


async def test_symptom_heavy_case_has_no_invented_treatment_comparison() -> None:
    _, results = await ran("symptom_heavy")
    assert medicines(results) == {}
    assert any("No medicine details were available" in t for t in texts(results, 3))
    sym = " ".join(texts(results, 6))
    assert "no treatment here to compare" in sym and "fit your treatment" not in sym.replace(
        "whether your symptoms fit", ""
    )
    summary = " ".join(texts(results, 1))
    assert "tiredness" in summary and "you stand up" in summary, "the person's own voice is turned into ours"
    assert any("Hemoglobin" in str(m.get("test")) and m.get("marked") for m in cards(results, 4).values())
    assert any("explain the symptoms" in q.text for q in results.questions if q.audience == "current_doctor")
    assert any("iron" in g["item"].lower() for g in gaps(results))


async def test_missing_tests_are_raised_only_when_the_case_supports_them() -> None:
    _, results = await ran("missing_tests")
    wanted = " ".join(g["item"] for g in gaps(results)).lower()
    assert "thyroid" in wanted and "cholesterol" in wanted and "liver" in wanted
    for unrelated in ("ecg", "kidney", "hba1c", "echocardiogram", "blood pressure"):
        assert unrelated not in wanted, f"{unrelated} has nothing to do with this case"
    thyroid = next(g for g in gaps(results) if "hyroid" in g["item"])
    assert "Levothyroxine" in thyroid["decision"] and thyroid["question"].endswith("?")


async def test_insufficient_data_is_stated_not_filled() -> None:
    _, results = await ran("insufficient")
    assert medicines(results) == {} and not [m for m in cards(results, 4).values() if "test" in m]
    assert "not enough" in " ".join(texts(results, 1))
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert (
        counts is not None
        and counts["needs_information"] == "51"
        and counts.get("no_material_concern", "0") == "0"
    ), "with nothing to look at, 'no concern' would be a false comfort"
    assert any(
        "No medical details could be read" in g["item"] or "readable" in g["item"].lower()
        for g in gaps(results)
    )
    assert any(q.audience == "current_doctor" and "records" in q.text for q in results.questions)
    assert any("limited" in t for t in texts(results, 12))


async def test_conflicting_records_and_reviews_are_both_kept_and_never_resolved() -> None:
    _, results = await ran("conflicting")
    assert any("disagree" in t for t in texts(results, 2))
    differ = [i for i in section(results, 7) if (i.meta or {}).get("outcome") == "disagreement"]
    assert len(differ) == 1, "two perspectives reporting one conflict make one entry"
    assert "Both views are kept" in differ[0].text and ".." not in differ[0].text
    high = [i.text for i in section(results, 8) if (i.meta or {}).get("priority") == "high"]
    assert any("potassium" in t.lower() for t in high)
    asked = [q.text for q in results.questions]
    assert any("Which one is correct" in q for q in asked)
    assert not any(re.search(r"\b(winner|better|worse)\b", t, re.I) for t in texts(results, 7))


def test_the_case_helpers_are_fictional_and_distinct() -> None:
    cases: list[Case] = [f() for f in CASES.values()]
    assert len({c.name for c in cases}) == len(cases) == 7
    assert all("@" not in c.own_text for c in cases)


async def test_an_unreadable_scan_with_a_readable_description_gives_a_limited_honest_report() -> None:
    from tests.journey_support import fact

    case = Case(
        name="scan_plus_description",
        pages=[""],  # a scan: no text layer, OCR is not available
        doc_facts=[],
        own_text="For two weeks I have had a dry cough and I would like a second opinion on what to ask.",
        own_facts=[fact("symptom", "dry cough", "I have had a dry cough")],
    )
    _, results = await run_case(case)
    assert results.report is not None
    text = " ".join(texts(results, 1) + texts(results, 12))
    assert "dry cough" in text and "could not be read" in " ".join(
        i.text for s in results.report.sections for i in s.items
    )
    assert medicines(results) == {}


async def test_every_kind_of_reviewer_item_renders_without_breaking_the_report() -> None:
    """A real reviewer returns items of every group (a missing item of its own wording, an uncertainty, a
    disagreement, an agreement, ...); each must become a well-formed entry, never a crash (a live run once did)."""
    case = jc.chronic_case()
    parent = ["cl_diabetology_fd1"]
    groups = ("fact", "interpretation", "clarification", "medication", "disagreement", "agreement", "missing")
    case.review_items = [
        {
            "text": f"A reviewer's own wording about the {g} group, which matches nothing else here.",
            "kind": "interpretation",
            "group": g,
            "confidence": "moderate",
            "derived_from": parent,
        }
        for g in groups
    ] + [
        {
            "text": "Eye examination results are not in the records.",
            "kind": "interpretation",
            "group": "missing",
            "confidence": "moderate",
            "derived_from": parent,
        }
    ]
    _, results = await run_case(case)
    assert results.report is not None
    eye = [g for g in gaps(results) if "Eye examination" in g["item"]]
    assert eye and eye[0]["question"].endswith("?") and eye[0]["why"] and eye[0]["decision"]
    # The visit list is deliberately short (MAX_TOTAL): a low-priority gap may not earn its own question there,
    # but it always keeps its own question in the missing-information section (asserted above) and is never lost.
    assert len([q for q in results.questions if q.audience == "current_doctor"]) <= 10
    _, removed = enforce(results.report, Tracer(trace_sources(results)))
    assert removed == {}
    assert "Eye examination" in " ".join(pdf_text(results).split())
