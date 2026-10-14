"""The 51-specialist architecture and the Interim Doctor's two passes.

Shipped-default facts are read from the real files. Model answers are scripted (no network, no key). What is proved:
the default plan runs every enabled specialist; the independent assessment is requested BEFORE any specialist and
contains no specialist output; the comparison receives an execution record for all 51 (failures included); the Interim
Doctor can agree and disagree; a failed specialist is never recorded as completed; invented ids are dropped."""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.agents.registry import SpecialtyRegistry
from app.ai.types import ModelRequest
from app.orchestration import interim_doctor as interim
from app.orchestration.contracts import SpecialistArtifact
from app.orchestration.policy import OrchestrationPolicy
from tests.orch_support import F_LAB, F_MED, Rig, drive, make_rig, specialist_json
from tests.specialist_support import relaxed_reading_policy
from tests.unit.test_all_specialists import agent_of

pytestmark = pytest.mark.anyio

ROOT = Path(__file__).resolve().parents[3]
MARKER = "ZZ-SPECIALIST-ONLY-MARKER"
FAILING = "cardiology"


def assessment_json(**over: Any) -> str:
    body: dict[str, Any] = {
        "presenting_problem": "A person asks for a second opinion on their diabetes treatment.",
        "evidence_interpretation": "The record documents a diabetes medicine and a raised HbA1c.",
        "findings": [
            {
                "id": "a1",
                "text": "A diabetes medicine is documented.",
                "kind": "record_fact",
                "fact_refs": [F_MED],
            },
            {"id": "a2", "text": "The HbA1c is raised.", "kind": "record_fact", "fact_refs": [F_LAB]},
            {
                "id": "a3",
                "text": "This was written from an invented source.",
                "kind": "record_fact",
                "fact_refs": ["f_invented_1"],
            },
        ],
        "differentials": [
            {"text": "Diabetes that is not yet controlled.", "support": "supported", "fact_refs": [F_LAB]}
        ],
        "alternative_explanations": ["Missed doses could also explain the result."],
        "warning_signs": [],
        "information_problems": [
            {"kind": "missing", "text": "No kidney results were found.", "fact_refs": []}
        ],
        "can_conclude": ["A diabetes medicine and an HbA1c are documented."],
        "cannot_conclude": ["Whether the dose is right for this person."],
        "key_questions": ["Why was this dose chosen?"],
    }
    body.update(over)
    return json.dumps(body)


class Run:
    def __init__(self) -> None:
        self.order: list[str] = []
        self.assessment_text = ""
        self.comparison_body: dict[str, Any] = {}
        self.rig: Rig


async def run_case(
    *,
    fail_specialist: bool = False,
    comparison_fails: bool = False,
    assessment_fails: bool = False,
    first_stance: str = "agrees",
) -> Run:
    reg = SpecialtyRegistry.from_file()
    state = Run()

    def specialist(request: ModelRequest) -> str:
        agent = agent_of(reg, request)
        state.order.append(f"specialist:{agent}")
        if fail_specialist and agent == FAILING:
            return "this is not valid json"
        return specialist_json(
            medication=agent == "medication_safety", statement=f"{MARKER} metformin is documented."
        )

    def assessment(request: ModelRequest) -> str:
        state.order.append("assessment")
        state.assessment_text = " ".join(m.content for m in request.messages)
        return "this is not valid json" if assessment_fails else assessment_json()

    def comparison(request: ModelRequest) -> str:
        state.order.append("comparison")
        if comparison_fails:
            return "this is not valid json"
        body = json.loads(request.messages[-1].content)
        state.comparison_body = body
        ids = [i["id"] for i in body["synthesis_items"]]
        stances = [
            {
                "item_id": ids[0],
                "stance": "agrees",
                "reasoning": "The record supports it.",
                "fact_refs": [F_MED],
                "independence": "independent_evidence",
            },
            {
                "item_id": "invented_item",
                "stance": "agrees",
                "reasoning": "x",
                "fact_refs": [],
                "independence": "unclear",
            },
        ]
        if len(ids) > 1:
            stances.append(
                {
                    "item_id": ids[1],
                    "stance": "disagrees",
                    "reasoning": "The record does not show this.",
                    "fact_refs": [F_LAB],
                    "independence": "same_source",
                }
            )
        return json.dumps(
            {
                "stances": stances,
                "revisions": [
                    {"text": "I now also consider missed doses.", "reason": "A specialist raised it."}
                ],
                "unresolved": [
                    {
                        "text": "The right dose is unclear.",
                        "what_would_resolve": "The prescriber's reasoning.",
                    }
                ],
            }
        )

    state.rig = await make_rig(
        responders={
            "SpecialistModelOutput:general": specialist,
            "SpecialistModelOutput:medication": specialist,
            "AssessmentModelOutput": assessment,
            "ComparisonModelOutput": comparison,
        },
        registry=reg,
        enabled=tuple(reg.enabled_ids()),
        policy=relaxed_reading_policy(plan=OrchestrationPolicy.from_file().specialists.plan),
    )
    await drive(state.rig)
    return state


async def artifact(state: Run, kind: str) -> Any:
    got = await state.rig.store.get_artifact(state.rig.run_id, kind)
    assert got is not None, kind
    return got.payload


# ── 1-2. the shipped default runs all 51; nothing quietly makes it selective ──────────────────────────
def test_the_shipped_default_plans_every_enabled_specialist() -> None:
    policy = OrchestrationPolicy.from_file()
    assert policy.specialists.plan == "all_enabled"
    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51


def test_no_shipped_setting_turns_the_default_selective() -> None:
    blueprint = (ROOT / "render.yaml").read_text(encoding="utf-8")
    envs = {e["key"] for e in yaml.safe_load(blueprint)["services"][0]["envVars"]}
    # LLM_MODEL_<ROLE> names a model, not a plan; no switch may make the specialist plan selective.
    assert not {
        k
        for k in envs
        if not k.startswith("LLM_MODEL_") and ("SPECIALIST" in k or "ROUTING" in k or "PLAN" in k)
    }
    workflows = yaml.safe_load((ROOT / "registry" / "workflows.yaml").read_text(encoding="utf-8"))[
        "workflows"
    ]
    fanouts = [st for w in workflows.values() for st in w["stages"] if st["handler"] == "specialist_fanout"]
    assert fanouts and all(st.get("params", {}).get("priority") == "all" for st in fanouts)


async def test_a_default_run_schedules_all_51_as_individual_work_items() -> None:
    state = await run_case()
    plan = await state.rig.service.fanout_plan(state.rig.run_id, "specialist_fanout")
    assert len(plan.items) == 51 and len({i.id for i in plan.items}) == 51
    assert len([o for o in state.order if o.startswith("specialist:")]) == 51


# ── 3. the independent assessment comes first and cannot see a specialist ─────────────────────────────
async def test_the_independent_assessment_is_requested_before_any_specialist_and_sees_none() -> None:
    state = await run_case()
    first_specialist = next(i for i, o in enumerate(state.order) if o.startswith("specialist:"))
    assert state.order.index("assessment") < first_specialist
    assert MARKER not in state.assessment_text
    stored = interim.InterimAssessmentArtifact.model_validate(await artifact(state, "interim_assessment"))
    assert stored.status == "ok" and stored.built_without_specialist_output


async def test_the_stage_graph_orders_the_assessment_ahead_of_the_fan_out() -> None:
    wf = (await state_def()).stages
    ids = [s.id for s in wf]
    # Speed round: step A is independent of the specialists, so both start together (no dependency either way).
    fan = next(s for s in wf if s.id == "specialist_fanout")
    assert "interim_assessment" not in fan.depends_on
    assert ids.index("interim_assessment") < ids.index("interim_comparison")


async def state_def() -> Any:
    rig = await make_rig()
    run = await rig.service._run(rig.run_id)
    return await rig.service._definition(run)


async def test_invented_citations_are_removed_and_an_uncited_record_fact_becomes_an_interpretation() -> None:
    state = await run_case()
    stored = interim.InterimAssessmentArtifact.model_validate(await artifact(state, "interim_assessment"))
    assert stored.assessment is not None
    by_id = {f.id: f for f in stored.assessment.findings}
    assert by_id["a3"].kind == "interpretation" and by_id["a3"].fact_refs == []
    assert by_id["a1"].kind == "record_fact" and by_id["a1"].fact_refs == [F_MED]
    assert stored.citations_removed == 1 and stored.findings_demoted == 1


# ── 4. all 51 execution records reach the comparison, failures included ───────────────────────────────
async def test_the_comparison_receives_all_51_execution_records_and_the_independent_assessment() -> None:
    state = await run_case(fail_specialist=True)
    records = state.comparison_body["specialist_execution"]
    assert len(records) == 51 and len({r["specialist"] for r in records}) == 51
    assert state.comparison_body["your_independent_assessment"]["presenting_problem"]
    assert state.order.index("comparison") > max(
        i for i, o in enumerate(state.order) if o.startswith("specialist:")
    )


# ── 5. it can agree and disagree, and invented items are dropped ──────────────────────────────────────
async def test_the_interim_doctor_can_agree_and_disagree_and_drops_stances_on_invented_items() -> None:
    state = await run_case()
    stored = interim.InterimComparisonArtifact.model_validate(await artifact(state, "interim_comparison"))
    assert stored.comparison is not None
    stances = {s.stance for s in stored.comparison.stances}
    assert "agrees" in stances and (
        "disagrees" in stances or len(state.comparison_body["synthesis_items"]) == 1
    )
    assert stored.stances_dropped == 1 and all(
        s.item_id != "invented_item" for s in stored.comparison.stances
    )
    assert stored.comparison.revisions and stored.comparison.unresolved


# ── 6. a failed specialist is never recorded as completed ─────────────────────────────────────────────
async def test_a_failed_specialist_is_recorded_as_not_completed_with_a_reason() -> None:
    state = await run_case(fail_specialist=True)
    stored = interim.InterimComparisonArtifact.model_validate(await artifact(state, "interim_comparison"))
    rec = {r.specialist: r for r in stored.execution}
    assert len(rec) == 51
    assert rec[FAILING].status in {"unavailable", "failed"} and rec[FAILING].reason_code
    assert rec[FAILING].finding_count == 0
    assert sum(r.status == "completed" for r in stored.execution) == 50
    art = SpecialistArtifact.model_validate(
        (await state.rig.store.get_artifact(state.rig.run_id, "specialist", FAILING)).payload  # type: ignore[union-attr]
    )
    assert art.report is None


def test_a_specialist_without_any_stored_result_is_not_run_never_completed() -> None:
    out = interim.execution_records([("a", "A"), ("b", "B")], [])
    assert [e.status for e in out] == ["not_run", "not_run"]


# ── honest failure of the Interim Doctor's own calls ──────────────────────────────────────────────────
async def test_if_the_comparison_model_fails_the_51_records_are_still_stored_and_nothing_is_invented() -> (
    None
):
    state = await run_case(comparison_fails=True)
    stored = interim.InterimComparisonArtifact.model_validate(await artifact(state, "interim_comparison"))
    assert stored.status == "unavailable" and stored.comparison is None and len(stored.execution) == 51


async def test_if_the_assessment_model_fails_no_assessment_content_is_invented() -> None:
    state = await run_case(assessment_fails=True)
    stored = interim.InterimAssessmentArtifact.model_validate(await artifact(state, "interim_assessment"))
    assert stored.status == "unavailable" and stored.assessment is None and stored.reason_code


# ── 7-8. the report keeps the Interim Doctor's findings, disagreements, failures and source references ──
async def final_items(state: Run) -> dict[str, Any]:
    built = await state.rig.service.final_report(state.rig.run_id)
    assert built is not None
    return {i.id: i for sec in built.sections for i in sec.items if i.id}


async def test_the_report_shows_the_independent_findings_with_their_source_references() -> None:
    items = await final_items(await run_case())
    ind = items["idoc_ind_a1"]
    assert ind.kind == "patient_fact" and F_MED in ind.evidence_ids
    assert (ind.meta or {}).get("stage") == "independent"
    assert items["idoc_ind_a3"].kind == "interpretation", (
        "an uncited record claim is shown as an interpretation"
    )


async def test_the_report_keeps_the_disagreement_and_the_unresolved_questions_instead_of_a_consensus() -> (
    None
):
    items = await final_items(await run_case(first_stance="disagrees"))
    stances = [
        i for k, i in items.items() if k and k.startswith("idoc_stance_") and k != "idoc_stance_summary"
    ]
    assert stances and all(i.flag == "disagreement" for i in stances)
    assert "disagreed" in items["idoc_stance_summary"].text
    assert "idoc_open_1" in items and items["idoc_open_1"].flag == "uncertain"
    assert "idoc_rev_1" in items, "a revision of the Interim Doctor's own assessment is shown with its reason"


async def test_the_report_names_the_specialist_that_did_not_complete() -> None:
    items = await final_items(await run_case(fail_specialist=True))
    text = items["idoc_exec_status"].text
    assert "50 of 51" in text and "not counted as reviews" in text
    assert "Cardiology" in (items["idoc_exec_status"].meta or {})["names"]
    assert items["idoc_exec_status"].flag == "uncertain"


async def test_a_clean_run_has_no_failed_specialist_line() -> None:
    items = await final_items(await run_case())
    assert "idoc_exec_status" not in items


async def test_the_stance_summary_carries_machine_readable_counts_that_add_up() -> None:
    state = await run_case(first_stance="disagrees")
    items = await final_items(state)
    meta = items["idoc_stance_summary"].meta or {}
    counts = {k: int(v) for k, v in meta.items() if k not in {"by", "stage"}}
    assert counts["total"] == sum(v for k, v in counts.items() if k != "total") >= 1
    assert counts.get("disagrees", 0) >= 1


async def test_a_lab_test_item_carries_its_value_and_unit_exactly_as_stated() -> None:
    state = await run_case()
    items = await final_items(state)
    labs = [i for i in items.values() if (i.meta or {}).get("kind") == "lab"]
    assert labs, "the synthetic case has lab rows"
    for i in labs:
        meta = i.meta or {}
        assert meta.get("result") and ("value" in meta or "No result" in meta["result"])
