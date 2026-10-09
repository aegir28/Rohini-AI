"""The building blocks of the patient-journey report, one at a time: specialist outcomes, the curated clinical
background, the person's own description, wording helpers, question rules and the fixes made on the way."""

import json
from pathlib import Path

import yaml

from app.agents.validate import validate_medication_review
from app.orchestration import clinical_context as cc
from app.orchestration import outcomes, questions, review
from app.orchestration.contracts import ModelQuestion
from app.orchestration.journey import plain
from app.orchestration.own_description import (
    MIN_CHARS,
    OWN_DESCRIPTION_ID,
    build_text,
    is_own_description,
)
from app.orchestration.report import _prose, _terms, reading_diagnostics
from app.orchestration.store import CaseInputs
from app.safety.output_lint import lint_text
from app.safety.readability import grade_level
from app.schemas.medication_review import MedicationReview
from app.schemas.specialist_report import SpecialistReport
from tests.orch_support import CASE, OWNER
from tests.specialist_support import build_case
from tests.unit.test_orchestration_modules import make_report

REGISTRY = Path(__file__).resolve().parents[3] / "registry" / "clinical_context.yaml"


# ── specialist outcomes ─────────────────────────────────────────────────────────────────────────────
def report(**changes: object) -> SpecialistReport:
    base: dict[str, object] = {
        "findings": [],
        "uncertainties": [],
        "missing_info": [],
        "contradictions": [],
        "considerations": [],
        "questions": [],
    }
    return make_report(**{**base, **changes})  # type: ignore[arg-type]


def finding(n: int, kind: str = "interpretation", importance: str = "medium") -> dict[str, object]:
    return {
        "id": f"fd{n}",
        "statement": f"Statement number {n}.",
        "kind": kind,
        "importance": importance,
        "fact_refs": ["f_x_1"],
    }


def test_a_perspective_with_nothing_to_add_is_no_material_concern() -> None:
    assert outcomes.classify(report()).outcome == "no_material_concern"


def test_repeating_the_record_is_not_a_finding() -> None:
    only_facts = report(findings=[finding(1, "patient_fact", "high")])
    assert outcomes.classify(only_facts).outcome == "no_material_concern"


def test_a_high_interpretation_or_a_contradiction_is_a_material_concern() -> None:
    assert outcomes.classify(report(findings=[finding(1, importance="high")])).outcome == "material_concern"
    contradiction = {"id": "c1", "description": "Two values differ.", "between": ["f_x_1", "f_x_2"]}
    assert outcomes.classify(report(contradictions=[contradiction])).outcome == "material_concern"


def test_a_lower_rated_interpretation_or_a_question_is_a_point_to_discuss() -> None:
    assert outcomes.classify(report(findings=[finding(1)])).outcome == "discussion_point"
    question = {"id": "q1", "text": "Is this still needed?", "priority": 2, "linked_to": []}
    assert outcomes.classify(report(questions=[question])).outcome == "discussion_point"


def test_a_perspective_that_only_lists_missing_information_needs_information() -> None:
    missing = {"id": "m1", "item": "A result", "why_it_matters": "It would help."}
    assert outcomes.classify(report(missing_info=[missing])).outcome == "needs_information"
    assert outcomes.classify(report(status="incomplete")).outcome == "needs_information"


def test_a_removed_claim_never_counts_and_unavailable_perspectives_are_listed() -> None:
    r = report(findings=[finding(1, importance="high")])
    removed = {outcomes.claim_id(r, r.findings[0])}
    assert outcomes.classify(r, removed).outcome == "no_material_concern"
    out = outcomes.classify_all([r], ["cardiology"], {"cardiology": "Cardiology"})
    assert [(o.specialist, o.outcome) for o in out][-1] == ("cardiology", "unable_to_complete")


def test_with_no_information_at_all_nothing_to_raise_means_needs_information() -> None:
    quiet = report()
    assert outcomes.classify_all([quiet], [], {}, data_available=True)[0].outcome == "no_material_concern"
    assert outcomes.classify_all([quiet], [], {}, data_available=False)[0].outcome == "needs_information"


# ── the curated clinical background ─────────────────────────────────────────────────────────────────
def test_tests_are_matched_by_alias_not_by_guess() -> None:
    assert cc.match_test("HbA1c") == "hba1c" and cc.match_test("Hb A1c") == "hba1c"
    assert cc.match_test("Serum creatinine") == "kidney_function"
    assert cc.match_test("Hemoglobin") == "hemoglobin"
    assert cc.match_test("INR") == "inr" and cc.match_test("TSH") == "thyroid"
    assert cc.match_test("Something nobody listed") is None


def test_a_test_is_expected_for_a_medicine_only_when_the_background_says_so() -> None:
    assert cc.monitoring_for("Metformin") == ["hba1c", "kidney_function"]
    assert cc.monitoring_for("Atorvastatin") == ["lipid_profile", "liver_tests"]
    assert "inr" in cc.monitoring_for("Warfarin") and "thyroid" in cc.monitoring_for("Levothyroxine")
    assert "kidney_function" not in cc.monitoring_for("Amlodipine"), (
        "amlodipine is not reviewed against the kidneys"
    )
    assert cc.monitoring_for("Paracetamol") == [], (
        "no standard follow-up test is invented for an unknown medicine"
    )


def test_the_background_registry_is_consistent_and_its_wording_is_safe() -> None:
    ctx = cc.load()
    groups = set(ctx.medicine_groups)
    for tid, info in ctx.tests.items():
        assert set(info.reviewed_with) <= groups, tid
        assert set(info.symptoms) <= set(ctx.symptom_groups), tid
        for text in (info.role, info.why_for_treatment):
            assert not lint_text(text, "interpretation"), (tid, text)
            assert grade_level(text) <= 12, (tid, text)
    raw = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    banned = ("diagnos", "you have", "you should", "indicates", "means that you")
    assert not any(b in json.dumps(raw["tests"]).lower() for b in banned)


def test_symptoms_are_grouped_by_words_the_person_or_record_used() -> None:
    assert cc.symptom_groups_of("I feel very tired and short of breath") == ["tiredness", "breathlessness"]
    assert cc.symptom_groups_of("increased thirst") == ["thirst_urination"]
    assert cc.symptom_groups_of("knee pain") == []


# ── the person's own description ────────────────────────────────────────────────────────────────────
def inputs(concern: str, proposed: str | None = None) -> CaseInputs:
    return CaseInputs(CASE, OWNER, concern, proposed, "second_opinion", 52, "M", [])


def test_the_own_description_becomes_a_one_page_source_only_when_there_is_something_to_read() -> None:
    doc = build_text(inputs("I have type 2 diabetes and I feel tired all the time."))
    assert doc is not None and doc.doc_id == OWN_DESCRIPTION_ID and len(doc.pages) == 1
    assert is_own_description(doc.doc_id) and not is_own_description("some-document-id")
    assert build_text(inputs("Help")) is None and len("Help") < MIN_CHARS
    with_plan = build_text(inputs("I want a second opinion on my care please.", "A new tablet"))
    assert with_plan is not None and "A new tablet" in with_plan.pages[0].text


# ── wording helpers ─────────────────────────────────────────────────────────────────────────────────
def test_the_persons_voice_is_turned_into_ours_without_changing_the_meaning() -> None:
    assert plain("Dizziness when I stand up") == "dizziness when you stand up"
    assert plain("my chest feels tight") == "your chest feels tight"
    assert plain("HbA1c") == "HbA1c", "an abbreviation keeps its capitals"


def test_names_copied_from_the_record_do_not_make_the_wording_harder_to_read() -> None:
    from app.schemas.report import PatientReport, ReportItem, ReportSection

    def item(text: str, **meta: str) -> ReportItem:
        extra: dict[str, object] = {"meta": meta} if meta else {}
        return ReportItem(id="i", text=text, kind="patient_fact", evidence_ids=["e"], **extra)  # type: ignore[arg-type]

    sections = [
        ReportSection(number=n, type="bullets", items=[item("Hello there friend, how are you today.")])
        for n in range(1, 13)
    ]
    sections[0] = sections[0].model_copy(
        update={
            "items": [
                item("The medicines in your records are Levothyroxine and Atorvastatin."),
                item("Levothyroxine", medicine="Levothyroxine"),
                item("Atorvastatin", medicine="Atorvastatin"),
            ]
        }
    )
    built = PatientReport(
        schema_version="report.v2",
        id="r",
        case_id="c",
        run_id="u",
        generated_at="2026-10-03T00:00:00Z",
        sections=sections,
    )
    raw = grade_level("The medicines in your records are Levothyroxine and Atorvastatin.")
    assert reading_diagnostics(built)["s1"] < raw
    terms = _terms(built)
    assert terms is not None and "Levothyroxine" not in _prose(built.sections[0].items, terms)


# ── questions ───────────────────────────────────────────────────────────────────────────────────────
def test_a_question_must_be_a_question_linked_to_something_and_safe() -> None:
    from app.orchestration.contracts import QuestionsModelOutput

    def q(text: str, links: list[str]) -> ModelQuestion:
        return ModelQuestion(
            audience="current_doctor",
            priority=2,
            category="c",
            text=text,
            trigger_kind="unresolved",
            linked_item_ids=links,
        )

    out = QuestionsModelOutput(
        questions=[
            q("Why is Metformin used?", ["a"]),
            q("Why is Metformin used?", ["a"]),
            q("Stop the tablet.", ["a"]),
            q("Is this linked?", ["nope"]),
        ]
    )
    kept, dropped = questions.validate_questions(out, {"a"})
    assert [k.text for k in kept] == ["Why is Metformin used?"]
    assert dropped == {"duplicate": 1, "not_a_question": 1, "unknown_link": 1}


# ── fixes made on the way ───────────────────────────────────────────────────────────────────────────
def test_with_no_usable_claim_there_is_nothing_to_batch_and_no_crash() -> None:
    assert review.assign_rows([], []) == []


def test_a_medicine_named_without_a_dose_is_covered_by_the_same_medicine_reviewed_with_one() -> None:
    spec = {
        "id": "dupe",
        "age": 60,
        "sex": "F",
        "chief": "Review of medicines.",
        "meds": ["Metformin|500 mg|twice daily", "Metformin", "Aspirin|150 mg", "Aspirin|75 mg"],
    }
    case = build_case(spec)
    refs = {m.name + (m.dose or ""): m.fact_ref for m in case.medications}

    def entry(name: str, ref: str) -> dict[str, object]:
        none = {"status": "not_documented"}
        return {
            "id": f"m_{ref}",
            "medication": name,
            "fact_refs": [ref],
            "purpose": none,
            "dose": none,
            "frequency": none,
            "duration": none,
        }

    def review_of(*items: dict[str, object]) -> MedicationReview:
        return MedicationReview.model_validate(
            {
                "schema_version": "medication_review.v1",
                "medicines": list(items),
                "concerns": [],
                "discussion_points": [],
                "missing_information": [],
                "limitations": ["Only documented medicines were reviewed."],
            }
        )

    full = review_of(
        entry("Metformin", refs["Metformin500 mg"]),
        entry("Aspirin", refs["Aspirin150 mg"]),
        entry("Aspirin", refs["Aspirin75 mg"]),
    )
    assert validate_medication_review(full, case, set()) == [], (
        "a dose-less repeat of a reviewed medicine is covered"
    )
    skipped = review_of(entry("Metformin", refs["Metformin500 mg"]), entry("Aspirin", refs["Aspirin150 mg"]))
    codes = {v.code for v in validate_medication_review(skipped, case, set())}
    assert codes == {"medication_not_reviewed"}, (
        "a different dose of the same medicine must still be reviewed"
    )


def test_a_test_name_and_its_result_are_kept_apart_and_a_medicine_is_named_by_its_name() -> None:
    from app.orchestration.context import build_case_context
    from app.orchestration.contracts import DocumentBrief
    from tests.unit.test_orchestration_modules import DOC, INPUTS, fact

    facts = [
        fact(
            1,
            "medication",
            "Metformin 500 mg twice daily for type 2 diabetes",
            "Metformin 500 mg twice daily for type 2 diabetes",
        ),
        fact(2, "lab_result", "HbA1c 8.2 % high", "HbA1c 8.2 % high"),
    ]
    ctx = build_case_context(
        INPUTS, facts, [DocumentBrief(doc_id=DOC, type="lab", pages=1, text_layer="full")], 0
    )
    med = ctx.case.medications[0]
    assert (med.name, med.indication, med.freq) == ("Metformin", "type 2 diabetes", "twice daily")
    lab = ctx.case.investigations.labs[0]
    assert (lab.name, lab.value, lab.flag) == ("HbA1c", "8.2 %", "high")


def test_the_case_context_files_a_no_medicine_statement_as_history_and_ignores_a_whole_line_dose() -> None:
    """Found in a live run: 'take no medicines at all' became a medicine card, and a model that put the whole
    line in `value` made 'Metformin tablet - twice daily' the dose of Metformin."""
    from app.orchestration.context import build_case_context
    from app.orchestration.contracts import DocumentBrief
    from tests.unit.test_orchestration_modules import DOC, INPUTS, fact

    facts = [
        fact(
            1,
            "medication",
            "Metformin tablet - twice daily",
            "Metformin tablet - twice daily",
            value="Metformin tablet - twice daily",
        ),
        fact(
            2,
            "medication",
            "Amlodipine 5 mg - once daily",
            "Amlodipine 5 mg - once daily",
            value="5",
            unit="mg",
        ),
        fact(3, "medication", "take no medicines at all", "I take no medicines at all"),
    ]
    ctx = build_case_context(
        INPUTS, facts, [DocumentBrief(doc_id=DOC, type="lab", pages=1, text_layer="full")], 0
    )
    meds = {m.name: m for m in ctx.case.medications}
    assert set(meds) == {"Metformin tablet", "Amlodipine"}, "the no-medicine statement is not a medicine"
    assert meds["Metformin tablet"].dose is None and meds["Metformin tablet"].freq == "twice daily"
    assert meds["Amlodipine"].dose == "5 mg"
    assert any("no medicines" in h.text for h in ctx.case.history), "the statement is kept, as history"
