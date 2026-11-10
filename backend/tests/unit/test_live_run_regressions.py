"""Defects found in the live run of ten fictional cases (medication names, normal findings shown as symptoms, a gap
statement pasted into a question, and a medication review refused for reasons it should not have been). Each case here
is fictional; the words are test data."""

from typing import Any

import pytest

from app.agents.validate import Violation, correction_note
from app.docintel.normalize import _NAME_END
from app.orchestration import medication_shape
from app.orchestration.journey_support import _med_key, gap_question, is_normal_finding
from app.orchestration.service import OrchestrationService, _with_medication_hint
from app.schemas.medication_review import MedicationReview
from tests.journey_cases import answer
from tests.journey_support import Case, fact, run_case, texts
from tests.specialist_support import build_case

pytestmark = pytest.mark.anyio


def _name(text: str) -> str:
    cut = _NAME_END.search(text)
    return text[: cut.start()] if cut else text


# ══ 1. a route word inside a name is kept; a route after the name still ends it ═══════════════════════════════
@pytest.mark.parametrize(
    ("text", "name"),
    [
        (
            "Combined oral contraceptive (ethinylestradiol/levonorgestrel)",
            "Combined oral contraceptive (ethinylestradiol/levonorgestrel)",
        ),
        ("Combined oral contraceptive pill", "Combined oral contraceptive pill"),
        ("Oral rehydration salts", "Oral rehydration salts"),
        ("Metformin oral 500 mg", "Metformin"),
        ("Amoxicillin oral tablet", "Amoxicillin"),
        ("Paracetamol orally twice daily", "Paracetamol"),
        ("Insulin subcutaneous 10 units", "Insulin"),
        ("Sertraline oral, 50 mg", "Sertraline"),
        ("Ramipril oral daily", "Ramipril"),
        ("Apixaban 5 mg twice daily", "Apixaban"),
    ],
)
def test_a_route_word_is_part_of_the_name_only_when_it_describes_the_medicine(text: str, name: str) -> None:
    assert _name(text) == name


def test_the_same_medicine_in_a_description_and_a_record_is_matched() -> None:
    assert _med_key("Combined oral contraceptive") == _med_key("contraceptive pill") == "contraceptive"
    assert _med_key("Metformin") == "metformin" and _med_key("Oral rehydration salts") == "rehydration"
    assert _med_key("Combined") == "combined", "a name made only of descriptors is still matched by itself"


# ══ 2. a normal finding is not a symptom ══════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize(
    "label",
    [
        "Fetal movements normal",
        "Neurological exam normal",
        "Fundal height appropriate",
        "No abnormality detected",
    ],
)
def test_a_normal_finding_is_recognised(label: str) -> None:
    assert is_normal_finding(label)


@pytest.mark.parametrize(
    "label",
    [
        "Unable to do normal activities",
        "No appetite",
        "Chest pain",
        "Pain, no abnormality seen",
        "Abnormal bleeding",
    ],
)
def test_a_real_symptom_is_never_taken_for_a_normal_finding(label: str) -> None:
    assert not is_normal_finding(label)


# ══ 3. a gap that is a statement is not pasted after "what does it show:" ═════════════════════════════════════
def test_a_gap_statement_is_asked_about_as_a_statement() -> None:
    q = gap_question("no medicines or other treatment history are documented")
    assert (
        q
        == "No medicines or other treatment history are documented. Is that information available, and what does it show?"
    )
    assert "show: no" not in q


def test_a_named_gap_keeps_its_question() -> None:
    assert gap_question("details regarding the type of procedure") == (
        "Is this available, and what does it show: details regarding the type of procedure?"
    )


# ══ 4. the medication review: sources, and a retry that says what to fix ══════════════════════════════════════
def _case_and_review(concern_sources: list[str]) -> tuple[Any, dict[str, Any]]:
    case = build_case(
        {"id": "x", "age": 50, "sex": "F", "chief": "Review.", "meds": ["Metformin|500 mg|twice daily"]}
    )
    ref = case.medications[0].fact_ref
    none = {"status": "not_documented"}
    raw = {
        "schema_version": "medication_review.v1",
        "medicines": [
            {
                "id": "m1",
                "medication": "Metformin",
                "fact_refs": [ref],
                "purpose": none,
                "dose": {"status": "documented", "value": "500 mg"},
                "frequency": {"status": "documented", "value": "twice daily"},
                "duration": none,
            }
        ],
        "concerns": [
            {
                "id": "c1",
                "kind": "monitoring_not_documented",
                "statement": "Kidney function monitoring is not in the record.",
                "basis": "external_reference",
                "medication_ids": ["m1"],
                "fact_refs": [],
                "source_ids": concern_sources,
            }
        ],
        "discussion_points": [],
        "missing_information": [],
        "limitations": ["Only documented medicines were reviewed."],
    }
    return case, raw


def test_a_concern_may_cite_a_source_the_specialist_was_given() -> None:
    case, raw = _case_and_review(["src_kb_1"])
    review, violations = OrchestrationService._check_medication_review(raw, case, (), {"src_kb_1"})
    assert violations == [] and review is not None


def test_a_concern_may_not_cite_a_source_it_was_not_given() -> None:
    case, raw = _case_and_review(["src_invented"])
    review, violations = OrchestrationService._check_medication_review(raw, case, (), {"src_kb_1"})
    assert review is None and [v.code for v in violations] == ["unknown_source"]
    review, violations = OrchestrationService._check_medication_review(raw, case, ())
    assert [v.code for v in violations] == ["unknown_source"], "with no sources given, none may be cited"


def test_the_correction_says_which_field_conflicts_and_what_the_record_states() -> None:
    case, raw = _case_and_review([])
    raw["concerns"] = []
    raw["medicines"][0]["dose"] = {"status": "documented", "value": "5000 mg"}
    raw["medicines"][0]["frequency"] = {"status": "not_documented"}
    raw["medicines"][0]["purpose"] = {"status": "documented", "value": "high blood pressure"}
    _, violations = OrchestrationService._check_medication_review(raw, case, ())
    (v,) = violations
    assert v.code == "medication_conflicts_record" and v.ref == "m1"
    assert 'dose: the record states "500 mg"; copy it exactly' in v.hint
    assert 'frequency: the record states "twice daily"; use status documented with that value' in v.hint
    assert "purpose: the record does not state it; use status not_documented" in v.hint
    note = correction_note([v])
    assert "medication_conflicts_record (m1)" in note and '"500 mg"' in note
    assert "5000 mg" not in note and "high blood pressure" not in note, "nothing from the rejected answer"


def test_a_medicine_left_out_or_cited_wrongly_is_named_in_the_correction() -> None:
    case = build_case(
        {"id": "y", "age": 50, "sex": "F", "chief": "Review.", "meds": ["Aspirin|75 mg", "Ramipril|10 mg"]}
    )
    aspirin, ramipril = (m.fact_ref for m in case.medications)
    left_out = _with_medication_hint(Violation("medication_not_reviewed", ramipril), case)
    assert '"Ramipril 10 mg"' in left_out.hint and ramipril in left_out.hint
    wrong = _with_medication_hint(Violation("medicine_fact_not_a_medication", "f_other"), case)
    assert f"{aspirin} = Aspirin" in wrong.hint and f"{ramipril} = Ramipril" in wrong.hint
    assert _with_medication_hint(Violation("duplicate_id", "m1"), case).hint == ""


def test_conflicts_with_record_still_lists_the_ids() -> None:
    case, raw = _case_and_review([])
    raw["concerns"] = []
    raw["medicines"][0]["dose"] = {"status": "documented", "value": "5000 mg"}
    review = MedicationReview.model_validate(raw)
    assert medication_shape.conflicts_with_record(review, case, ()) == ["m1"]


# ══ 5. the whole pipeline, with the live cases' wording ═══════════════════════════════════════════════════════
def _contraceptive_case() -> Case:
    page = (
        "NEUROLOGY Test Patient (fictional) 34 F. Migraine with visual aura, 3 attacks a month.\n"
        "Medicines: Combined oral contraceptive (ethinylestradiol/levonorgestrel). Smoker 5 a day."
    )
    pill = "Combined oral contraceptive (ethinylestradiol/levonorgestrel)"
    return Case(
        name="contraceptive_and_aura",
        pages=[page],
        doc_facts=[
            fact("medication", pill, pill),
            fact("symptom", "Migraine with visual aura", "Migraine with visual aura"),
        ],
        own_text="I get migraines with flashing lights and I take a contraceptive pill.",
        own_facts=[fact("medication", "contraceptive pill", "contraceptive pill")],
    )


async def test_the_contraceptive_is_one_medicine_and_not_a_false_disagreement() -> None:
    _, results = await run_case(_contraceptive_case())
    medicines = " ".join(texts(results, 3))
    assert "Combined oral contraceptive" in medicines
    everything = " ".join(i.text for s in results.report.sections for i in s.items)  # type: ignore[union-attr]
    assert "Your records also list Combined." not in everything
    assert "Combined and contraceptive pill" not in " ".join(q.text for q in results.questions)
    assert not any(i.id == "disc_medicines" for s in results.report.sections for i in s.items)  # type: ignore[union-attr]


def _pregnancy_case() -> Case:
    page = (
        "ANTENATAL CLINIC 30 weeks. BP 142/92 and 144/94. Fetal movements normal. Fundal height appropriate."
    )
    return Case(
        name="pregnancy_normal_findings",
        pages=[page],
        doc_facts=[
            fact("symptom", "Fetal movements normal", "Fetal movements normal"),
            fact("symptom", "Fundal height appropriate", "Fundal height appropriate"),
        ],
        own_text="I am 30 weeks pregnant and my blood pressure was high at the last visit.",
        specialists={
            "general_medicine": answer(
                missing=[
                    ("no medicines or other treatment history are documented", "A doctor reviews medicines.")
                ]
            )
        },
    )


async def test_normal_findings_are_not_asked_about_as_symptoms() -> None:
    _, results = await run_case(_pregnancy_case())
    asked = " ".join(q.text for q in results.questions).lower()
    assert "fetal movements" not in asked and "fundal height" not in asked
    assert "what does it show: no " not in asked


async def test_the_normal_findings_stay_in_the_summary_but_are_not_listed_as_symptoms() -> None:
    _, results = await run_case(_pregnancy_case())
    summary = " ".join(texts(results, 1)).lower()
    assert "fetal movements normal" in summary, "a normal finding is a result, so it is still reported"
    symptoms = " ".join(texts(results, 6)).lower()
    assert "fetal movements" not in symptoms and "fundal height" not in symptoms
