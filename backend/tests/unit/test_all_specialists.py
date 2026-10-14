"""Every case is looked at by ALL 51 configured specialist perspectives, each as its own work item.

What these prove: the registry holds exactly the 51; the plan and the fan-out contain all 51 (bounded by the existing
`max_parallel`); each one keeps its identity and cannot overwrite another; a failing specialist does not remove the
others; invalid references stay invalid, and one bounded re-ask can correct them; a specialist with nothing to say
returns a valid "no material concern" answer that the report states; and the report distinguishes who completed,
who could not, and who found nothing."""

import json
from collections import Counter
from collections.abc import Callable

import pytest

from app.agents.registry import SpecialtyRegistry
from app.agents.validate import (
    allowed_references_text,
    case_fact_refs,
    correction_note,
    errors,
    is_no_material_concern,
    validate_specialist_report,
)
from app.ai.types import ModelRequest, ProviderUnavailableError
from app.orchestration.contracts import CaseContext, RunSummary, SpecialistArtifact
from app.orchestration.policy import Specialists
from app.orchestration.service import REVIEW_ALL_REASON
from app.schemas.cross_review import CrossReviewData
from app.schemas.report import PatientReport
from tests.orch_support import F_LAB, F_MED, Rig, drive, make_rig, specialist_json
from tests.specialist_support import relaxed_reading_policy

pytestmark = pytest.mark.anyio

# The 51 specialist perspectives, in the order of the product requirement: (id, name in the registry).
EXPECTED: list[tuple[str, str]] = [
    ("general_medicine", "General Medicine"),
    ("family_medicine", "Family Medicine"),
    ("emergency_medicine", "Emergency Medicine"),
    ("medication_safety", "Medication Safety"),
    ("cardiology", "Cardiology"),
    ("electrophysiology", "Electrophysiology"),
    ("interventional_cardiology", "Interventional Cardiology"),
    ("cardiothoracic_surgery", "Cardiothoracic Surgery"),
    ("neurology", "Neurology"),
    ("neurosurgery", "Neurosurgery"),
    ("neuro_radiology", "Neuro-radiology"),
    ("orthopedics", "Orthopedics"),
    ("spine_surgery", "Spine Surgery"),
    ("sports_medicine", "Sports Medicine"),
    ("rheumatology", "Rheumatology"),
    ("medical_oncology", "Medical Oncology"),
    ("surgical_oncology", "Surgical Oncology"),
    ("radiation_oncology", "Radiation Oncology"),
    ("hematology", "Hematology"),
    ("gastroenterology", "Gastroenterology"),
    ("hepatology", "Hepatology"),
    ("gi_surgery", "GI Surgery"),
    ("endocrinology", "Endocrinology"),
    ("diabetology", "Diabetology"),
    ("nephrology", "Nephrology"),
    ("urology", "Urology"),
    ("pulmonology", "Pulmonology"),
    ("obstetrics", "Obstetrics"),
    ("gynecology", "Gynecology"),
    ("reproductive_medicine", "Reproductive Medicine"),
    ("pediatrics", "Pediatrics"),
    ("pediatric_surgery", "Pediatric Surgery"),
    ("pediatric_cardiology", "Pediatric Cardiology"),
    ("radiology", "Radiology"),
    ("interventional_radiology", "Interventional Radiology"),
    ("pathology", "Pathology"),
    ("hematopathology", "Hematopathology"),
    ("ent", "ENT"),
    ("ophthalmology", "Ophthalmology"),
    ("dermatology", "Dermatology"),
    ("psychiatry", "Psychiatry"),
    ("clinical_psychology", "Clinical Psychology"),
    ("infectious_disease", "Infectious Disease"),
    ("immunology", "Immunology"),
    ("allergy", "Allergy"),
    ("geriatrics", "Geriatrics"),
    ("pain_medicine", "Pain Medicine"),
    ("anesthesiology", "Anesthesiology"),
    ("rehabilitation", "Rehabilitation"),
    ("palliative_care", "Palliative Care"),
    ("dentistry_oral_medicine", "Dentistry / Oral Medicine"),
]
IDS = [i for i, _ in EXPECTED]

Behaviour = Callable[[int], str]  # call number (1-based) -> the model's raw answer


def registry() -> SpecialtyRegistry:
    return SpecialtyRegistry.from_file()


def agent_of(reg: SpecialtyRegistry, request: ModelRequest) -> str:
    text = "\n".join(m.content for m in request.messages)
    return next(s.id for s in reg.specs() if f"Your perspective: {s.focus.strip()}" in text)


def no_concern_json() -> str:
    body = json.loads(specialist_json())
    body.update(findings=[], uncertainties=[], missing_info=[], questions=[], considerations=[])
    body["limitations"] = ["No material concern for this perspective based on the available information."]
    return json.dumps(body)


def bad_refs_json() -> str:
    body = json.loads(specialist_json())
    body["findings"][0]["fact_refs"] = [
        "f9c7643d_4"
    ]  # the id with its prefix dropped: not in the allowed list
    body["questions"][0]["linked_to"] = [F_MED]  # a fact reference used as a question link
    return json.dumps(body)


class Rigged:
    """A rig over the shipped 51-specialist registry whose specialists answer per `behaviour` (default: valid)."""

    def __init__(self) -> None:
        self.calls: Counter[str] = Counter()
        self.requests: dict[str, list[ModelRequest]] = {}
        self.rig: Rig


async def build(
    behaviour: dict[str, Behaviour] | None = None, *, retries: int | None = None, plan: str = "all_enabled"
) -> Rigged:
    reg = registry()
    state = Rigged()
    behaviour = behaviour or {}

    def respond(request: ModelRequest) -> str:
        agent = agent_of(reg, request)
        state.calls[agent] += 1
        state.requests.setdefault(agent, []).append(request)
        if agent in behaviour:
            return behaviour[agent](state.calls[agent])
        return specialist_json(medication=agent == "medication_safety")

    policy = relaxed_reading_policy(plan=plan)
    if retries is not None:
        policy = policy.model_copy(
            update={
                "specialists": Specialists.model_validate(
                    policy.specialists.model_dump() | {"max_validation_retries": retries}
                )
            }
        )
    state.rig = await make_rig(
        responders={"SpecialistModelOutput:general": respond, "SpecialistModelOutput:medication": respond},
        registry=reg,
        enabled=tuple(reg.enabled_ids()),
        policy=policy,
    )
    return state


async def artifacts(state: Rigged) -> dict[str, SpecialistArtifact]:
    found = await state.rig.store.list_artifacts(state.rig.run_id, "specialist")
    return {a.key: SpecialistArtifact.model_validate(a.payload) for a in found}


async def report(state: Rigged) -> PatientReport:
    built = await state.rig.service.final_report(state.rig.run_id)
    assert built is not None
    return built


# ── 1. the registry ────────────────────────────────────────────────────────────────────────────────────
def test_the_registry_holds_exactly_the_51_specialists_in_order() -> None:
    specs = registry().specs()
    assert len(specs) == 51 and [s.id for s in specs] == IDS
    assert [(s.id, s.name) for s in specs] == EXPECTED
    assert len(set(IDS)) == 51 and all(s.enabled for s in specs)
    assert len({s.focus for s in specs}) == 51, "each perspective has its own role"


# ── 2-3. the plan and the fan-out ───────────────────────────────────────────────────────────────────────
async def test_all_51_are_planned_for_a_case_and_each_is_its_own_work_item_within_the_parallel_bound() -> (
    None
):
    state = await build()
    await drive(state.rig)
    routing = await state.rig.store.get_artifact(state.rig.run_id, "routing_plan")
    assert routing is not None
    assert [s["specialist"] for s in routing.payload["plan"]["selected"]] == IDS
    plan = await state.rig.service.fanout_plan(state.rig.run_id, "specialist_fanout")
    # every one of the 51 is its own item; the specialists the case points to start first (a deadline cuts only the rest)
    assert sorted(i.id for i in plan.items) == sorted(IDS) and len({i.id for i in plan.items}) == 51
    relevant = {
        s["specialist"] for s in routing.payload["plan"]["selected"] if s["reason"] != REVIEW_ALL_REASON
    }
    leading = [i.id for i in plan.items][: len(relevant)]
    assert set(leading) == relevant
    assert (
        plan.max_parallel == state.rig.service._policy.limits.max_parallel_agents <= 26
    )  # two batches, not 51 at once
    assert set(state.calls) == set(IDS) and all(n == 1 for n in state.calls.values())


async def test_a_case_with_no_signals_still_plans_every_specialist_with_a_fixed_reason() -> None:
    state = await build()
    await drive(state.rig)
    routing = await state.rig.store.get_artifact(state.rig.run_id, "routing_plan")
    assert routing is not None
    reasons = {s["specialist"]: s["reason"] for s in routing.payload["plan"]["selected"]}
    assert len(reasons) == 51 and all(reasons.values())
    assert any("Every perspective reviews every case" in r for r in reasons.values())
    assert routing.payload["plan"]["not_selected"] == []


async def test_the_routed_plan_still_exists_as_an_option_and_selects_only_what_the_router_chose() -> None:
    state = await build(plan="routed")
    await drive(state.rig)
    plan = await state.rig.service.fanout_plan(state.rig.run_id, "specialist_fanout")
    assert 0 < len(plan.items) < 51


# ── 4-5. identity and independence ──────────────────────────────────────────────────────────────────────
async def test_each_output_keeps_its_own_specialist_id_role_and_name() -> None:
    state = await build()
    await drive(state.rig)
    found = await artifacts(state)
    assert set(found) == set(IDS)
    names = dict(EXPECTED)
    for agent_id, art in found.items():
        assert art.status == "ok" and art.agent_id == agent_id and art.report is not None
        assert art.report.specialist == agent_id and art.report.name == names[agent_id]
        assert art.report.id.startswith(f"sr_{agent_id}_")


async def drive_through_fanout(rig: Rig) -> None:
    """The reference orchestrator, stopped right after the specialist fan-out (the run is still active)."""
    svc, run_id = rig.service, rig.run_id
    begin = await svc.begin(run_id)
    flags = dict(begin.flags)
    for stage in begin.stages:
        if stage.when is not None and not flags.get(stage.when, False):
            result = await svc.skip_stage(run_id, stage.id, "condition_not_met")
        elif stage.kind == "fanout":
            result = await svc.run_stage(run_id, stage.id)
            for item in (await svc.fanout_plan(run_id, stage.id)).items:
                await svc.run_item(run_id, stage.id, item.id)
        else:
            result = await svc.run_stage(run_id, stage.id)
        flags.update(result.flags)
        if stage.id == "specialist_fanout":
            return


async def test_a_specialist_result_cannot_overwrite_another_and_a_second_run_of_an_item_is_cached() -> None:
    state = await build()
    await drive_through_fanout(state.rig)
    before = await artifacts(state)
    store, run_id = state.rig.store, state.rig.run_id
    forged = before["cardiology"].model_dump(mode="json") | {"agent_id": "neurology"}
    stored, inserted = await store.put_artifact(
        run_id, "specialist", "neurology", "specialist_artifact.v1", "ok", forged
    )
    assert inserted is False and stored.payload["agent_id"] == "neurology"
    assert (await artifacts(state))["neurology"] == before["neurology"], "the first answer is never replaced"
    again = await state.rig.service.run_item(run_id, "specialist_fanout", "cardiology")
    assert again.cached is True and state.calls["cardiology"] == 1, "no second model call"


async def test_one_specialist_failing_does_not_remove_or_replace_the_others() -> None:
    def down(_: int) -> str:
        raise ProviderUnavailableError()

    state = await build({"hepatology": down})
    result = await drive(state.rig)
    found = await artifacts(state)
    assert set(found) == set(IDS), "all 51 have a stored result"
    assert found["hepatology"].status == "unavailable" and found["hepatology"].report is None
    assert {a for a, art in found.items() if art.status == "ok"} == set(IDS) - {"hepatology"}
    assert result["specialist_collect"] == "unavailable" and result["finish"] == "partial"
    assert found["hepatology"].reason_code, "the failure is named, never invented away"


# ── 6-7 and 9-10. validation stays strict; one bounded re-ask ───────────────────────────────────────────
async def test_invalid_references_stay_invalid_after_the_bounded_re_ask_and_no_one_else_is_affected() -> None:
    state = await build({"endocrinology": lambda _: bad_refs_json()})
    await drive(state.rig)
    found = await artifacts(state)
    assert (
        found["endocrinology"].status == "unavailable"
        and found["endocrinology"].reason_code == "invalid_output"
    )
    assert found["endocrinology"].report is None, "the invalid answer is not accepted, repaired or kept"
    assert state.calls["endocrinology"] == 2, "one first answer + exactly one re-ask, never a loop"
    assert sum(1 for art in found.values() if art.status == "ok") == 50


@pytest.mark.parametrize(("retries", "expected_calls"), [(0, 1), (1, 2), (2, 3)])
async def test_the_retry_count_is_bounded_by_the_policy(retries: int, expected_calls: int) -> None:
    state = await build({"urology": lambda _: bad_refs_json()}, retries=retries)
    await drive(state.rig)
    assert state.calls["urology"] == expected_calls
    assert (await artifacts(state))["urology"].reason_code == "invalid_output"


async def test_a_bounded_re_ask_can_correct_an_invalid_answer_for_the_same_specialist() -> None:
    state = await build({"diabetology": lambda n: bad_refs_json() if n == 1 else specialist_json()})
    await drive(state.rig)
    art = (await artifacts(state))["diabetology"]
    assert art.status == "ok" and art.report is not None and art.report.specialist == "diabetology"
    first, second = state.requests["diabetology"]
    assert state.calls["diabetology"] == 2
    assert first.messages[0].content == second.messages[0].content, "same specialist prompt (same role)"
    assert (first.model, first.schema_name) == (second.model, second.schema_name), "same model contract"
    base = first.messages[1].content
    assert base in second.messages[1].content, "same case context and the same allowed reference index"
    extra = second.messages[1].content.replace(base, "")
    assert "CORRECTION" in extra and "unknown_fact_ref" in extra and "question_unknown_ref" in extra
    assert "a fact reference is not a valid link" in extra
    assert "Metformin" not in extra, "the correction names rules and ids, never the rejected statements"


async def test_the_corrected_answer_must_still_pass_the_same_strict_validator() -> None:
    """A re-ask whose second answer is ALSO invalid is rejected: trying again never lowers the bar."""
    state = await build({"nephrology": lambda n: bad_refs_json()}, retries=1)
    await drive(state.rig)
    art = (await artifacts(state))["nephrology"]
    assert art.status == "unavailable" and art.reason_code == "invalid_output"


# ── the reference fix ─────────────────────────────────────────────────────────────────────────────────
async def test_every_specialist_prompt_lists_exactly_the_ids_the_validator_accepts() -> None:
    state = await build()
    await drive(state.rig)
    ctx_art = await state.rig.store.get_artifact(state.rig.run_id, "case_context")
    assert ctx_art is not None
    ctx = CaseContext.model_validate(ctx_art.payload)
    allowed = case_fact_refs(ctx.case)
    assert allowed and {F_MED, F_LAB} <= allowed
    for agent_id, requests in state.requests.items():
        user = requests[0].messages[1].content
        assert "ALLOWED REFERENCES" in user, agent_id
        block = user[user.index("FACT REFERENCES you may put") :]
        listed = set(block.split("\n")[1].split(", "))
        assert listed == allowed, agent_id  # the prompt allows exactly what validation accepts
        assert "QUESTION LINKS" in block and "never a question link" in block
        assert "Never invent, guess or reuse" in block


async def test_the_allowed_reference_text_separates_fact_references_sources_and_question_links() -> None:
    rig = await make_rig()
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "case_context")
    assert art is not None
    case = CaseContext.model_validate(art.payload).case
    text = allowed_references_text(case, ["ref_a", "ref_a", "ref_b"])
    assert "ref_a, ref_b" in text, "source ids are listed once"
    assert "A document id or a page number is NOT a fact reference" in text
    assert "reference is never a question link" in text
    assert ", ".join(sorted(case_fact_refs(case))) != "" and F_MED in text and F_LAB in text


def test_the_correction_note_carries_codes_and_id_shaped_refs_only() -> None:
    from app.agents.validate import Violation

    note = correction_note(
        [Violation("unknown_fact_ref", "f9c7643d_4"), Violation("unknown_source", "Asha Rao has diabetes")]
    )
    assert "unknown_fact_ref (f9c7643d_4)" in note
    assert "Asha" not in note and "diabetes" not in note, "a prose-like ref is never echoed"
    assert note.startswith("Your previous answer was rejected")


async def test_valid_references_pass_validation_and_wrong_ones_fail_it() -> None:
    state = await build()
    await drive(state.rig)
    ctx_art = await state.rig.store.get_artifact(state.rig.run_id, "case_context")
    assert ctx_art is not None
    found = await artifacts(state)
    report_ok = found["cardiology"].report
    assert report_ok is not None
    from app.agents.contracts import SpecialtyInput
    from app.orchestration.service import _selection

    ctx = CaseContext.model_validate(ctx_art.payload)
    payload = SpecialtyInput(
        schema_version="specialty_input.v1",
        run_id=str(state.rig.run_id),
        case=ctx.case,
        routing=_selection("cardiology", "optional", "x"),
        sources=[],
    )
    spec = state.rig.service._reg.spec("cardiology")
    assert errors(validate_specialist_report(report_ok, payload, spec)) == []
    broken = report_ok.model_copy(
        update={"findings": [report_ok.findings[0].model_copy(update={"fact_refs": ["f9c7643d_4"]})]}
    )
    codes = {v.code for v in errors(validate_specialist_report(broken, payload, spec))}
    assert "unknown_fact_ref" in codes


# ── 11. a specialist with nothing to say ────────────────────────────────────────────────────────────────
async def test_an_irrelevant_specialist_returns_a_valid_no_material_concern_answer_that_the_report_states() -> (
    None
):
    state = await build({"dentistry_oral_medicine": lambda _: no_concern_json()})
    result = await drive(state.rig)
    found = await artifacts(state)
    art = found["dentistry_oral_medicine"]
    assert art.status == "ok" and art.report is not None, "it passes every existing validation rule"
    assert is_no_material_concern(art.report) and not art.report.findings and not art.report.questions
    assert not is_no_material_concern(found["cardiology"].report)  # type: ignore[arg-type]
    assert state.calls["dentistry_oral_medicine"] == 1, "no re-ask: an empty answer is a valid one"
    assert result["finish"] == "complete"
    summary_art = await state.rig.store.get_artifact(state.rig.run_id, "run_summary")
    assert summary_art is not None
    summary = RunSummary.model_validate(summary_art.payload)
    assert summary.agents_no_concern == ["dentistry_oral_medicine"]
    assert "dentistry_oral_medicine" in summary.agents_ok and summary.agents_unavailable == []


# ── 8 and 12. the report keeps every perspective apart and says who did what ────────────────────────────
async def test_the_report_distinguishes_completed_unavailable_and_no_concern_perspectives() -> None:
    def down(_: int) -> str:
        raise ProviderUnavailableError()

    state = await build(
        {
            "dentistry_oral_medicine": lambda _: no_concern_json(),
            "ophthalmology": lambda _: no_concern_json(),
            "hepatology": down,
        }
    )
    await drive(state.rig)
    built = await report(state)
    section7 = next(s for s in built.sections if s.number == 7)
    texts = [i.text for i in section7.items]
    counts = next(i for i in section7.items if i.id == "spec_counts")
    assert counts.meta is not None
    assert (counts.meta["asked"], counts.meta["completed"], counts.meta["unable_to_complete"]) == (
        "51",
        "50",
        "1",
    )
    assert counts.meta["discussion_point"] == "48" and counts.meta["no_material_concern"] == "2"
    assert (
        sum(
            int(counts.meta[k])
            for k in (
                "material_concern",
                "discussion_point",
                "needs_information",
                "no_material_concern",
                "unable_to_complete",
            )
            if k in counts.meta
        )
        == 51
    )
    quiet = next(i for i in section7.items if i.id == "spec_quiet")
    assert (
        quiet.meta is not None
        and "Dentistry / Oral Medicine" in quiet.meta["names"]
        and "Ophthalmology" in quiet.meta["names"]
    )
    assert any("could not be completed" in t and "Hepatology" in t for t in texts), (
        "never pretends it completed"
    )
    attributed = {i.meta["by"] for i in section7.items if i.meta and "by" in i.meta}
    assert "Hepatology" not in attributed and "Dentistry / Oral Medicine" not in attributed, (
        "no invented opinion for a perspective with nothing to say or one that did not run"
    )


async def test_the_cross_review_and_synthesis_see_every_perspective_separately() -> None:
    state = await build()
    await drive(state.rig)
    cross_art = await state.rig.store.get_artifact(state.rig.run_id, "cross_review")
    assert cross_art is not None
    cross = CrossReviewData.model_validate(cross_art.payload)
    assert {s.id for s in cross.specialists} == set(IDS)
    claims = await state.rig.store.get_artifact(state.rig.run_id, "verification")
    assert claims is not None
    claim_owners = {c["id"].split("_")[1] for c in claims.payload["claims"] if c["id"].startswith("cl_")}
    assert len(claim_owners) > 1, "claims keep the id of the specialist that made them"
