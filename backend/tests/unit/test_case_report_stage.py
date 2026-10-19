"""The case_report stage inside the REAL scripted pipeline: the golden fracture packet in, case_report.v3 out."""

import json
from typing import Any

import pytest

from app.core.config import get_settings
from tests.golden_fracture import golden_case
from tests.journey_support import run_case

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


async def _report(monkeypatch: pytest.MonkeyPatch | None = None) -> dict[str, Any]:
    rig, _ = await run_case(golden_case())
    art = next(
        a for (rid, kind, _k), a in rig.store.artifacts.items() if rid == rig.run_id and kind == "case_report"
    )
    return dict(art.payload)


async def test_the_pipeline_stores_a_checked_case_report() -> None:
    report = await _report()
    assert report["schema_version"] == "case_report.v3"
    assert report["guard"]["status"] in ("passed", "passed_with_removals")
    assert report["questions"]["second_opener"].startswith("I have all my records from my current treatment")
    assert report["banner"].startswith("Prepared with Agent Jenny")
    # every claim has a source entity, and the evidence map resolves them
    for name in ("summary", "alerts", "findings", "labs", "gaps"):
        assert all(it["evidence"] for it in report[name]), name
    assert set(report["evidence_map"])


async def test_the_stored_report_has_no_file_export_key() -> None:
    text = json.dumps(await _report()).lower()
    for word in ("pdf", "download", "export", "print_url"):
        assert f'"{word}' not in text


async def test_the_stage_is_skipped_when_the_switch_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEVOAI_CASE_REPORT", "false")
    get_settings.cache_clear()
    try:
        rig, _ = await run_case(golden_case())
        kinds = {kind for (rid, kind, _k) in rig.store.artifacts if rid == rig.run_id}
        assert "case_report" not in kinds
        assert "report" in kinds  # the existing report is untouched
    finally:
        monkeypatch.delenv("SEVOAI_CASE_REPORT")
        get_settings.cache_clear()


async def test_the_fixture_run_shows_every_required_finding_as_a_short_point() -> None:
    """SEVO-SYN-ACC-001 through the real scripted pipeline: the dashboard points the owner asked to still see."""
    report = await _report()
    points = " ".join(b["text"]["simple"] for b in report["bullets"]).lower()
    assert len(report["bullets"]) <= 7
    for needle in (
        "dated before the injury",  # X-ray dated before the accident
        "same person",  # name mismatch
        "3 views",  # report lists 3 views, the picture shows 2
        "no prescription",  # missing prescription
        "no second x-ray",  # no follow-up X-ray
    ):
        assert needle in points, needle
    assert [c["id"] for c in report["cards"]] == ["problem", "status", "discuss", "tests"]
    assert report["lang"] == "en"
    assert any(v["type"] == "bar_compare" for v in report["visuals"])  # 3 vs 2 views as two bars


async def test_the_preview_is_stored_early_and_the_final_report_matches_it() -> None:
    """The report built from the case alone is stored as a preview (the dashboard shows it while the specialists
    run); the stage that follows only collects it, so both hold the same checked content."""
    rig, _ = await run_case(golden_case())
    arts = {kind: a for (rid, kind, _k), a in rig.store.artifacts.items() if rid == rig.run_id}
    assert "case_report_preview" in arts and "case_report" in arts
    preview, final = arts["case_report_preview"].payload, arts["case_report"].payload
    assert preview["bullets"] == final["bullets"] and preview["cards"] == final["cards"]
    assert preview["guard"]["status"] == final["guard"]["status"]
