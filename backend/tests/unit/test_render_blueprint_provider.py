"""The Render blueprint names Gemini (pinned model, synthetic-only) and nothing else as the AI provider."""

from pathlib import Path
from typing import Any

import yaml

BLUEPRINT = Path(__file__).parents[3] / "render.yaml"
REGISTRY = Path(__file__).parents[3] / "registry" / "models.yaml"


def env() -> dict[str, dict[str, Any]]:
    svc = yaml.safe_load(BLUEPRINT.read_text())["services"][0]
    return {e["key"]: e for e in svc["envVars"]}


def test_provider_is_gemini_with_the_registry_model_and_synthetic_only() -> None:
    e = env()
    assert e["ADVISORAI_AI_PROVIDER"]["value"] == "gemini"
    assert e["GEMINI_MODEL"]["value"] == "gemini-3.1-flash-lite"
    assert "gemini-3.1-flash-lite" in REGISTRY.read_text()
    assert e["ADVISORAI_GEMINI_SYNTHETIC_ONLY"]["value"] == "true"
    assert e["ADVISORAI_DATA_MODE"]["value"] == "synthetic_only"


def test_the_key_is_a_dashboard_secret_and_no_other_provider_or_local_url_is_configured() -> None:
    e = env()
    api_keys = [v for k, v in e.items() if k.endswith("API_KEY")]
    assert (
        api_keys
    )  # a provider key is declared, and every one is set by hand in the dashboard, never in the file
    assert all(v.get("sync") is False and "value" not in v for v in api_keys)
    text = " ".join(
        str(v.get("value", "")) for v in e.values()
    ).lower()  # values only; comments may name them
    assert "openrouter" not in text and "localhost" not in text and "127.0.0.1" not in text
    assert e["ADVISORAI_ENVIRONMENT"]["value"] == "production"
