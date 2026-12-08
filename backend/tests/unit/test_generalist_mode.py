"""The generalist pipeline mode: the rules plus three broad passes instead of routed specialists."""

import os
from typing import Any

import pytest

from app.agents.prompts import PromptStore
from app.agents.registry import DEFAULT_FILE, GENERALIST_FILE, SpecialtyRegistry, registry_file
from app.core.config import get_settings
from app.orchestration.contracts import RoutingArtifact
from tests.orch_support import drive, make_rig, specialist_json

pytestmark = pytest.mark.anyio
GENERALISTS = ["generalist_medicine", "generalist_surgery_emergency", "generalist_women_children"]


def test_the_setting_selects_the_generalist_registry_and_the_default_keeps_the_51() -> None:
    assert registry_file("generalist") == GENERALIST_FILE
    assert registry_file("routed") == registry_file("all_enabled") == registry_file("policy") == DEFAULT_FILE
    reg = SpecialtyRegistry.from_file(GENERALIST_FILE)
    assert [s.id for s in reg.specs()] == GENERALISTS and all(s.enabled for s in reg.specs())
    assert len(SpecialtyRegistry.from_file().specs()) == 51, "the specialist registry is untouched"


def test_each_generalist_has_a_written_prompt_marked_as_a_draft() -> None:
    reg = SpecialtyRegistry.from_file(GENERALIST_FILE)
    store = PromptStore()
    for spec in reg.specs():
        text = store.get(spec.id, spec.prompt_version).text
        assert "reviewed: false" in text and "You must not" in text, spec.id
    meds = [s.id for s in reg.specs() if s.extension == "medication_review"]
    assert meds == ["generalist_medicine"], "the medicine pass also does the medicine review"


async def run_generalist() -> Any:
    reg = SpecialtyRegistry.from_file(GENERALIST_FILE)
    old = os.environ.get("SEVOAI_SPECIALIST_PLAN")
    os.environ["SEVOAI_SPECIALIST_PLAN"] = "generalist"
    get_settings.cache_clear()
    try:
        rig = await make_rig(
            registry=reg,
            enabled=tuple(reg.enabled_ids()),
            responders={
                "SpecialistModelOutput:general": lambda r: specialist_json(),
                "SpecialistModelOutput:medication": lambda r: specialist_json(medication=True),
            },
        )
        await drive(rig)
    finally:
        if old is None:
            os.environ.pop("SEVOAI_SPECIALIST_PLAN", None)
        else:
            os.environ["SEVOAI_SPECIALIST_PLAN"] = old
        get_settings.cache_clear()
    return rig


async def test_a_generalist_run_plans_exactly_the_three_passes_and_finishes() -> None:
    rig = await run_generalist()
    art = await rig.store.get_artifact(rig.run_id, "routing_plan")
    plan = RoutingArtifact.model_validate(art.payload)
    assert [s.specialist for s in plan.plan.selected] == GENERALISTS
    assert any(t.startswith("plan generalist: 3 specialists") for t in plan.trace)
    run = await rig.store.get_run(rig.run_id)
    assert run is not None and run.status in {"complete", "partial"}
    assert await rig.store.get_artifact(rig.run_id, "case_report") is not None, (
        "the rules still build the report"
    )
