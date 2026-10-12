"""LLM_MODEL_<ROLE>: the deployment names the model per role; the gateway is the only place that resolves it."""

from pathlib import Path

import pytest

from app.ai.registry import ROLE_TASKS, ModelRegistry
from app.ai.types import AIConfigError
from app.core.config import Settings
from tests.ai_support import REGISTRY_FILE


def registry() -> ModelRegistry:
    return ModelRegistry.from_file(Path(REGISTRY_FILE))


def test_a_role_model_replaces_the_route_of_every_task_of_that_role() -> None:
    r = registry().with_role_models({"FINAL": "fake-large"}, "fake")
    for task in ROLE_TASKS["FINAL"]:
        assert [c.spec.id for c in r.candidates(task, "fake", 2)] == ["fake-large"]
    # other roles keep the registry's own route
    assert [c.spec.id for c in r.candidates("specialist", "fake", 2)] == ["fake-medium"]


def test_unset_roles_change_nothing() -> None:
    r = registry().with_role_models({k: None for k in ROLE_TASKS}, "fake")
    assert [c.spec.id for c in r.candidates("review", "fake", 2)] == ["fake-medium"]


@pytest.mark.parametrize(
    ("model", "code"),
    [
        ("not-a-model", "llm_model_final_not_available"),
        ("gpt-6-luna", "llm_model_final_wrong_provider"),  # a real model, but not the active provider's
    ],
)
def test_an_unknown_or_foreign_model_is_a_startup_error_never_a_fallback(model: str, code: str) -> None:
    with pytest.raises(AIConfigError, match=code):
        registry().with_role_models({"FINAL": model}, "fake")


def test_the_variables_are_read_unprefixed_and_prefixed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MODEL_FINAL", "gpt-6-luna")
    monkeypatch.setenv("ADVISORAI_LLM_MODEL_VISION", "gpt-6-luna")
    s = Settings(_env_file=None)
    assert s.llm_model_final == "gpt-6-luna" and s.llm_model_vision == "gpt-6-luna"
    assert s.llm_model_specialist is None


def test_no_model_id_is_hardcoded_outside_the_registry_and_the_adapters() -> None:
    root = Path(__file__).resolve().parents[2] / "app"
    offenders = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "gpt-6-luna" in text or "gemini-3" in text:
            offenders.append(str(path.relative_to(root)))
    assert offenders == []
