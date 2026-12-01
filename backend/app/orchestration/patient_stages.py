"""The ONE place that maps internal analysis stages to the generic, patient-safe progress codes.

The patient feed (`analysis_events`, `GET /cases/{id}/progress`) carries only these codes. Internal stage ids (the names in
registry/workflows.yaml) are an implementation detail and must never reach a response, a stored event or a log line of
the patient surface; they are translated here and nowhere else.

    received -> history -> review -> connect -> prepare -> ready          (or `failed`, at any point)

An event is appended the first time any stage of a group starts or finishes; the database keeps the feed monotonic and
idempotent (`public.analysis_event_append`), so a resumed run, a retried step or a stage that runs alongside a later one
cannot move progress back or repeat an event. Unknown stages (a workflow edited without updating this table) append
nothing, and `tests/unit/test_patient_progress.py` fails when a stage in registry/workflows.yaml is not mapped.
"""

from collections.abc import Mapping
from typing import Final

STEP_CODES: Final[tuple[str, ...]] = ("received", "history", "review", "connect", "prepare", "ready")
FAILED: Final = "failed"
ALL_CODES: Final[frozenset[str]] = frozenset((*STEP_CODES, FAILED))
TOTAL_STEPS: Final = len(STEP_CODES)

# internal stage id -> generic code. Every stage of every workflow in registry/workflows.yaml appears here.
_STAGE_TO_CODE: Final[Mapping[str, str]] = {
    # the case was accepted and its safety screen ran
    "intake_safety": "received",
    # reading what the person gave us: documents, facts, the case itself
    "document_text": "history",
    "prescription_evidence": "history",
    "fact_extraction": "history",
    "case_structuring": "history",
    # the review proper
    "evidence_retrieval": "review",
    "interim_assessment": "review",
    "routing": "review",
    "specialist_fanout": "review",
    "specialist_collect": "review",
    "evidence_verification": "review",
    "challenger": "review",
    "cross_review": "review",
    # bringing the parts of the review together
    "interim_review": "connect",
    "interim_comparison": "connect",
    "comparison": "connect",
    # writing the report
    "personalized_questions": "prepare",
    "final_report": "prepare",
    "case_report": "prepare",
}

_RANK: Final[Mapping[str, int]] = {code: i for i, code in enumerate(STEP_CODES, start=1)}


def code_for_stage(stage_id: str) -> str | None:
    """The generic code of an internal stage, or None when the stage is not (yet) mapped."""
    return _STAGE_TO_CODE.get(stage_id)


def code_for_run_end(status: str) -> str:
    """`ready` for a run that produced a report (complete or partial), `failed` otherwise."""
    return "ready" if status in ("complete", "partial") else FAILED


def mapped_stages() -> frozenset[str]:
    return frozenset(_STAGE_TO_CODE)


def rank(code: str) -> int:
    """1..6 for a step code; 0 for `failed` or an unknown code."""
    return _RANK.get(code, 0)


def percent(step: int) -> int:
    """The percent shown for a step: derived from the persisted events only, never from time."""
    return round(100 * min(max(step, 0), TOTAL_STEPS) / TOTAL_STEPS)


def should_emit(stage_status: str) -> bool:
    """A stage that starts or finishes its work means its group has been reached. A `skipped` stage does not: when a
    run is cancelled every remaining stage is skipped, and that must not look like progress."""
    return stage_status in ("running", "done", "warning")


def accepts(existing: list[str], code: str) -> bool:
    """Whether `code` may be appended after `existing` (in order). The SQL function `analysis_event_append` applies the
    same rule in the database; this copy serves the in-memory store and the tests that hold the two together:
    nothing follows `ready` or `failed`, a step code must be later than every step code already stored."""
    if any(c in ("ready", FAILED) for c in existing):
        return False
    if code == FAILED:
        return True
    return rank(code) > max((rank(c) for c in existing), default=0)
