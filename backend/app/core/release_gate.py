"""The real-patient launch gate: a reviewed checklist (registry/release_gates.yaml) that fails closed.

`blockers()` returns codes only. An empty list is the one thing that can open the gate. It needs
every gate to be PASS_WITH_EVIDENCE with a non-empty evidence reference, plus a named, dated owner
approval. A missing, unreadable or malformed file is itself a blocker. This sits in addition to the
provider privacy gate and the database lock; it never replaces them."""

from pathlib import Path
from typing import Any

import yaml

from app.core.yamlfast import safe_load

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "registry" / "release_gates.yaml"
STATUSES = ("PASS_WITH_EVIDENCE", "BLOCKED", "EXTERNAL_REVIEW_REQUIRED", "NOT_TESTED")


def load(path: Path = DEFAULT_FILE) -> dict[str, Any] | None:
    try:
        data = safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def blockers(path: Path = DEFAULT_FILE) -> list[str]:
    data = load(path)
    if data is None:
        return ["release_gates_unreadable"]
    out: list[str] = []
    gates = data.get("gates")
    if not isinstance(gates, list) or not gates:
        return ["release_gates_missing"]
    seen: set[str] = set()
    for gate in gates:
        if not isinstance(gate, dict) or not isinstance(gate.get("id"), str):
            out.append("release_gate_malformed")
            continue
        gid = gate["id"]
        if gid in seen:
            out.append(f"release_gate_duplicate:{gid}")
        seen.add(gid)
        status = gate.get("status")
        if status not in STATUSES:
            out.append(f"release_gate_status_invalid:{gid}")
        elif status != "PASS_WITH_EVIDENCE":
            out.append(f"release_gate_open:{gid}")
        elif not str(gate.get("evidence") or "").strip():
            out.append(f"release_gate_no_evidence:{gid}")
    approval = data.get("owner_approval")
    ok = (
        isinstance(approval, dict)
        and approval.get("approved") is True
        and str(approval.get("approver") or "").strip()
        and str(approval.get("date") or "").strip()
    )
    if not ok:
        out.append("owner_approval_missing")
    return out
