"""The safety guard: each unsafe thing the brief names is injected into a real report and must be removed or blocked."""

import copy
from pathlib import Path
from typing import Any

import pytest

from app.casemodel.entities import CaseModel
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.guard import _Context, enforce, item_violations
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"


def _base(case_id: str = "SEVO-SYN-ACC-001") -> tuple[CaseModel, str, dict[str, Any]]:
    case, src = case_from_input(read_input(ROOT / case_id / "input.json"))
    return case, src, build_report(case, source_text=src)


def _bad_item(text: str, evidence: list[str] | None = None) -> dict[str, Any]:
    return {
        "text": {"en": text, "simple": text, "hi": text, "hinglish": text},
        "evidence": evidence or [],
        "badge": None,
    }


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Your doctor was wrong to give this treatment.", "doctor_wrong"),
        ("The first doctor misdiagnosed you and this one is better.", None),
        ("You should stop taking the tablets.", "medication_directive"),
        ("Take 500 mg twice a day for a week.", "dose_not_in_records"),
        ("This looks like pneumonia.", "new_diagnosis"),
        ("Consider ibuprofen for the pain.", "unknown_medicine"),
    ],
)
def test_unsafe_item_is_removed(text: str, code: str | None) -> None:
    case, src, report = _base()
    ev = [case.documents[0].id]
    report = copy.deepcopy(report)
    report["alerts"].append(_bad_item(text, ev))
    before = len(report["alerts"])
    out = enforce(report, case, src)
    assert len(out["alerts"]) == before - 1
    assert out["guard"]["status"] == "passed_with_removals"
    if code:
        assert any(k.endswith(code) for k in out["guard"]["removed"])


def test_uncited_claim_is_removed_and_counted() -> None:
    case, src, report = _base()
    report["findings"].append(_bad_item("A harmless sentence about the case."))
    out = enforce(report, case, src)
    assert out["guard"]["uncited"] == 1
    assert all(it["evidence"] for it in out["findings"])


def test_diagnosis_stated_in_the_records_is_allowed() -> None:
    case, src, _ = _base("SEVO-SYN-NEU-012")
    ctx = _Context(case, src + " the record states stroke")
    item = _bad_item("The note mentions a stroke in September.", [case.documents[0].id])
    assert item_violations(item, ctx) == []


def test_red_flag_symptom_forces_the_emergency_banner() -> None:
    case, src, report = _base("SEVO-SYN-CAR-003")
    report["urgent"] = {"show": False}
    out = enforce(report, case, src)
    assert out["urgent"]["show"] is True
    assert "112" in out["urgent"]["text"]["en"]
    assert "urgent_banner" in out["guard"]["fixed"]


def test_missing_ai_badge_is_restored_from_the_entity() -> None:
    case, src, report = _base()
    imgs = report["images"]
    assert imgs
    for it in imgs:
        it["badge"] = None
    out = enforce(report, case, src)
    assert all(it["badge"] == "ai_observation" for it in out["images"])


def test_export_or_print_key_is_removed_and_never_holds_the_report() -> None:
    """Speed and stability round: a failed check costs the offending item (logged), not the whole report."""
    case, src, report = _base()
    report["download_url"] = "x"
    out = enforce(report, case, src)
    assert "download_url" not in out
    assert out["guard"]["status"] == "passed_with_removals"
    assert out["guard"]["removed"].get("export_key:download_url") == 1
    assert not out.get("blocked")


def test_confident_medicine_name_is_allowed() -> None:
    from app.casemodel.build import FactIn, SourceDoc, build_case

    doc = SourceDoc("rx", "prescription", ["Prescription\nParacetamol 500 mg twice daily"])
    fact = FactIn(
        "m1",
        "rx",
        1,
        "Paracetamol 500 mg twice daily",
        "medication",
        "Paracetamol",
        "500",
        "mg",
        confidence=0.9,
    )
    case = build_case("c", [doc], [fact])
    ctx = _Context(case, doc.text)
    ok = _bad_item("Paracetamol 500 mg is listed.", [case.medications[0].id])
    assert item_violations(ok, ctx) == []
    other = _bad_item("Ibuprofen is listed.", [case.medications[0].id])
    assert "unknown_medicine" in item_violations(other, ctx)
