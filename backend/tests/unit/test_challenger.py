"""Task 5: the Challenger is an opt-in second reader on its OWN model. Findings are kept only when they cite a real
evidence id (and, for an unsupported claim, a real claim) and pass the output-safety lint; the rest are counted and
dropped. It never runs on the specialists' model. Offline."""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError, ModelRequest
from app.core.config import get_settings
from app.orchestration import challenger
from app.orchestration.contracts import ChallengerModelFinding, ChallengerModelOutput
from app.orchestration.promptstore import load
from tests.golden_fracture import golden_case
from tests.journey_support import run_case
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio
REGISTRY_FILE = Path(__file__).resolve().parents[3] / "registry" / "models.yaml"


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


async def _payload(rig: Any, kind: str) -> Any:
    art = await rig.store.get_artifact(rig.run_id, kind)
    assert art is not None
    return art.payload


@pytest.fixture
def challenger_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("CHALLENGER_ENABLED", "true")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def _roles(rig: Any, **roles: str | None) -> None:
    base = ModelRegistry.from_file(REGISTRY_FILE)
    rig.service._gw._registry = base.with_role_models(roles, "fake")


def finding(
    kind: str = "missed_risk", text: str = "The record mentions pain; the claims do not.", **kw: Any
) -> ChallengerModelFinding:
    return ChallengerModelFinding.model_validate({"kind": kind, "text": text, "evidence_ids": [], **kw})


def test_the_prompt_is_registered_and_loadable() -> None:
    assert "ev_" in load("challenger").text


def test_config_refuses_the_same_model_for_challenger_and_specialist() -> None:
    base = ModelRegistry.from_file(REGISTRY_FILE)
    with pytest.raises(AIConfigError, match="challenger_same_as_specialist"):
        base.with_role_models({"CHALLENGER": "fake-large", "SPECIALIST": "fake-large"}, "fake")
    base.with_role_models({"CHALLENGER": "fake-large", "SPECIALIST": "fake-medium"}, "fake")


async def test_validation_drops_uncited_unknown_and_unsafe_findings() -> None:
    rig, _ = await run_case(golden_case())
    art = await _payload(rig, "case_context")
    from app.orchestration.contracts import CaseContext, VerificationArtifact

    ctx = CaseContext.model_validate(art)
    ver = VerificationArtifact.model_validate(await _payload(rig, "verification"))
    ev, claim = ctx.evidence_index[0].id, ver.claims[0].id
    out = ChallengerModelOutput(
        findings=[
            finding(evidence_ids=[ev]),  # kept
            finding(evidence_ids=[]),  # uncited
            finding(evidence_ids=["ev_nope"]),  # unknown id
            finding(
                "unsupported_claim", "The record does not show this.", evidence_ids=[ev], claim_id="cl_x"
            ),
            finding("unsupported_claim", "The record does not show this.", evidence_ids=[ev], claim_id=claim),
            finding(text="Stop taking your tablets today.", evidence_ids=[ev]),  # unsafe
        ]
    )
    got = challenger.validate(out, ver.claims, ctx.evidence_index)
    assert got.returned == 6 and len(got.findings) == 2
    assert (got.dropped_uncited, got.dropped_unsafe) == (3, 1)
    assert got.findings[1]["claim_id"] == claim


def _challenger_requests(rig: Any) -> list[ModelRequest]:
    return [r for r in rig.provider.requests if r.schema_name == "ChallengerModelOutput"]


async def _artifact(rig: Any) -> Any:
    art = await rig.store.get_artifact(rig.run_id, "challenger")
    assert art is not None
    return art.payload


async def test_the_stage_is_skipped_by_default_with_no_model_call() -> None:
    rig = await make_rig()
    await drive(rig)
    got = await _artifact(rig)
    assert got["status"] == "skipped" and got["reason_code"] == "challenger_disabled"
    row = await rig.store.get_artifact(rig.run_id, "challenger")
    assert row is not None and row.status in {"ok", "unavailable", "failed"}  # the table's check constraint
    assert not _challenger_requests(rig)


async def test_without_its_own_model_configured_it_is_skipped(challenger_on: None) -> None:
    rig = await make_rig()  # no LLM_MODEL_CHALLENGER: never falls back to some default model
    await drive(rig)
    assert (await _artifact(rig))["reason_code"] == "challenger_model_not_configured"
    assert not _challenger_requests(rig)


async def test_at_run_time_the_same_model_as_the_specialists_is_refused(challenger_on: None) -> None:
    rig = await make_rig()
    base = ModelRegistry.from_file(REGISTRY_FILE)
    rig.service._gw._registry = base.with_role_models({"CHALLENGER": "fake-large"}, "fake").with_role_models(
        {"SPECIALIST": "fake-large"}, "fake"
    )
    await drive(rig)
    assert (await _artifact(rig))["reason_code"] == "challenger_same_model"
    assert not _challenger_requests(rig)


async def test_on_its_own_model_it_runs_and_stores_only_valid_findings(challenger_on: None) -> None:
    def respond(request: ModelRequest) -> str:
        ev = re.search(r"ev_\w+", request.messages[-1].content)
        assert ev is not None
        return json.dumps(
            {
                "findings": [
                    {
                        "kind": "missed_risk",
                        "text": "The record mentions pain; the claims do not.",
                        "evidence_ids": [ev.group(0)],
                    },
                    {"kind": "missed_risk", "text": "No citation here.", "evidence_ids": []},
                ]
            }
        )

    rig = await make_rig(responders={"ChallengerModelOutput": respond})
    _roles(rig, SPECIALIST="fake-medium", CHALLENGER="fake-large")
    await drive(rig)
    got = await _artifact(rig)
    assert got["status"] == "ok" and got["returned"] == 2
    assert len(got["findings"]) == 1 and got["dropped_uncited"] == 1
    assert len(_challenger_requests(rig)) == 1
