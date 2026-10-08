"""The in-memory registry and gateway for SANDBOX validation against OpenRouter (see app/ai/providers/openrouter.py).

Nothing here touches registry/models.yaml: the project's registry still knows only the offline fake, GPT-6 Luna
(disabled) and Gemini. The overlay records OpenRouter as `synthetic_test_only` (never verified, synthetic data only),
routes every text task to the free Nemotron model, and keeps `image_analysis` on Gemini so pixels never go to it."""

import copy
from pathlib import Path
from typing import Any

import yaml

from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.provider import Provider
from app.ai.registry import ModelRegistry
from app.ai.usage import InMemoryUsageSink

REGISTRY_FILE = Path(__file__).resolve().parents[2] / "registry" / "models.yaml"
NEMOTRON = "nvidia/nemotron-3-ultra-550b-a55b:free"


def sandbox_registry(model: str = NEMOTRON) -> ModelRegistry:
    raw: dict[str, Any] = copy.deepcopy(yaml.safe_load(REGISTRY_FILE.read_text(encoding="utf-8")))
    raw["providers"]["openrouter"] = {
        "data_handling": {
            "zero_retention": "synthetic_test_only",
            "privacy_status": "unverified",
            "retention_status": "unverified",
            "training_status": "unverified",
            "zdr_status": "unverified",
            "source": "https://openrouter.ai/docs",
            "checked_on": "2026-10-08",
            "notes": "SANDBOX ONLY. Free endpoints may log and train on inputs. Synthetic data only.",
        }
    }
    raw["models"][model] = {
        "provider": "openrouter",
        "enabled": True,
        "priced": False,  # free: no price is invented
        "input_per_mtok_usd": 0,
        "output_per_mtok_usd": 0,
        "max_output_tokens": 4096,
        "pricing": {"currency": None, "pricing_source": None, "verified_at": None},
    }
    raw["routes"]["openrouter"] = {1: model, 2: model, 3: model}
    # every text task follows the active provider (tier N of it); reading images stays on Gemini
    raw["tasks"]["image_analysis"] = [{"provider": "gemini", "tier": 2}]
    return ModelRegistry.from_dict(raw)


def sandbox_gateway(
    openrouter: Provider, gemini: Provider | None = None, *, requests_per_minute: int = 0, concurrent: int = 0
) -> tuple[AIGateway, InMemoryUsageSink]:
    sink = InMemoryUsageSink()
    providers: dict[str, Provider] = {"openrouter": openrouter}
    if gemini is not None:
        providers["gemini"] = gemini
    gateway = AIGateway(
        providers,
        sandbox_registry(),
        default_provider="openrouter",
        config=GatewayConfig(
            data_mode="synthetic_only",
            synthetic_test_opt_in=True,
            requests_per_minute=requests_per_minute,
            max_concurrent_requests=concurrent,
        ),
        sink=sink,
    )
    return gateway, sink


async def sandbox_rig(**kwargs: Any) -> Any:
    """`make_rig` (the offline orchestration rig) with its gateway swapped for the sandbox gateway: every text task is
    served by a scripted provider named `openrouter` (images refused), `image_analysis` by one named `gemini`."""
    from app.agents.registry import SpecialtyRegistry
    from app.ai.providers.fake import FakeProvider
    from tests.orch_support import default_responder, make_rig

    registry = SpecialtyRegistry.from_file()
    rig = await make_rig(registry=registry, enabled=tuple(registry.enabled_ids()), **kwargs)
    responder = default_responder(kwargs.get("responders"))
    text = FakeProvider(responder=responder, name="openrouter")
    text.supports_images = False
    vision = FakeProvider(responder=responder, name="gemini")
    gateway, _ = sandbox_gateway(text, vision)
    rig.service._gw = gateway
    rig.provider = text
    rig.vision = vision  # type: ignore[attr-defined]
    return rig
