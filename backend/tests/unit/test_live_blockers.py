"""Fixes for the three blockers of the live validation (28b3ca4):

1. medication_safety: the model improvised the shape of `medication_review` (arrays, bare strings, null, a concern
   without source_ids). It is now SHOWN the real schema, the strict contract is unchanged, and a record-derived
   shape repair is only a fallback; a value that conflicts with the record stays invalid.
2. unsafe_output: the rejection is logged as rule metadata only, never the text.
3. important_finding_lost: every high-importance specialist point stays in the report; lower ones are capped.
"""

import copy
import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration.contracts import SpecialistModelOutput
from app.orchestration.medication_shape import NO_MEDICINES_LIMITATION, normalize, wire_schema
from app.orchestration.service import _lint_summary
from app.schemas.case import Medication
from tests.journey_cases import answer, finding
from tests.journey_support import Case, fact, run_case
from tests.orch_support import F_MED, drive, make_rig, specialist_json

pytestmark = pytest.mark.anyio


# ═══ 1. medication_safety ═══════════════════════════════════════════════════════════════════════════════
def _good() -> dict[str, Any]:
    return dict(json.loads(specialist_json(medication=True))["medication_review"])


def _case(*, indication: str | None = None) -> Any:
    meds = [
        Medication(name="Metformin", dose="500 mg", freq="twice daily", fact_ref=F_MED, indication=indication)
        if indication
        else Medication(name="Metformin", dose="500 mg", freq="twice daily", fact_ref=F_MED)
    ]
    return SimpleNamespace(medications=meds)


async def _run(review: Any) -> tuple[dict[str, Any], Any]:
    body = json.loads(specialist_json(medication=True))
    body["medication_review"] = review
    rig = await make_rig(responders={"SpecialistModelOutput:medication": lambda _: json.dumps(body)})
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "medication_safety")
    assert art is not None
    return dict(art.payload), rig


def _entry(**fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = dict(_good()["medicines"][0])
    base.update(fields)
    return base


def _with(entry: dict[str, Any], **top: Any) -> dict[str, Any]:
    review = _good()
    review["medicines"] = [entry]
    review.update(top)
    return review


def _stored(payload: dict[str, Any]) -> dict[str, Any]:
    return dict(payload["report"]["extensions"]["medication_review"]["medicines"][0])


@pytest.mark.parametrize(
    "deviation",
    [
        # what the real model wrote in the live cases D, F and G
        {
            "purpose": ["not_documented"],
            "dose": ["documented", "500 mg"],
            "frequency": ["documented", "twice daily"],
        },
        {
            "purpose": "not_documented",
            "dose": "500 mg",
            "frequency": "twice daily",
            "duration": "not_documented",
        },
        {"purpose": None, "dose": "500 mg", "frequency": "twice daily", "duration": "not_documented"},
        {"purpose": None, "dose": None, "frequency": None, "duration": None},
    ],
)
async def test_the_shapes_the_live_model_wrote_are_repaired_from_the_record(
    deviation: dict[str, Any],
) -> None:
    payload, _ = await _run(_with(_entry(**deviation)))
    assert payload["status"] == "ok", payload
    medicine = _stored(payload)
    # every value comes from the record: nothing was invented
    assert medicine["dose"] == {"status": "documented", "value": "500 mg"}
    assert medicine["frequency"] == {"status": "documented", "value": "twice daily"}
    assert medicine["purpose"] == {"status": "not_documented"}
    assert medicine["duration"] == {"status": "not_documented"}


async def test_a_concern_without_source_ids_is_completed_with_an_empty_list() -> None:
    concern = {
        "id": "mc1",
        "kind": "duration_not_documented",
        "statement": "How long Metformin has been taken is not written in the record.",
        "basis": "patient_record",
        "medication_ids": ["med1"],
        "fact_refs": [F_MED],
    }
    payload, _ = await _run(_with(_entry(), concerns=[concern]))
    assert payload["status"] == "ok", payload


async def test_an_external_reference_concern_still_needs_a_source() -> None:
    concern = {
        "id": "mc1",
        "kind": "possible_interaction",
        "statement": "These two may interact.",
        "basis": "external_reference",
        "medication_ids": ["med1"],
        "fact_refs": [],
    }
    payload, _ = await _run(_with(_entry(), concerns=[concern]))
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"


@pytest.mark.parametrize(
    "conflict",
    [
        {"dose": "50 mg"},  # the record says 500 mg
        {"dose": ["documented", "50 mg"]},
        {"frequency": "once daily"},
        {"purpose": "hypertension"},  # the record documents no purpose
        {"duration": "10 years"},  # nor a duration
        {"dose": "not_documented"},  # the record DOES document the dose
    ],
)
async def test_a_value_that_conflicts_with_the_record_stays_invalid(conflict: dict[str, Any]) -> None:
    payload, _ = await _run(_with(_entry(**conflict)))
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"


async def test_an_unrepairable_review_gets_one_correction_and_can_then_complete() -> None:
    calls = {"n": 0}
    bad = _with(_entry(dose=12345))  # not repairable

    def respond(_: Any) -> str:
        calls["n"] += 1
        body = json.loads(specialist_json(medication=True))
        body["medication_review"] = bad if calls["n"] == 1 else _good()
        return json.dumps(body)

    rig = await make_rig(responders={"SpecialistModelOutput:medication": respond})
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "medication_safety")
    assert art is not None and art.payload["status"] == "ok"
    assert calls["n"] == 2
    sent = [
        r for r in rig.provider.requests if "medicine perspective" in "\n".join(m.content for m in r.messages)
    ]
    second = " ".join(m.content for m in sent[-1].messages)
    assert "CORRECTION" in second and "medication_review_invalid" in second
    assert "12345" not in second  # the correction names the rule, not the rejected content


async def test_the_correction_is_bounded_and_the_reason_stays_specific() -> None:
    bad = _with(_entry(dose=12345))
    payload, rig = await _run(bad)
    assert payload["status"] == "unavailable" and payload["reason_code"] == "invalid_medication_review"
    sent = [
        r for r in rig.provider.requests if "medicine perspective" in "\n".join(m.content for m in r.messages)
    ]
    assert len(sent) == 2  # the first answer and exactly one re-ask


async def test_the_model_is_shown_the_real_nested_schema_for_this_specialist_only() -> None:
    rig = await make_rig(enabled=("general_medicine", "medication_safety"))
    await drive(rig)
    med = next(
        r for r in rig.provider.requests if "medicine perspective" in "\n".join(m.content for m in r.messages)
    )
    other = next(
        r
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
        and "medicine perspective" not in "\n".join(m.content for m in r.messages)
    )
    schema = json.dumps(med.response_schema)
    for needle in (
        "MedicationReview",
        "DocumentedValue",
        "not_documented",
        "unclear",
        "source_ids",
        "limitations",
    ):
        assert needle in schema, needle
    assert (med.response_schema or {})["properties"]["medication_review"] == {
        "$ref": "#/$defs/MedicationReview"
    }
    assert "medication_review" in (med.response_schema or {})["required"]
    assert "DocumentedValue" not in json.dumps(other.response_schema)  # every other specialist is unchanged
    assert other.response_schema == SpecialistModelOutput.model_json_schema()


def test_the_wire_schema_leaves_the_original_untouched_and_resolves_every_reference() -> None:
    original = SpecialistModelOutput.model_json_schema()
    before = copy.deepcopy(original)
    wired = wire_schema(original)
    assert original == before
    text = json.dumps(wired)
    refs = {part.split('"')[0] for part in text.split('"#/$defs/')[1:]}
    assert refs <= set(wired["$defs"])


def test_normalize_never_adds_a_fact_the_record_does_not_hold() -> None:
    out = normalize(_with(_entry(purpose=None, duration=None)), _case())
    assert out is not None
    medicine = out["medicines"][0]
    assert medicine["purpose"] == {"status": "not_documented"} and medicine["duration"] == {
        "status": "not_documented"
    }
    documented = _case(indication="type 2 diabetes")
    out = normalize(_with(_entry(purpose=None)), documented)
    assert out is not None and out["medicines"][0]["purpose"] == {
        "status": "documented",
        "value": "type 2 diabetes",
    }


def test_normalize_leaves_a_medicine_of_another_case_alone() -> None:
    entry = _entry(fact_refs=["f_other_9"], dose="999 mg")
    out = normalize(_with(entry), _case())
    assert (
        out is not None and out["medicines"][0]["dose"] == "999 mg"
    )  # not repaired, so the contract refuses it


async def test_a_case_without_medicines_still_completes_with_an_empty_review() -> None:
    empty: Any = SimpleNamespace(medications=[])
    assert normalize(None, empty) is not None
    result = normalize({}, empty)
    assert result is not None and result["limitations"] == [NO_MEDICINES_LIMITATION]


# ═══ 2. unsafe_output diagnostics ═══════════════════════════════════════════════════════════════════════
UNSAFE = "You should stop taking Metformin 500 mg because the doctor is wrong about this treatment."


async def test_the_unsafe_output_log_has_rule_metadata_and_no_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    rig = await make_rig(
        responders={"SpecialistModelOutput:general": lambda _: specialist_json(statement=UNSAFE)}
    )
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "general_medicine")
    assert art is not None and art.payload["reason_code"] == "unsafe_output"
    lines = [r.getMessage() for r in caplog.records if "specialist output unsafe" in r.getMessage()]
    assert lines, "the rejection must be logged"
    line = lines[0]
    assert "agent=general_medicine" in line and f"run={rig.run_id}" in line
    assert "medication_directive@statement#1" in line
    for forbidden in ("stop taking", "Metformin", "500 mg", "about this treatment", "You should", "because"):
        assert forbidden not in line
    # nothing else the run logged carries the sentence either
    assert not any("stop taking" in r.getMessage() for r in caplog.records)


def test_the_lint_summary_is_codes_and_field_names_only() -> None:
    from app.safety.output_lint import LintViolation

    found = [
        ("statement", LintViolation("definitive_diagnosis", 2)),
        ("findings[0].text & more", LintViolation("x", 1)),
    ]
    summary = _lint_summary(found)
    assert summary == "1:definitive_diagnosis@statement#2,2:x@findings0textmore#1"
    many = _lint_summary([("statement", LintViolation("r", 1))] * 40)
    assert many.endswith("more") and len(many) < 700


async def test_a_safe_run_logs_no_unsafe_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    rig = await make_rig()
    await drive(rig)
    assert not any("specialist output unsafe" in r.getMessage() for r in caplog.records)


# ═══ 3. important findings are never dropped ═════════════════════════════════════════════════════════════
ROLES = [s for s in SpecialtyRegistry.from_file().enabled_ids() if s != "medication_safety"]
OWN = "I have had a cough for three weeks and I feel tired. I want a second opinion on what to ask my doctor."
TOPICS = [
    "chest wall", "sleep pattern", "thyroid function", "iron stores", "blood pressure", "kidney function",
    "liver function", "vitamin levels", "lung capacity", "heart rhythm", "allergy triggers", "mood and stress",
    "diet and weight", "pain pattern",
]  # fmt: skip


def distinct(n: int) -> str:
    """A statement sharing no content words with any other (so none is a near-duplicate of another)."""
    return f"Marker{n}a marker{n}b marker{n}c marker{n}d should be looked at by a clinician."


def _case_with_high_findings(statements: list[str], extra: dict[str, dict[str, Any]] | None = None) -> Case:
    c = Case(
        name="many_high",
        pages=[],
        doc_facts=[],
        own_text=OWN,
        own_facts=[fact("symptom", "cough for three weeks", "a cough for three weeks")],
    )
    for n, text in enumerate(statements):
        c.specialists[ROLES[n]] = answer(findings=[finding(1, text, [c.own_ref(1)], "high")])
    c.specialists.update(extra or {})
    return c


def _j(results: Any) -> Any:
    assert results.journey is not None
    return results.journey


def _r(results: Any) -> Any:
    assert results.report is not None
    return results.report


def _high_ids(results: Any) -> set[str]:
    return {
        f"persp_{r.specialist}_{f.id}"
        for r in results.reports
        for f in [*r.findings, *r.considerations]
        if f.importance == "high" and f.kind != "patient_fact"
    }


def _shown(results: Any) -> set[str]:
    return {e for s in _r(results).sections for i in s.items for e in i.evidence_ids}


async def test_twelve_distinct_high_importance_findings_all_stay_in_the_report() -> None:
    statements = [distinct(n) for n in range(12)]
    _, results = await run_case(_case_with_high_findings(statements))
    assert len(_high_ids(results)) == 12
    assert _high_ids(results) <= _shown(results)
    # the quality gate passes (reading level is a separate check, and these scripted sentences are not about it)
    assert not any(str(r).startswith("quality_") for r in _r(results).review_reasons or [])


async def test_lower_importance_points_are_capped_not_the_high_ones() -> None:
    statements = [distinct(n) for n in range(10)]
    c = _case_with_high_findings(statements)
    for n in range(10, 25):  # fifteen medium points
        c.specialists[ROLES[n]] = answer(findings=[finding(1, distinct(100 + n), [c.own_ref(1)], "medium")])
    _, results = await run_case(c)
    nodes = [n for n in _j(results).nodes if n.section == 7 and n.id.startswith("j_persp")]
    high = [n for n in nodes if n.priority == "high"]
    other = [n for n in nodes if n.priority != "high"]
    assert (
        len(high) == 10 and len(other) <= 3
    )  # at least 3 shown beside the high ones, never more than needed
    assert _high_ids(results) <= _shown(results)


async def test_near_duplicate_high_findings_become_one_item_and_keep_every_id() -> None:
    same = "A cough lasting three weeks requires a medical evaluation to find the cause."
    near = "A cough that lasts three weeks requires a medical evaluation to find its cause."
    c = _case_with_high_findings([same, near, same])
    _, results = await run_case(c)
    items = [n for n in _j(results).nodes if n.section == 7 and n.id.startswith("j_persp")]
    assert len(items) == 1
    assert _high_ids(results) <= _shown(results)
    assert len(_j(results).nodes[0].id) > 0


async def test_a_generic_limitation_marked_high_is_kept_and_does_not_fail_the_gate() -> None:
    generic = "An image observation is not a diagnostic finding and cannot determine the cause of anything."
    c = _case_with_high_findings(["The chest wall may need a doctor's assessment to understand the cough."])
    c.specialists[ROLES[1]] = answer(findings=[finding(1, generic, [c.own_ref(1)], "high")])
    _, results = await run_case(c)
    assert _high_ids(results) <= _shown(results)
    assert not any(str(r).startswith("quality_") for r in _r(results).review_reasons or [])


async def test_beyond_the_ceiling_the_overflow_is_one_traceable_line() -> None:
    from app.orchestration.journey import MAX_HIGH_SPECIALIST_FINDINGS

    statements = [distinct(n) for n in range(20)]
    _, results = await run_case(_case_with_high_findings(statements))
    nodes = {n.id: n for n in _j(results).nodes}
    assert (
        len([n for n in nodes.values() if n.section == 7 and n.priority == "high"])
        <= MAX_HIGH_SPECIALIST_FINDINGS + 1
    )
    assert "spec_more_high" in nodes
    assert _high_ids(results) <= _shown(results)
    assert not any(str(r).startswith("quality_") for r in _r(results).review_reasons or [])


async def test_a_text_only_case_with_no_high_findings_is_unchanged() -> None:
    c = Case(name="plain", pages=[], doc_facts=[], own_text=OWN)
    _, results = await run_case(c)
    assert not [n for n in _j(results).nodes if n.id.startswith("j_persp")]
    assert len(results.reports) == 51
    assert _r(results).review_status == "ready"
