"""Task 7: the ablation script runs offline and shows the shape the hardening promises: the routed plan costs a
fraction of all-51, and the Challenger adds a small cost and one call. Offline (scripted provider)."""

import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.anyio
SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ablation.py"


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


async def test_the_ablation_compares_four_configurations(monkeypatch: pytest.MonkeyPatch) -> None:
    spec = importlib.util.spec_from_file_location("ablation", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("SEVOAI_SPECIALIST_PLAN", "SPECIALIST_SKIP_NO_SIGNAL", "CHALLENGER_ENABLED"):
        monkeypatch.setenv(name, "x")  # restored on exit; the script sets its own values
    from app.core.config import get_settings

    try:
        rows = await mod.main_async()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    by = {r["config"]: r for r in rows}
    assert list(by) == ["all-51", "all-51 + challenger", "routed-5", "routed-5 + challenger"]
    assert by["routed-5"]["specialist_calls"] <= 5 < by["all-51"]["specialist_calls"]
    assert by["routed-5"]["cost_micro_usd"] < by["all-51"]["cost_micro_usd"]
    assert by["routed-5 + challenger"]["calls"] == by["routed-5"]["calls"] + 1
    assert (
        by["routed-5 + challenger"]["challenger_findings"] >= 1 and by["routed-5"]["challenger_findings"] == 0
    )
    assert "routed-5" in mod.markdown(rows)
