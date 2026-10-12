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
    assert report["questions"]["second_opener"].startswith("I have the full records of my treatment so far")
    assert report["banner"].startswith("Demo / Prototype")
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
