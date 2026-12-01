"""Routing precision fixes (found by the evaluation gate `routing_precision`, floor 0.97). Synthetic only.

Two real defects in the starter signal lexicons (registry/signals.yaml):
  1. a bare "ankle" read "ankle swelling" (fluid retention in heart failure or kidney disease) as a bone or joint
     finding and summoned orthopedics;
  2. the `surgery_proposed` family read every part of the case, so a PAST operation in the surgery history ("Appendectomy,
     2019") read as a proposed one and summoned anaesthesiology (and the same for cardiac, cancer and radiology-
     procedure operations).
These tests pin the behaviour; the word lists stay starter_unreviewed (a clinician must review them)."""

import pytest

from app.router.signals import SignalExtractor
from app.schemas import CaseV1
from tests.specialist_support import build_case

EXTRACTOR = SignalExtractor.from_file()


def case(**kw: object) -> CaseV1:
    spec: dict[str, object] = {"id": "t", "age": 40, "sex": "F", "chief": "Questions for my visit."}
    return build_case({**spec, **kw})


def with_surgery(c: CaseV1, text: str) -> CaseV1:
    data = c.model_dump(mode="json", exclude_none=True)
    data["surgeries"] = [{"text": text, "fact_ref": "f_t_surg"}]
    return CaseV1.model_validate(data)


def test_ankle_swelling_is_not_a_bone_or_joint_finding() -> None:
    assert not EXTRACTOR.extract(case(symptoms=["Ankle swelling"], diagnoses=["Heart failure"])).has(
        "musculoskeletal"
    )
    assert not EXTRACTOR.extract(case(symptoms=["Ankle swelling for two months"])).has("musculoskeletal")


@pytest.mark.parametrize(
    "text",
    [
        "Sprained ankle after a fall",
        "Ankle fracture",
        "Ankle pain on walking",
        "Twisted ankle",
        "Ankle injury",
    ],
)
def test_a_named_ankle_injury_is_still_a_bone_or_joint_finding(text: str) -> None:
    assert EXTRACTOR.extract(case(symptoms=[text])).has("musculoskeletal")


@pytest.mark.parametrize(
    ("surgery", "signal"),
    [
        ("Appendectomy", "surgery_proposed"),
        ("Coronary artery bypass surgery", "cardiac_surgery_proposed"),
        ("Stent placement", "cardiac_procedure_proposed"),
        ("Mastectomy", "oncology_surgery_proposed"),
    ],
)
def test_a_past_operation_in_the_surgery_history_is_not_a_proposed_one(surgery: str, signal: str) -> None:
    assert not EXTRACTOR.extract(with_surgery(case(), surgery)).has(signal)


@pytest.mark.parametrize(
    ("kw", "signal"),
    [
        ({"proposed_procedure": ["Appendectomy"]}, "surgery_proposed"),
        ({"recommendations": ["Surgeon advised an operation"]}, "surgery_proposed"),
        ({"proposed_procedure": ["Coronary artery bypass surgery"]}, "cardiac_surgery_proposed"),
        ({"proposed_procedure": ["Angioplasty with stent"]}, "cardiac_procedure_proposed"),
        ({"recommendations": ["Mastectomy suggested"]}, "oncology_surgery_proposed"),
    ],
)
def test_a_proposed_operation_still_is(kw: dict[str, object], signal: str) -> None:
    assert EXTRACTOR.extract(case(**kw)).has(signal)
