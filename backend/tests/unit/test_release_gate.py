"""The real-patient launch gate fails closed. No provider call, no database; reads the shipped checklist."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.core.config import Settings
from app.core.release_gate import STATUSES, blockers, load


def write(tmp_path: Path, data: object) -> Path:
    p = tmp_path / "gates.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    return p


def good() -> dict[str, Any]:
    return {
        "owner_approval": {"approved": True, "approver": "A. Owner", "date": "2026-12-01"},
        "gates": [{"id": "g1", "status": "PASS_WITH_EVIDENCE", "evidence": "doc-123"}],
    }


def test_the_shipped_checklist_is_closed_and_every_status_is_valid() -> None:
    found = blockers()
    assert found, "the shipped checklist must NOT open the real-patient gate"
    data = load()
    assert data is not None
    assert {g["status"] for g in data["gates"]} <= set(STATUSES)
    assert "owner_approval_missing" in found
    assert "release_gate_open:openai_zdr_approved" in found


def test_a_complete_checklist_with_owner_approval_is_the_only_thing_that_opens_it(tmp_path: Path) -> None:
    assert blockers(write(tmp_path, good())) == []


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda d: d["gates"][0].update(status="BLOCKED"), "release_gate_open:g1"),
        (lambda d: d["gates"][0].update(status="NOT_TESTED"), "release_gate_open:g1"),
        (lambda d: d["gates"][0].update(evidence=""), "release_gate_no_evidence:g1"),
        (lambda d: d["gates"][0].update(status="LGTM"), "release_gate_status_invalid:g1"),
        (lambda d: d["owner_approval"].update(approved=False), "owner_approval_missing"),
        (lambda d: d["owner_approval"].update(approver=""), "owner_approval_missing"),
        (lambda d: d["owner_approval"].update(date=""), "owner_approval_missing"),
        (lambda d: d.update(gates=[]), "release_gates_missing"),
    ],
)
def test_any_incomplete_gate_or_missing_approval_keeps_it_closed(
    tmp_path: Path, mutate: Callable[[dict[str, Any]], object], code: str
) -> None:
    data = good()
    mutate(data)
    assert code in blockers(write(tmp_path, data))


def test_a_missing_or_garbled_file_is_a_blocker(tmp_path: Path) -> None:
    assert blockers(tmp_path / "nope.yaml") == ["release_gates_unreadable"]
    bad = tmp_path / "bad.yaml"
    bad.write_text("::: not yaml [", encoding="utf-8")
    assert blockers(bad) in (["release_gates_unreadable"], ["release_gates_missing"])  # either way: closed


def test_real_data_mode_is_refused_while_the_shipped_checklist_is_open() -> None:
    with pytest.raises(ValidationError) as err:
        Settings(data_mode="real_data", _env_file=None)
    assert "real data is refused" in str(err.value)  # by the provider gate first, then the checklist


REQUIRED = {
    "repository_private",
    "preview_frontend_guard",
    "preview_backend_isolation",
    "server_side_gate_enforcement",
    "openai_zdr_approved",
    "provider_endpoints_eligible",
    "provider_limits_verified",
    "hosting_subprocessor_terms",
    "consent_and_notice",
    "data_rights_workflows",
    "sensitive_log_review_hosting",
    "retention_deletion_backup",
    "independent_security_test",
    "clinical_validation",
    "registered_clinician_oversight",
    "legal_regulatory_review",
    "modality_validation",
    "incident_backup_rollback_rehearsed",
}


def test_the_shipped_checklist_lists_every_required_gate_and_each_pass_has_evidence() -> None:
    data = load()
    assert data is not None
    ids = {g["id"] for g in data["gates"]}
    assert ids >= REQUIRED, REQUIRED - ids
    for g in data["gates"]:
        if g["status"] == "PASS_WITH_EVIDENCE":
            assert str(g.get("evidence") or "").strip(), g["id"]
    assert data["owner_approval"]["approved"] is False  # only a person may change this, in a reviewed commit
