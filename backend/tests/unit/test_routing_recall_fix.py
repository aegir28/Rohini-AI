"""Routing recall fixes (company/engineering-notes.md section 2): who is kept when routed mode must drop some, a
proposed-operation signal that ignores past operations, and wording the starter vocabulary missed. Synthetic only.
The signal word lists stay starter_unreviewed; these tests pin the behaviour, not the clinical correctness."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.agents.registry import SpecialtyRegistry
from app.core.config import get_settings
from app.orchestration.service import LEAN_HARD_CAP, OrchestrationService
from app.router.contracts import RoutingDecision
from app.router.signals import SignalConfigError, SignalExtractor
from app.schemas import CaseV1
from app.schemas.routing import RoutingPlan, RoutingSelection
from tests.specialist_support import build_case


@pytest.fixture(autouse=True)
def four_relevant(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """These ranking tests were written for the earlier limit (4 relevant + Medication Safety); they still pin the
    ranking rules at that setting. The default of 3 has its own test in test_routed_default.py."""
    monkeypatch.setenv("ADVISORAI_MAX_ROUTED_SPECIALISTS", "4")
    get_settings.cache_clear()
    yield
    monkeypatch.delenv("ADVISORAI_MAX_ROUTED_SPECIALISTS")
    get_settings.cache_clear()


REGISTRY = SpecialtyRegistry.from_file()
EXTRACTOR = SignalExtractor.from_file()
MED = next(s.id for s in REGISTRY.specs() if s.extension == "medication_review")


def case(**kw: object) -> CaseV1:
    spec: dict[str, object] = {"id": "t", "age": 40, "sex": "F", "chief": "Questions for my visit."}
    return build_case({**spec, **kw})


def with_surgery(c: CaseV1, text: str) -> CaseV1:
    data = c.model_dump(mode="json", exclude_none=True)
    data["surgeries"] = [{"text": text, "fact_ref": "f_t_surg"}]
    return CaseV1.model_validate(data)


def service() -> OrchestrationService:
    svc = OrchestrationService.__new__(OrchestrationService)
    svc._reg = REGISTRY
    svc._extractor = EXTRACTOR
    return svc


def decision(rows: list[tuple[str, str]], support: dict[str, int] | None = None) -> RoutingDecision:
    plan = RoutingPlan(
        selected=[
            RoutingSelection(specialist=i, priority=p, reason="the case points to it")  # type: ignore[arg-type]
            for i, p in rows
        ],
        not_selected=[],
        missing_for_routing=[],
    )
    return RoutingDecision(plan=plan, trace=[], support=support or {})


def ids(d: RoutingDecision) -> list[str]:
    return [s.specialist for s in d.plan.selected]


# ── signals: (c) a past operation is not a proposed one ──────────────────────────────────────────────────
def test_a_past_appendectomy_in_the_surgery_history_is_not_a_proposed_gi_operation() -> None:
    hit = EXTRACTOR.extract(with_surgery(case(), "Appendectomy"))
    assert not hit.has("gi_surgery_proposed")


def test_a_proposed_gallbladder_operation_still_is() -> None:
    assert EXTRACTOR.extract(case(proposed_procedure=["Cholecystectomy"])).has("gi_surgery_proposed")
    assert EXTRACTOR.extract(case(recommendations=["Advised appendectomy"])).has("gi_surgery_proposed")


def test_a_signal_with_its_own_fields_reads_only_those() -> None:
    ex = SignalExtractor({"x": ["foo"], "y": ["foo"]}, ["symptoms", "history"], {"x": ["history"]})
    c = case(symptoms=["foo"])
    assert not ex.extract(c).has("x") and ex.extract(c).has("y")


def test_a_signal_naming_a_field_outside_the_searched_list_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "signals.yaml"
    bad.write_text(
        "version: 1\nfields: [symptoms]\nsignals:\n  x:\n    fields: [history]\n    terms: [foo]\n",
        encoding="utf-8",
    )
    with pytest.raises(SignalConfigError):
        SignalExtractor.from_file(bad)


# ── signals: (d) racing heart and tremor ─────────────────────────────────────────────────────────────────
def test_heart_racing_points_to_cardiology_but_not_to_the_rhythm_sub_specialty() -> None:
    sig = EXTRACTOR.extract(case(symptoms=["Heart racing and tremor"]))
    assert sig.has("cardiac") and not sig.has("arrhythmia")
    assert EXTRACTOR.extract(case(chief="My heart races at night.")).has("cardiac")


def test_a_bare_tremor_is_not_a_neurological_signal_but_a_named_kind_is() -> None:
    assert not EXTRACTOR.extract(case(symptoms=["Heart racing and tremor"])).has("neurological")
    assert EXTRACTOR.extract(case(symptoms=["Resting tremor in the right hand"])).has("neurological")


def test_an_unrelated_sentence_does_not_trigger_the_new_cardiac_wording() -> None:
    sig = EXTRACTOR.extract(case(symptoms=["Racing thoughts at night", "Knee swelling"]))
    assert not sig.has("cardiac")


# ── ranking: who is kept when routed mode must drop some ─────────────────────────────────────────────────
ANCHOR = frozenset({"general_medicine"})


def test_a_mandatory_specialist_late_in_the_registry_beats_optional_ones_early_in_it() -> None:
    d = decision(
        [
            ("general_medicine", "mandatory"),
            ("spine_surgery", "optional"),
            ("gi_surgery", "optional"),
            ("endocrinology", "optional"),
            ("anesthesiology", "optional"),
            ("diabetology", "mandatory"),
        ]
    )
    out = service()._plan_lean(d, has_medications=True, anchor=ANCHOR)
    assert "diabetology" in ids(out) and "general_medicine" in ids(out)
    assert ids(out).count(MED) == 1 and len(ids(out)) <= LEAN_HARD_CAP


def test_the_interpreter_of_a_document_type_in_the_record_beats_other_optional_specialists() -> None:
    d = decision(
        [
            ("general_medicine", "mandatory"),
            ("spine_surgery", "optional"),
            ("gi_surgery", "optional"),
            ("anesthesiology", "optional"),
            ("radiology", "optional"),
        ]
    )
    out = service()._plan_lean(
        d, has_medications=True, anchor=ANCHOR, evidence_bound=frozenset({"radiology"})
    )
    assert "radiology" in ids(out) and "general_medicine" in ids(out)
    plain = service()._plan_lean(d, has_medications=True, anchor=ANCHOR)
    assert "radiology" not in ids(plain)  # without the rule the registry order decides, as before


def test_a_mandatory_specialist_is_not_pushed_out_by_a_document_interpreter() -> None:
    mand = ["general_medicine", "cardiology", "nephrology", "pulmonology"]
    d = decision([*[(m, "mandatory") for m in mand], ("radiology", "optional")])
    out = service()._plan_lean(
        d, has_medications=True, anchor=ANCHOR, evidence_bound=frozenset({"radiology"})
    )
    assert [i for i in ids(out) if i != MED] == mand


def test_more_supporting_mentions_break_a_tie_between_mandatory_specialists() -> None:
    d = decision(
        [("general_medicine", "mandatory"), ("orthopedics", "mandatory"), ("nephrology", "mandatory"),
         ("cardiology", "mandatory"), ("pulmonology", "mandatory")],
        support={"general_medicine": 1, "orthopedics": 1, "nephrology": 3, "cardiology": 2, "pulmonology": 2},
    )  # fmt: skip
    out = service()._plan_lean(d, has_medications=True, anchor=ANCHOR)
    assert "nephrology" in ids(out) and "orthopedics" not in ids(out)


def test_with_no_medicine_a_fifth_document_interpreter_may_take_the_free_place() -> None:
    d = decision(
        [
            ("general_medicine", "mandatory"),
            ("medical_oncology", "mandatory"),
            ("pulmonology", "mandatory"),
            ("radiology", "optional"),
            ("pathology", "optional"),
        ]
    )
    out = service()._plan_lean(
        d, has_medications=False, anchor=ANCHOR, evidence_bound=frozenset({"radiology", "pathology"})
    )
    assert set(ids(out)) == {"general_medicine", "medical_oncology", "pulmonology", "radiology", "pathology"}
    assert MED not in ids(out) and len(ids(out)) == LEAN_HARD_CAP


def test_with_no_medicine_a_fifth_specialist_without_a_document_is_never_added_to_fill_the_place() -> None:
    d = decision(
        [
            ("general_medicine", "mandatory"),
            ("orthopedics", "mandatory"),
            ("diabetology", "mandatory"),
            ("radiology", "optional"),
            ("spine_surgery", "optional"),
        ]
    )
    out = service()._plan_lean(
        d, has_medications=False, anchor=ANCHOR, evidence_bound=frozenset({"radiology"})
    )
    assert "spine_surgery" not in ids(out)
    assert ids(out)[-1] == MED and len(ids(out)) <= LEAN_HARD_CAP  # the skipped placeholder keeps its slot


def test_with_no_medicine_a_fifth_mandatory_specialist_does_not_take_the_free_place_either() -> None:
    names = ["general_medicine", "orthopedics", "diabetology", "nephrology", "pulmonology"]
    out = service()._plan_lean(
        decision([(n, "mandatory") for n in names]), has_medications=False, anchor=ANCHOR
    )
    assert [i for i in ids(out) if i != MED] == names[:4] and ids(out)[-1] == MED


def test_the_plan_never_exceeds_the_hard_cap_whatever_is_relevant() -> None:
    names = [s.id for s in REGISTRY.specs() if s.id != MED][:12]
    d = decision([(n, "mandatory") for n in names])
    for meds in (True, False):
        assert len(ids(service()._plan_lean(d, has_medications=meds, anchor=ANCHOR))) <= LEAN_HARD_CAP


# ── which specialists count as anchor / document interpreter comes from the registry triggers ────────────
def test_rank_groups_reads_the_registry_triggers_that_fired() -> None:
    c = case(imaging=["MRI lumbar spine report"], pathology=["Biopsy report"])
    anchor, bound, _question = service()._rank_groups(c)
    assert "general_medicine" in anchor
    assert {"radiology", "pathology"} <= bound
    none_anchor, none_bound, _none_question = service()._rank_groups(case())
    assert "general_medicine" in none_anchor and not none_bound


def test_the_specialist_for_the_procedure_being_asked_about_survives_the_cap() -> None:
    # Found on a real-model run: "angioplasty with stent recommended" proposed interventional cardiology, but four
    # mandatory background perspectives (one from a normal creatinine) filled the routed cap and pushed it out.
    d = decision(
        [
            ("general_medicine", "mandatory"),
            ("cardiology", "mandatory"),
            ("interventional_cardiology", "optional"),
            ("diabetology", "mandatory"),
            ("nephrology", "mandatory"),
        ]
    )
    plain = service()._plan_lean(d, has_medications=True, anchor=ANCHOR)
    assert "interventional_cardiology" not in ids(plain)  # the old ordering
    out = service()._plan_lean(
        d, has_medications=True, anchor=ANCHOR, question_bound=frozenset({"interventional_cardiology"})
    )
    assert {"interventional_cardiology", "general_medicine", "cardiology"} <= set(ids(out))
    assert ids(out).count(MED) == 1 and len(ids(out)) <= LEAN_HARD_CAP
