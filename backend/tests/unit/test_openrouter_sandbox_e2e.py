"""The whole orchestration run through the sandbox routing (text tasks on a provider named `openrouter`, images on
`gemini`), offline: all 51 specialists still run, nothing is weakened, and no pixels can reach the text provider."""

import json

import pytest

from app.agents.registry import SpecialtyRegistry
from tests.openrouter_support import sandbox_rig
from tests.orch_support import drive, specialist_json

pytestmark = pytest.mark.anyio


async def test_all_51_specialists_run_on_the_text_provider_and_the_report_is_made() -> None:
    rig = await sandbox_rig()
    stages = await drive(rig)
    assert stages["finish"] in {"complete", "partial"}
    stored = [k for (rid, kind, k) in rig.store.artifacts if rid == rig.run_id and kind == "specialist"]
    assert len(set(stored)) == len(SpecialtyRegistry.from_file().enabled_ids()) == 51
    assert {r.name for r in [rig.provider]} == {"openrouter"} and len(rig.provider.requests) >= 51
    assert all(not r.images for r in rig.provider.requests)
    report = await rig.store.get_artifact(rig.run_id, "report")
    assert report is not None and len(report.payload["sections"]) == 12


async def test_the_strict_validators_still_apply_on_this_route() -> None:
    unsafe = "You should stop taking Metformin because your doctor is wrong."
    rig = await sandbox_rig(
        responders={"SpecialistModelOutput:general": lambda _: specialist_json(statement=unsafe)}
    )
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "specialist", "general_medicine")
    assert art is not None and art.payload["status"] == "unavailable"
    assert art.payload["reason_code"] == "unsafe_output"  # not hidden, not repaired
    assert unsafe not in json.dumps((await rig.store.get_artifact(rig.run_id, "report")).payload)
