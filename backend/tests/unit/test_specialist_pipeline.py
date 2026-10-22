"""The generic pipeline runs ANY registered specialist, at any scale.

Golden cases go through the REAL stages (document text, extraction, structuring, routing, fan-out, collect, evidence
verification, cross-review, clinical review, questions, report) with the offline provider. The scripted provider returns
placeholder wording that cites the record; these tests prove plumbing and contracts, not medical content."""

import json
import shutil
from pathlib import Path

import pytest

from app.agents.contracts import AgentSpec, Trigger
from app.agents.prompts import PromptStore
from app.agents.registry import SpecialtyRegistry
from app.orchestration.contracts import ComparisonModelOutput, SynthesisArtifact
from app.router.contracts import RouterInput
from app.router.router import Router
from app.router.signals import SignalExtractor
from app.router.strategies import RegistryRuleStrategy
from app.schemas.cross_review import CrossReviewData
from tests.docs_support import make_pdf
from tests.orch_support import DOC8, F_LAB, F_SYM, Rig, drive, make_rig, specialist_json
from tests.specialist_support import (
    case_by_id,
    document_for,
    relaxed_reading_policy,
    specialist_responder,
)

pytestmark = pytest.mark.anyio

REPO = Path(__file__).resolve().parents[3]


async def run_golden(case_id: str) -> tuple[Rig, dict[str, str]]:
    spec = case_by_id(case_id)
    lines, facts_json = document_for(spec)
    registry = SpecialtyRegistry.from_file()
    rig = await make_rig(
        responders={"FactsModelOutput": lambda request: facts_json} | specialist_responder(facts_json, DOC8),
        pdf=make_pdf(["\n".join(lines)]),
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        concern=spec["chief"],
        age_years=spec["age"],
        sex=spec["sex"],
        policy=relaxed_reading_policy(),
    )
    return rig, await drive(rig)


async def selected_ids(rig: Rig) -> list[str]:
    routing = await rig.store.get_artifact(rig.run_id, "routing_plan")
    assert routing is not None
    return [s["specialist"] for s in routing.payload["plan"]["selected"]]


async def ok_ids(rig: Rig) -> set[str]:
    return {
        a.key for a in await rig.store.list_artifacts(rig.run_id, "specialist") if a.payload["status"] == "ok"
    }


# ── golden cases through the real pipeline ─────────────────────────────────────────────────────────
GOLDEN_E2E = [
    "cardiac_pci",
    "neuro_headache_mri",
    "neurosurgery_tumour",
    "spine_sciatica",
    "oncology_breast",
    "kidney_stones",
    "child_murmur",
    "gyn_fertility",
    "mental_health",
    "older_polypharmacy",
    "imaging_heavy",
]


@pytest.mark.parametrize("case_id", GOLDEN_E2E)
async def test_a_golden_case_flows_specialist_to_cross_review_to_verification_to_review_to_report(
    case_id: str,
) -> None:
    rig, stages = await run_golden(case_id)
    spec = case_by_id(case_id)
    picked = await selected_ids(rig)
    # the pipeline's own case routed the way the golden file expects (pathology cannot be extracted as its own fact
    # category, so it is not asserted here; the direct-routing tests cover it)
    # The default plan is routed: at most 4 relevant specialists plus Medication Safety (5 in all), so a golden case
    # that expects more than that sees the first few of them, never an unexpected one.
    expected = set(spec["expect_selected"]) - {"pathology", "hematopathology"}
    assert len(picked) <= 5
    assert expected <= set(picked) or (len(picked) == 5 and expected & set(picked))  # trimmed only by the cap
    assert not set(spec.get("expect_absent", [])) & set(picked)
    # every selected specialist ran through the generic path and produced a valid report
    assert await ok_ids(rig) == set(picked)
    assert stages["specialist_fanout"] == "ok" and stages["specialist_collect"] == "ok"
    assert stages["evidence_verification"] == "ok" and stages["interim_review"] == "ok"
    assert stages["cross_review"] == ("ok" if len(picked) >= 2 else "skipped")
    assert stages["personalized_questions"] == "ok" and stages["final_report"] == "ok"
    assert stages["finish"] == "complete"
    synthesis = await rig.store.get_artifact(rig.run_id, "synthesis")
    assert synthesis is not None and SynthesisArtifact.model_validate(synthesis.payload).synthesis.items
    assert await rig.service.final_report(rig.run_id) is not None


async def test_pipeline_routing_equals_direct_registry_routing_over_the_same_case() -> None:
    rig, _ = await run_golden("cardiac_pci")
    ctx = await rig.store.get_artifact(rig.run_id, "case_context")
    assert ctx is not None
    from app.schemas import CaseV1

    case = CaseV1.model_validate(ctx.payload["case"])
    registry, extractor = SpecialtyRegistry.from_file(), SignalExtractor.from_file()
    direct = await Router(registry, [RegistryRuleStrategy(registry, extractor)], max_active_agents=8).route(
        RouterInput(case=case)
    )
    # the pipeline plans the router's own selection, trimmed to the routed default (relevant ones + Medication Safety)
    lean = rig.service._plan_lean(direct, has_medications=bool(case.medications)).plan.selected
    assert [s.specialist for s in lean] == await selected_ids(rig)
    assert set(await selected_ids(rig)) <= {s.specialist for s in direct.plan.selected} | {
        "medication_safety"
    }


# ── scale: 2, 5, 10, 20 and 30 specialists ─────────────────────────────────────────────────────────
def synthetic_registry(n: int) -> SpecialtyRegistry:
    """n unconditional, registry-only specialists: the same generic path with any number of perspectives."""
    specs = [
        AgentSpec(
            id=f"spec_{i:03d}",
            name=f"Spec {i:03d}",
            version="0.1.0",
            tier=2,
            prompt_version=1,
            timeout_s=60,
            enabled=True,
            kind="specialty",
            focus=f"Looks at synthetic area {i:03d}.",
            prompt_mode="shared",
            triggers=[Trigger(signal="always", priority="optional", reason="Added from the registry.")],
        )
        for i in range(1, n + 1)
    ]
    return SpecialtyRegistry(specs)


def varied_responder(request: object) -> str:
    """spec_002 reports a contradiction in the record; spec_003 raises its own missing item; the rest are plain."""
    system = "\n".join(m.content for m in request.messages)  # type: ignore[attr-defined]
    body = json.loads(specialist_json())
    if "synthetic area 002" in system:
        body["contradictions"] = [
            {
                "id": "c1",
                "description": "Two documents give different values for the same item.",
                "between": [F_SYM, F_LAB],
            }
        ]
    if "synthetic area 003" in system:
        body["missing_info"].append(
            {
                "id": "m2",
                "item": "An item only this perspective asked for",
                "why_it_matters": "It would change the picture.",
            }
        )
    return json.dumps(body)


def synthetic_review(request: object) -> str:
    """The reviewer cites the first synthetic specialist's first claim and repeats its statement."""
    return json.dumps(
        {
            "items": [
                {
                    "text": "Metformin 500 mg twice daily is documented for type 2 diabetes.",
                    "kind": "patient_fact",
                    "group": "fact",
                    "confidence": "high",
                    "derived_from": ["cl_spec_001_fd1"],
                }
            ]
        }
    )


@pytest.mark.parametrize("n", [2, 5, 10, 20, 30])
async def test_any_number_of_specialists_flows_through_cross_review_review_report_and_questions(
    n: int,
) -> None:
    rig = await make_rig(
        registry=synthetic_registry(n),
        enabled=tuple(f"spec_{i:03d}" for i in range(1, n + 1)),
        responders={"SpecialistModelOutput:general": varied_responder, "ReviewModelOutput": synthetic_review},
        policy=relaxed_reading_policy(plan="all_enabled", max_active_agents=n, max_parallel_agents=4),
    )
    stages = await drive(rig)
    assert stages["finish"] == "complete" and stages["cross_review"] == "ok"
    assert len(await ok_ids(rig)) == n
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    assert [i.id for i in plan.items] == [f"spec_{i:03d}" for i in range(1, n + 1)] and plan.max_parallel == 4

    cross_art = await rig.store.get_artifact(rig.run_id, "cross_review")
    assert cross_art is not None
    cross = CrossReviewData.model_validate(cross_art.payload)
    assert len(cross.specialists) == n
    relationships = {r.relationship for r in cross.rows}
    # agreement/partial agreement are kept, and so are disagreement, missing information and duplicates
    assert "missing_info" in relationships
    assert {"agreement", "partial"} & relationships
    if n >= 2:
        assert any(
            r.id.startswith("mx_con_spec_002") and r.relationship == "disagreement" for r in cross.rows
        )
    if n >= 3:
        assert any("only this perspective asked for" in r.topic for r in cross.rows)
    # no majority vote: nothing in the rows turns a count of perspectives into a conclusion
    assert all("not a vote" in r.summary for r in cross.rows if r.id.startswith("mx_rec_"))
    assert all(len(r.perspectives) <= n for r in cross.rows)

    # the reviewer was shown the claims of EVERY specialist (and the cross-review rows), in bounded batches
    bodies = [r.messages[-1].content for r in rig.provider.requests if r.schema_name == "ReviewModelOutput"]
    assert bodies and all(len(json.loads(b)["claims"]) <= 30 for b in bodies)
    everything = "\n".join(bodies)
    assert all(f"cl_spec_{i:03d}_fd1" in everything for i in range(1, n + 1))
    assert "mx_" in everything

    report = await rig.service.final_report(rig.run_id)
    assert report is not None and report.sections
    assert stages["personalized_questions"] == "ok"


async def test_a_failed_specialist_does_not_stop_the_others_and_the_run_is_partial() -> None:
    n = 6

    def respond(request: object) -> str:
        system = "\n".join(m.content for m in request.messages)  # type: ignore[attr-defined]
        return "{not json" if "synthetic area 002" in system else specialist_json()

    rig = await make_rig(
        registry=synthetic_registry(n),
        enabled=tuple(f"spec_{i:03d}" for i in range(1, n + 1)),
        responders={"SpecialistModelOutput:general": respond, "ReviewModelOutput": synthetic_review},
        policy=relaxed_reading_policy(plan="all_enabled", max_active_agents=n),
    )
    stages = await drive(rig)
    assert stages["specialist_collect"] == "unavailable" and stages["cross_review"] == "ok"
    assert await ok_ids(rig) == {f"spec_{i:03d}" for i in (1, 3, 4, 5, 6)}
    assert stages["finish"] == "partial"
    down = await rig.store.get_artifact(rig.run_id, "specialist", "spec_002")
    assert down is not None and down.payload["status"] == "unavailable" and down.payload.get("report") is None


async def test_every_specialist_is_billed_once_and_a_resumed_run_does_not_rebill() -> None:
    n = 5
    rig = await make_rig(
        registry=synthetic_registry(n),
        enabled=tuple(f"spec_{i:03d}" for i in range(1, n + 1)),
        responders={"ReviewModelOutput": synthetic_review},
        policy=relaxed_reading_policy(plan="all_enabled", max_active_agents=n),
    )
    await drive(rig)
    calls = {r.node_id for r in rig.usage.records if (r.node_id or "").startswith("agent.")}
    assert calls == {f"agent.spec_{i:03d}" for i in range(1, n + 1)}
    before = len(rig.usage.records)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    for i in range(1, n + 1):  # n8n retries / resumes each item: cached, never billed again
        status, _code, cached = await rig.service._specialist_item(run, None, f"spec_{i:03d}")  # type: ignore[arg-type]
        assert status == "ok" and cached is True
    assert len(rig.usage.records) == before


# ── registry extensibility: specialist #52 with no core change ─────────────────────────────────────
async def test_a_new_specialist_needs_only_a_registry_entry_a_prompt_and_signals(tmp_path: Path) -> None:
    signals = tmp_path / "signals.yaml"
    shipped = (REPO / "registry/signals.yaml").read_text()
    signals.write_text(shipped + "  test_sleep_signal:\n    terms: [sleep study, sleep clinic]\n")
    prompts = tmp_path / "prompts"
    shutil.copytree(
        REPO / "backend/app/agents/prompts", prompts
    )  # the shipped prompts, plus the new one below
    (prompts / "test_sleep_medicine").mkdir(parents=True)
    (prompts / "test_sleep_medicine" / "v1.md").write_text(
        "# Test Sleep Medicine perspective\n\n## Scope\nA made-up perspective used only by this test.\n"
    )
    extractor = SignalExtractor.from_file(signals)
    shipped_registry = SpecialtyRegistry.from_file()
    assert "test_sleep_medicine" not in {
        s.id for s in shipped_registry.specs()
    }  # never in the shipped registry
    sleep = AgentSpec(
        id="test_sleep_medicine",
        name="Test Sleep Medicine",
        version="0.1.0",
        tier=2,
        prompt_version=1,
        timeout_s=60,
        enabled=True,
        kind="specialty",
        focus="Looks at sleep-related findings documented in the case.",
        prompt_mode="file",
        tools=["document_retrieval"],
        evidence_scopes=["general_medicine_guidelines"],
        safety_rules=["Never diagnose a sleep disorder; quote the documented findings only."],
        triggers=[
            Trigger(signal="test_sleep_signal", priority="mandatory", reason="A sleep study is documented.")
        ],
    )
    registry = SpecialtyRegistry([*shipped_registry.specs(), sleep], shipped_registry.catalogs)
    lines = ["Sleep study ordered for night-time symptoms", "Metformin 500 mg twice daily"]
    facts = json.dumps(
        {
            "facts": [
                {
                    "category": "history",
                    "text": lines[0],
                    "confidence": "high",
                    "page": 1,
                    "snippet": lines[0],
                },
                {
                    "category": "medication",
                    "text": "Metformin",
                    "value": "500",
                    "unit": "mg",
                    "confidence": "high",
                    "page": 1,
                    "snippet": lines[1],
                },
            ]
        }
    )
    rig = await make_rig(
        responders={"FactsModelOutput": lambda request: facts} | specialist_responder(facts, DOC8),
        pdf=make_pdf(["\n".join(lines)]),
        registry=registry,
        extractor=extractor,
        enabled=("general_medicine", "medication_safety", "test_sleep_medicine"),
        prompts=PromptStore(prompts),
        policy=relaxed_reading_policy(),
    )
    stages = await drive(rig)
    # 1. the router selects it; 2. the n8n work item carries its id; 3. it runs through the generic path
    assert "test_sleep_medicine" in await selected_ids(rig)
    plan = await rig.service.fanout_plan(rig.run_id, "specialist_fanout")
    assert "test_sleep_medicine" in {i.id for i in plan.items}
    assert stages["specialist_collect"] == "ok" and "test_sleep_medicine" in await ok_ids(rig)
    system = next(
        "\n".join(m.content for m in r.messages)
        for r in rig.provider.requests
        if "Test Sleep Medicine" in "\n".join(m.content for m in r.messages)
    )
    assert "You are an AI, not a doctor" in system and "A made-up perspective" in system
    # 4. cross-review accepts its report; 5. it reaches review and the report
    cross_art = await rig.store.get_artifact(rig.run_id, "cross_review")
    assert cross_art is not None
    assert "test_sleep_medicine" in {
        s.id for s in CrossReviewData.model_validate(cross_art.payload).specialists
    }
    assert stages["finish"] == "complete" and await rig.service.final_report(rig.run_id) is not None
    # 6. no core workflow or engine file had to change: none of them names it
    for path in [*(REPO / "n8n/workflows").glob("*.json"), REPO / "registry/workflows.yaml"]:
        assert "test_sleep_medicine" not in path.read_text()


# ── n8n stays generic ──────────────────────────────────────────────────────────────────────────────
def test_the_n8n_workflows_are_identical_for_any_specialist_set() -> None:
    """The fan-out workflow receives items from the backend plan; its JSON mentions no specialist and no list size."""
    fanout = (REPO / "n8n/workflows/advisorai-20-fanout-stage.json").read_text()
    master = (REPO / "n8n/workflows/advisorai-00-master.json").read_text()
    registry = SpecialtyRegistry.from_file()
    named = [s.id for s in registry.specs() if f'"{s.id}"' in fanout or f'"{s.id}"' in master]
    assert named == []
    assert "plan.items" in fanout or "items" in fanout  # it iterates whatever the plan contains


# ── second opinion over different specialist sets ──────────────────────────────────────────────────
async def test_second_opinion_comparison_does_not_assume_both_runs_used_the_same_specialists() -> None:
    rig_a, _ = await run_golden("cardiac_pci")
    rig_b, _ = await run_golden("neuro_headache_mri")
    assert set(await selected_ids(rig_a)) != set(await selected_ids(rig_b))
    run_b = await rig_b.store.get_run(rig_b.run_id)
    art_b = await rig_b.store.get_artifact(rig_b.run_id, "synthesis")
    assert art_b is not None
    syn = SynthesisArtifact.model_validate(art_b.payload)
    ids = [i.id for i in syn.synthesis.items]

    def row(relationship: str, a: str, b: str, ev: list[str]) -> dict[str, object]:
        return {
            "topic": "The documented finding",
            "opinion_a": a,
            "opinion_b": b,
            "evidence_a": ev,
            "evidence_b": ev,
            "relationship": relationship,
            "item_ids": ids[:1],
        }

    output = ComparisonModelOutput.model_validate(
        {
            "rows": [
                row(
                    "agreement",
                    "The first opinion describes the finding.",
                    "The second opinion describes it too.",
                    [],
                ),
                row(
                    "differs",
                    "The first opinion words it one way.",
                    "The second opinion words it another way.",
                    ids[:1],
                ),
                row(
                    "new_info",
                    "Not mentioned in the first opinion.",
                    "The second opinion adds a new result.",
                    ids[:1],
                ),
                row(
                    "unresolved",
                    "Doctor A is right and you should switch treatment.",
                    "Doctor B is wrong.",
                    ids[:1],
                ),
            ],
            "next_questions": [
                {
                    "audience": "current_doctor",
                    "priority": 1,
                    "category": "treatment",
                    "text": "Which result explains the difference?",
                    "trigger_kind": "treatment",
                    "linked_item_ids": ids[:1],
                }
            ],
        }
    )
    comparison, dropped = await rig_b.service.comparison_for(run_b, "First opinion", "Second opinion", output)  # type: ignore[arg-type]
    relationships = [r.relationship for r in comparison.rows]
    assert (
        "differs" in relationships and "new_info" in relationships
    )  # differences and new information are kept
    assert (
        "agreement" not in relationships and dropped.get("agreement_downgraded") == 1
    )  # never more settled than the evidence
    assert dropped.get("unsafe_text") == 1  # a verdict ("Doctor A is right", "switch treatment") is dropped
    text = " ".join(f"{r.opinion_a} {r.opinion_b}" for r in comparison.rows).lower()
    assert "is right" not in text and "is wrong" not in text and "switch" not in text


# ── execution-time capability enforcement (defense in depth behind the routing guardrail) ───────────
async def test_execution_refuses_a_planned_specialist_below_the_current_minimum_capability() -> None:
    from app.orchestration.policy import Specialists

    rig = await make_rig(policy=relaxed_reading_policy())
    await drive(rig)
    assert "general_medicine" in await selected_ids(rig)  # it is in the stored routing plan
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    service = rig.service

    # Sufficient capability (shipped minimum is `structural`): execution continues unchanged and calls the gateway.
    calls = len(rig.provider.requests)
    ok = await service._execute_agent(run, "general_medicine", "mandatory", "Selected for this test.")
    assert ok.status == "ok" and ok.report is not None
    assert len(rig.provider.requests) > calls

    # The policy is raised after the plan was made: the specialist is `structural`, now below the minimum.
    service._policy = service._policy.model_copy(
        update={"specialists": Specialists(minimum_capability_status="benchmarked")}
    )
    calls, billed = len(rig.provider.requests), len(rig.usage.records)
    refused = await service._execute_agent(run, "general_medicine", "mandatory", "Selected for this test.")
    assert refused.status == "unavailable" and refused.reason_code == "capability_below_minimum"
    assert refused.report is None
    assert len(rig.provider.requests) == calls and len(rig.usage.records) == billed  # gateway never called
