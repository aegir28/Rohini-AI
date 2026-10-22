"""Registry-driven routing over the 51-specialist library, scored on the synthetic golden cases.

These prove the router selects relevant perspectives from the WHOLE registry by configuration (signals, triggers, cap),
not from a list in code. The signal vocabularies are starter_unreviewed (registry/signals.yaml): a pass here means the
starter vocabulary behaves as designed on invented cases, not that routing is clinically validated."""

import re
from pathlib import Path
from typing import Any, get_args

import pytest

from app.agents.contracts import CaseSection, SpecialtyGroup, Trigger
from app.agents.registry import SpecialtyRegistry
from app.orchestration.policy import OrchestrationPolicy
from app.router.contracts import RouterInput, RoutingError
from app.router.guardrails import MinimumCapabilityGuardrail, RequireReasonGuardrail
from app.router.router import DEFAULT_MAX_ACTIVE_AGENTS, Router
from app.router.signals import SignalExtractor
from app.router.strategies import RegistryRuleStrategy
from tests.specialist_support import build_case, load_cases

pytestmark = pytest.mark.anyio

REPO = Path(__file__).resolve().parents[3]
REGISTRY = SpecialtyRegistry.from_file()
EXTRACTOR = SignalExtractor.from_file()
POLICY = OrchestrationPolicy.from_file()
CASES = load_cases()


def router(registry: SpecialtyRegistry = REGISTRY, cap: int | None = None, *guardrails: object) -> Router:
    return Router(
        registry,
        [RegistryRuleStrategy(registry, EXTRACTOR)],
        [RequireReasonGuardrail(), *guardrails],  # type: ignore[list-item]
        max_active_agents=cap or POLICY.limits.max_active_agents,
    )


async def selected(case_id: str, **kw: object) -> list[str]:
    spec = next(c for c in CASES if c["id"] == case_id)
    decision = await router(**kw).route(RouterInput(case=build_case(spec)))  # type: ignore[arg-type]
    return [s.specialist for s in decision.plan.selected]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
async def test_golden_case_selects_the_expected_perspectives_and_not_the_irrelevant(
    case: dict[str, Any],
) -> None:
    decision = await router().route(RouterInput(case=build_case(case)))
    picked = {s.specialist for s in decision.plan.selected}
    assert set(case["expect_selected"]) <= picked, (picked, case["expect_selected"])
    assert not picked & set(case.get("expect_absent", [])), picked
    assert 1 <= len(picked) <= POLICY.limits.max_active_agents
    assert "general_medicine" in picked  # the baseline perspective is always present
    # every selection explains itself, and the explanation carries counts, never case words
    texts = [x for x in (case["chief"], *case.get("symptoms", []), *case.get("diagnoses", [])) if len(x) > 12]
    for sel in decision.plan.selected:
        assert sel.reason.strip()
        assert not any(text.lower() in sel.reason.lower() for text in texts)


async def test_the_router_does_not_activate_the_whole_library_for_ordinary_cases() -> None:
    sizes = [len(await selected(c["id"])) for c in CASES]
    assert max(sizes) <= POLICY.limits.max_active_agents < len(REGISTRY.specs())
    assert sum(sizes) / len(sizes) < 6  # most cases involve a handful of perspectives, not dozens


async def test_the_examples_in_the_brief_route_as_described() -> None:
    cardiac = await selected("cardiac_pci")
    assert {"general_medicine", "cardiology", "interventional_cardiology", "medication_safety"} <= set(
        cardiac
    )
    neuro = await selected("neuro_headache_mri")
    assert {"general_medicine", "neurology", "neuro_radiology"} <= set(neuro) and "neurosurgery" not in neuro
    tumour = await selected("neurosurgery_tumour")
    assert {"neurology", "neurosurgery", "neuro_radiology"} <= set(tumour)
    assert {"orthopedics", "spine_surgery"} <= set(await selected("spine_sciatica"))
    assert {"orthopedics", "sports_medicine"} <= set(await selected("sports_acl"))
    assert "rheumatology" in await selected("rheumatology_arthritis")
    cancer = await selected("oncology_breast")
    assert {"medical_oncology", "surgical_oncology", "radiation_oncology"} <= set(cancer)
    assert "hematology" in await selected("hematology_anemia")
    assert {"nephrology", "urology"} <= set(await selected("kidney_stones"))
    assert {"obstetrics"} <= set(await selected("pregnancy_antenatal"))
    assert {"gynecology", "reproductive_medicine"} <= set(await selected("gyn_fertility"))
    child = await selected("child_murmur")
    assert {"pediatrics", "pediatric_cardiology"} <= set(child) and "pediatric_surgery" not in child
    imaging = await selected("imaging_heavy")
    assert {"radiology", "orthopedics"} <= set(imaging)
    meds = await selected("older_polypharmacy")
    assert {"medication_safety", "geriatrics"} <= set(meds)


async def test_a_sub_specialty_needs_all_of_its_signals() -> None:
    """Spine surgery needs a spine finding AND a proposed operation; neither alone selects it."""
    spec = next(c for c in CASES if c["id"] == "spine_sciatica")
    no_surgery = {
        **spec,
        "chief": "What is causing my sciatica?",
        "proposed_procedure": [],
        "recommendations": [],
    }
    with_surgery = spec
    assert "spine_surgery" not in await _route(no_surgery)
    assert "spine_surgery" in await _route(with_surgery)
    # a surgical-oncology proposal needs a cancer finding too: the same operation word alone is not enough
    benign = {**spec, "proposed_procedure": ["Lumpectomy"], "symptoms": ["Low back pain"]}
    assert "surgical_oncology" not in await _route(benign)


async def _route(spec: dict[str, Any]) -> list[str]:
    decision = await router().route(RouterInput(case=build_case(spec)))
    return [s.specialist for s in decision.plan.selected]


async def test_the_cap_is_configuration_not_a_constant() -> None:
    spec = next(c for c in CASES if c["id"] == "cardiac_pci")
    full = await _route(spec)
    assert len(full) == 4
    capped = await router(cap=3).route(RouterInput(case=build_case(spec)))
    assert len(capped.plan.selected) == 3
    # the mandatory ones are kept and the optional one the cap cannot hold is explained, not silently lost
    assert any("active-agent limit" in n.why for n in capped.plan.not_selected)
    assert DEFAULT_MAX_ACTIVE_AGENTS != 5 and POLICY.limits.max_active_agents == 8
    # a different cap in the policy file reaches the router through the service, not through code
    assert (
        OrchestrationPolicy.model_validate(
            POLICY.model_dump() | {"limits": POLICY.limits.model_dump() | {"max_active_agents": 20}}
        ).limits.max_active_agents
        == 20
    )


async def test_more_mandatory_perspectives_than_the_cap_fails_loudly_never_drops_one_silently() -> None:
    spec = next(c for c in CASES if c["id"] == "cardiac_pci")
    with pytest.raises(RoutingError, match="too_many_mandatory"):
        await router(cap=2).route(RouterInput(case=build_case(spec)))


async def test_when_the_cap_binds_the_best_supported_optional_perspectives_are_kept() -> None:
    """Optional candidates are ranked by how many mentions support them, not by registry order."""
    case = build_case(
        {
            "id": "ranking",
            "age": 50,
            "sex": "F",
            "chief": "Question about several areas.",
            "symptoms": ["Hearing loss", "Blurred vision", "Blurred vision", "Dry eye", "Floaters"],
        }
    )
    registry = REGISTRY.with_enabled({"general_medicine", "ent", "ophthalmology"})
    both = await router(registry).route(RouterInput(case=case))
    assert {s.specialist for s in both.plan.selected} == {"general_medicine", "ent", "ophthalmology"}
    optional = [
        REGISTRY.spec(i).model_copy(
            update={
                "triggers": [
                    Trigger(signal=t.signal, priority="optional", reason=t.reason)
                    for t in REGISTRY.spec(i).triggers
                ]
            }
        )
        for i in ("ent", "ophthalmology")
    ]
    reg2 = SpecialtyRegistry([REGISTRY.spec("general_medicine"), *optional])
    one = await router(reg2, cap=2).route(RouterInput(case=case))
    assert [s.specialist for s in one.plan.selected] == ["general_medicine", "ophthalmology"]


async def test_a_minimum_capability_status_removes_unreviewed_specialists_with_no_code_change() -> None:
    spec = next(c for c in CASES if c["id"] == "cardiac_pci")
    guard = MinimumCapabilityGuardrail(REGISTRY, "benchmarked")
    decision = await router(REGISTRY, None, guard).route(RouterInput(case=build_case(spec)))
    assert decision.plan.selected == []  # all 51 are structural, so none may be consulted at this level
    assert all("capability status below benchmarked" in n.why for n in decision.plan.not_selected)
    reviewed = SpecialtyRegistry(
        [
            s.model_copy(
                update={"capability_status": "benchmarked" if s.id == "cardiology" else s.capability_status}
            )
            for s in REGISTRY.specs()
        ]
    )
    picked = await router(reviewed, None, MinimumCapabilityGuardrail(reviewed, "benchmarked")).route(
        RouterInput(case=build_case(spec))
    )
    assert [s.specialist for s in picked.plan.selected] == ["cardiology"]


async def test_the_shipped_policy_minimum_is_structural_and_is_validated() -> None:
    assert POLICY.specialists.minimum_capability_status == "structural"
    with pytest.raises(ValueError):
        MinimumCapabilityGuardrail(REGISTRY, "expert")


async def test_a_disabled_specialist_is_never_selected_even_when_its_signals_fire() -> None:
    registry = REGISTRY.with_enabled(set(REGISTRY.enabled_ids()) - {"cardiology"})
    spec = next(c for c in CASES if c["id"] == "cardiac_pci")
    decision = await router(registry).route(RouterInput(case=build_case(spec)))
    assert "cardiology" not in {s.specialist for s in decision.plan.selected}


# ── no specialty is named in code ──────────────────────────────────────────────────────────────────
def test_no_core_code_or_workflow_names_a_specialist() -> None:
    # A few ids are also ordinary words that core code legitimately uses for something else (a specialty GROUP, a
    # case SECTION, a fact CATEGORY). Those are excluded; every other id must appear nowhere in core code.
    ordinary = set(get_args(SpecialtyGroup)) | set(get_args(CaseSection)) | {"allergy"}
    ids = [s.id for s in REGISTRY.specs() if s.id not in ordinary]
    pattern = re.compile(r"[\"'](" + "|".join(map(re.escape, ids)) + r")[\"']")
    scanned = [
        *(REPO / "backend/app/router").glob("*.py"),
        *(REPO / "backend/app/orchestration").glob("*.py"),
        *(REPO / "backend/app/agents").glob("*.py"),
        REPO / "n8n/tools/generate_workflows.py",
        *(REPO / "n8n/workflows").glob("*.json"),
        REPO / "registry/workflows.yaml",
        REPO / "registry/orchestration.yaml",
    ]
    offenders = {
        p.name: pattern.findall(p.read_text(encoding="utf-8"))
        for p in scanned
        if pattern.search(p.read_text(encoding="utf-8"))
    }
    assert offenders == {}


def test_no_fixed_five_specialist_assumption_remains() -> None:
    forbidden = re.compile(r"REQUIRED_SPECIALTIES|max_active_agents\s*(?::\s*int\s*)?=\s*5\b|\[:5\]")
    hits = [
        str(p.relative_to(REPO))
        for p in (REPO / "backend/app").rglob("*.py")
        if forbidden.search(p.read_text(encoding="utf-8"))
    ]
    assert hits == []
