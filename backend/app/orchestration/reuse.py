"""Reuse a specialist's answer when its input is exactly the same as in the review before it.

A re-analysis (a person adds a note or one more record) changes the case, and most of the time the perspectives that
the change does not touch would receive the very same input and, after a model call each, give an equivalent answer.
This lets such a specialist reuse its stored answer from the BASELINE run of the same case, with no model call.

It is only ever done when it is safe, and it is checked again every time:

* the fingerprint covers EVERYTHING the model would be sent (the shared rules, every prompt segment in order, the
  answer schema, the tier, the exact model id) and the specialist's own version, so any change at all to the case, the
  evidence, the lessons, the knowledge pack, the prompt or the model is a different fingerprint and means a fresh call;
* only a stored answer that was usable (`ok`, with a report) is reused, never an `unavailable`, `skipped` or `failed`;
* the reused report is re-bound to the new run and then goes through the same strict validator and the same safety
  lint as a fresh answer; if either finds anything, the model is asked as usual;
* the medication specialist is never reused: its answer is safety-critical and always read fresh;
* only the immediate baseline run is read (the database already limits what a run may read to that one).

The fingerprint itself holds no text of the case (it is a SHA-256), and the stored record is `{hash, version}` only."""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from app.orchestration.contracts import SpecialistArtifact
from app.schemas.specialist_report import SpecialistReport

KIND = "specialist_input"
SCHEMA_VERSION = "specialist_input.v1"
FINGERPRINT_VERSION = 1


def fingerprint(
    *,
    system: str,
    segments: Sequence[tuple[str, str]],
    schema_name: str,
    wire_schema: Mapping[str, Any] | None,
    tier: int,
    model_id: str | None,
    agent_version: str,
) -> str:
    """A SHA-256 over everything that decides what the model would answer. Each part is hashed on its own first, so no
    part can bleed into the next (the same layout as the extraction cache)."""
    h = hashlib.sha256()
    parts: list[str] = [
        f"fp{FINGERPRINT_VERSION}",
        schema_name,
        json.dumps(wire_schema, sort_keys=True, default=str) if wire_schema is not None else "-",
        str(tier),
        model_id or "-",
        agent_version,
        system,
        *[f"{kind}\x1f{text}" for kind, text in segments],
    ]
    for part in parts:
        h.update(hashlib.sha256(part.encode("utf-8")).digest())
    return h.hexdigest()


def record(hash_: str, agent_version: str) -> dict[str, Any]:
    return {"hash": hash_, "agent_version": agent_version, "fingerprint_version": FINGERPRINT_VERSION}


def matches(stored: Mapping[str, Any] | None, hash_: str) -> bool:
    if not stored:
        return False
    return stored.get("hash") == hash_ and stored.get("fingerprint_version") == FINGERPRINT_VERSION


def usable(artifact: SpecialistArtifact) -> bool:
    return artifact.status == "ok" and artifact.report is not None


def rebind(
    report: SpecialistReport,
    *,
    run_id: str,
    case_id: str,
    agent_id: str,
    priority: str,
    routing_reason: str,
) -> SpecialistReport:
    """The same answer, belonging to the new run: its id, run, case, priority and routing reason are the new run's."""
    return report.model_copy(
        update={
            "id": f"sr_{agent_id}_{run_id[:8]}",
            "run_id": run_id,
            "case_id": case_id,
            "priority": priority,
            "routing_reason": routing_reason,
        }
    )
