"""Run state, artifacts and case inputs for the orchestrated pipeline.

`OrchestrationStore` is the only door the orchestration layer has to the database. The Postgres implementation
works on the SYSTEM path (login `app_system`): it can read the case being analysed only while its run is active
(column-level, migration 20261007000002), append artifacts (insert-only, one row per run/kind/key) and update the
run/step state. The in-memory implementation has the same semantics for tests.

Idempotency lives here: `put_artifact` for an existing (run, kind, key) returns the stored one and reports
`created=False`, so a retried stage or a resumed run never recomputes or re-bills.
"""

import copy
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.orchestration import patient_stages
from app.orchestration.progress import weighted_progress

logger = logging.getLogger("advisorai.orchestration")

STEP_OF_STAGE_STATUS = {
    "ok": "done",
    "skipped": "skipped",
    "unavailable": "warning",
    "failed": "failed",
    "cancelled": "skipped",
}
_TERMINAL_STEP = {"done", "warning", "failed", "skipped"}
_ARTIFACT_COLUMN_STATUSES = frozenset(
    {"ok", "unavailable", "failed"}
)  # the CHECK on analysis_artifacts.status


@dataclass(frozen=True, slots=True)
class RunRecord:
    id: uuid.UUID
    case_id: uuid.UUID
    owner_user_id: uuid.UUID
    status: str
    orchestrator: str
    definition: str
    cancel_requested: bool
    # A second-opinion run's baseline: the finished analysis it is compared with (None for any other run).
    baseline_run_id: uuid.UUID | None = None
    # A re-analysis: "quick" (the cached reading of documents and images is reused) or "full"; None for a first run.
    reanalysis_mode: str | None = None
    # What the person added when they asked for the new review (their own words: data, never instructions).
    user_note: str | None = None


@dataclass(frozen=True, slots=True)
class DocInfo:
    id: str
    type: str
    status: str
    storage_path: str
    mime_type: str | None
    size_bytes: int | None
    pages: int | None


@dataclass(frozen=True, slots=True)
class CaseInputs:
    case_id: uuid.UUID
    owner_user_id: uuid.UUID
    concern: str
    proposed_treatment: str | None
    intent: str | None
    age_years: int
    sex: str
    documents: list[DocInfo]
    report_language: str = "en"
    note: str | None = None  # the note added to a re-analysis
    age_months: int | None = None  # the case's frozen demographic snapshot (patients row), optional
    age_group: str | None = None
    person_relation: str | None = None  # who the case is about: self, parent, spouse, child, sibling, other


@dataclass(frozen=True, slots=True)
class Artifact:
    kind: str
    key: str
    schema_version: str
    status: str
    reason_code: str | None
    payload: dict[str, Any]


class OrchestrationStore(Protocol):
    async def create_run(
        self,
        owner: uuid.UUID,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str,
        stage_ids: Sequence[str],
        version: int = 1,
        baseline_run_id: uuid.UUID | None = None,
        reanalysis_mode: str | None = None,
        user_note: str | None = None,
    ) -> tuple[uuid.UUID, bool]:
        """(run id, created). One step row per stage id, in order (`n` = position). The same (case, key)
        returns the existing run with created=False."""
        ...

    async def copy_artifacts(
        self, from_run: uuid.UUID, to_run: uuid.UUID, kinds: Sequence[str], skip_keys: Sequence[str] = ()
    ) -> int:
        """Copy the stored results of `kinds` (not the keys in `skip_keys`) from one run to another, so a quick
        re-analysis reuses the reading of documents and images. Returns how many were copied."""
        ...

    async def get_run(self, run_id: uuid.UUID) -> RunRecord | None: ...
    async def mark_running(self, run_id: uuid.UUID, execution_id: str | None) -> None: ...
    async def set_step(
        self,
        run_id: uuid.UUID,
        stage_id: str,
        status: str,
        *,
        note: str | None = None,
        error_code: str | None = None,
    ) -> None: ...
    async def step_statuses(self, run_id: uuid.UUID) -> dict[str, tuple[str, str | None, str | None]]:
        """stage id -> (status, note, error_code)."""
        ...

    async def raise_progress(self, run_id: uuid.UUID, progress: float) -> None:
        """Raise the run's progress to `progress` (never lower it, never to 1: only finishing the run does that)."""
        ...

    async def put_artifact(
        self,
        run_id: uuid.UUID,
        kind: str,
        key: str,
        schema_version: str,
        status: str,
        payload: dict[str, Any],
        reason_code: str | None = None,
    ) -> tuple[Artifact, bool]: ...
    async def get_artifact(self, run_id: uuid.UUID, kind: str, key: str = "-") -> Artifact | None: ...
    async def list_artifacts(self, run_id: uuid.UUID, kind: str) -> list[Artifact]: ...
    async def load_case_inputs(self, run_id: uuid.UUID) -> CaseInputs | None: ...
    async def mark_document_unreadable(
        self, run_id: uuid.UUID, document_id: uuid.UUID, reason: str, ocr_confidence: float | None
    ) -> bool:
        """Flag a document of the run's case as needing attention (fixed reason code, no text). True if changed."""
        ...

    async def finish_run(
        self, run_id: uuid.UUID, status: str, failure: dict[str, str] | None, warnings: list[str]
    ) -> None: ...
    async def request_cancel(self, run_id: uuid.UUID) -> None: ...
    async def run_by_execution(self, execution_id: str) -> RunRecord | None:
        """The active run n8n execution `execution_id` is driving (error recovery looks it up by this)."""
        ...

    async def list_evidence_reviews(self, case_id: uuid.UUID) -> list[dict[str, Any]]:
        """The person's review events on prescription evidence for this case (append-only trail, newest versions
        win). Empty when there are none. Read on the active run's path; nothing is written here."""
        ...

    async def failed_runs_to_recover(
        self, max_age_hours: int
    ) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
        """Recent first analyses that FAILED (not cancelled, not refused) with no later run for the case: the person is
        still waiting for a report. (run id, case id, owner id)."""
        ...

    async def active_runs(self) -> list[tuple[uuid.UUID, float, float]]:
        """Every queued or running run as (run id, seconds since anything last happened in it, seconds since it was
        created). Anything = the run, a step or an artifact changing. The watchdog's only question."""
        ...


# ═══ in-memory (tests, demos) ════════════════════════════════════════════════════════════════════════
@dataclass(slots=True)
class _MemRun:
    record: RunRecord
    key: str
    steps: dict[str, tuple[str, str | None, str | None]] = field(default_factory=dict)
    failure: dict[str, str] | None = None
    warnings: list[str] = field(default_factory=list)
    execution_id: str | None = None
    progress: float = 0.0


_NOT_RECOVERABLE = frozenset(
    {"run_cancelled", "already_running", "orchestrator_unavailable", "insufficient_credits"}
)


class InMemoryOrchestrationStore:
    def __init__(self, progress_weights: Mapping[str, Mapping[str, float]] | None = None) -> None:
        # workflow id -> {stage id: weight}; none given: progress is the share of finished stages
        self.progress_weights: Mapping[str, Mapping[str, float]] = progress_weights or {}
        self.runs: dict[uuid.UUID, _MemRun] = {}
        # run id -> the generic progress codes stored so far, in order (mirrors public.analysis_events)
        self.events: dict[uuid.UUID, list[str]] = {}
        self.touched: dict[
            uuid.UUID, float
        ] = {}  # run id -> when anything last happened in it (the watchdog)
        self.created: dict[uuid.UUID, float] = {}
        self.evidence_reviews: list[dict[str, Any]] = []  # tests seed the person's review events here
        self.artifacts: dict[tuple[uuid.UUID, str, str], Artifact] = {}
        self.inputs: dict[uuid.UUID, CaseInputs] = {}  # case id -> inputs (seeded by tests)
        # document id -> (reason, ocr confidence): what the run reported as unreadable
        self.document_marks: dict[str, tuple[str, float | None]] = {}
        # case id -> the second doctor's document inputs, read by `second_opinion` runs only (mirrors documents.role).
        self.second_opinion_inputs: dict[uuid.UUID, CaseInputs] = {}

    async def create_run(
        self,
        owner: uuid.UUID,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str,
        stage_ids: Sequence[str],
        version: int = 1,
        baseline_run_id: uuid.UUID | None = None,
        reanalysis_mode: str | None = None,
        user_note: str | None = None,
    ) -> tuple[uuid.UUID, bool]:
        for run_id, run in self.runs.items():
            if run.record.case_id == case_id and run.key == idempotency_key:
                return run_id, False
        run_id = uuid.uuid4()
        record = RunRecord(
            run_id,
            case_id,
            owner,
            "queued",
            "n8n",
            workflow,
            False,
            baseline_run_id,
            reanalysis_mode,
            user_note,
        )
        self.runs[run_id] = _MemRun(record, idempotency_key, {s: ("pending", None, None) for s in stage_ids})
        self.created[run_id] = self.touched[run_id] = time.time()
        self._emit(run_id, "received")
        return run_id, True

    async def copy_artifacts(
        self, from_run: uuid.UUID, to_run: uuid.UUID, kinds: Sequence[str], skip_keys: Sequence[str] = ()
    ) -> int:
        n = 0
        for (rid, kind, key), art in list(self.artifacts.items()):
            if rid == from_run and kind in kinds and key not in skip_keys:
                self.artifacts[(to_run, kind, key)] = art
                n += 1
        return n

    async def get_run(self, run_id: uuid.UUID) -> RunRecord | None:
        run = self.runs.get(run_id)
        return run.record if run else None

    def _set(self, run_id: uuid.UUID, **changes: Any) -> None:
        run = self.runs[run_id]
        r = run.record
        run.record = RunRecord(
            r.id,
            r.case_id,
            r.owner_user_id,
            changes.get("status", r.status),
            r.orchestrator,
            r.definition,
            changes.get("cancel_requested", r.cancel_requested),
            r.baseline_run_id,
            r.reanalysis_mode,
            r.user_note,
        )

    def _emit(self, run_id: uuid.UUID, code: str | None) -> None:
        """The in-memory twin of public.analysis_event_append (same rule, patient_stages.accepts)."""
        if code is None:
            return
        stored = self.events.setdefault(run_id, [])
        if patient_stages.accepts(stored, code):
            stored.append(code)

    async def mark_running(self, run_id: uuid.UUID, execution_id: str | None) -> None:
        run = self.runs[run_id]
        if run.record.status == "queued":
            self._set(run_id, status="running")
        run.execution_id = execution_id or run.execution_id

    async def set_step(
        self,
        run_id: uuid.UUID,
        stage_id: str,
        status: str,
        *,
        note: str | None = None,
        error_code: str | None = None,
    ) -> None:
        run = self.runs[run_id]
        run.steps[stage_id] = (status, note, error_code)
        if patient_stages.should_emit(status):
            self._emit(run_id, patient_stages.code_for_stage(stage_id))
        weights = self.progress_weights.get(run.record.definition, {})
        if (
            weights
        ):  # no weights for this workflow: progress is not tracked here (the database counts finished stages)
            statuses = {node: step[0] for node, step in run.steps.items()}
            run.progress = max(run.progress, weighted_progress(statuses, weights))
        self.touched[run_id] = time.time()

    async def step_statuses(self, run_id: uuid.UUID) -> dict[str, tuple[str, str | None, str | None]]:
        return dict(self.runs[run_id].steps)

    async def raise_progress(self, run_id: uuid.UUID, progress: float) -> None:
        run = self.runs[run_id]
        if run.record.status in ("queued", "running"):
            run.progress = max(run.progress, min(progress, 0.99))

    async def put_artifact(
        self,
        run_id: uuid.UUID,
        kind: str,
        key: str,
        schema_version: str,
        status: str,
        payload: dict[str, Any],
        reason_code: str | None = None,
    ) -> tuple[Artifact, bool]:
        existing = self.artifacts.get((run_id, kind, key))
        if existing is not None:
            return existing, False
        if self.runs[run_id].record.status not in ("queued", "running"):
            raise PermissionError("run_not_active")  # mirrors the RLS policy
        artifact = Artifact(kind, key, schema_version, status, reason_code, copy.deepcopy(payload))
        self.artifacts[(run_id, kind, key)] = artifact
        self.touched[run_id] = time.time()
        return artifact, True

    async def get_artifact(self, run_id: uuid.UUID, kind: str, key: str = "-") -> Artifact | None:
        return self.artifacts.get((run_id, kind, key))

    async def list_artifacts(self, run_id: uuid.UUID, kind: str) -> list[Artifact]:
        return [
            a
            for (r, k, _), a in sorted(self.artifacts.items(), key=lambda i: i[0][2])
            if r == run_id and k == kind
        ]

    async def mark_document_unreadable(
        self, run_id: uuid.UUID, document_id: uuid.UUID, reason: str, ocr_confidence: float | None
    ) -> bool:
        if run_id not in self.runs or self.runs[run_id].record.status not in ("queued", "running"):
            return False
        self.document_marks[str(document_id)] = (reason, ocr_confidence)
        return True

    async def load_case_inputs(self, run_id: uuid.UUID) -> CaseInputs | None:
        run = self.runs.get(run_id)
        if run is None or run.record.status not in ("queued", "running"):
            return None  # mirrors the RLS policies: no read once the run is not active
        if run.record.definition == "second_opinion":
            return self.second_opinion_inputs.get(run.record.case_id)
        inputs = self.inputs.get(run.record.case_id)
        return replace(inputs, note=run.record.user_note) if inputs is not None else None

    async def finish_run(
        self, run_id: uuid.UUID, status: str, failure: dict[str, str] | None, warnings: list[str]
    ) -> None:
        run = self.runs[run_id]
        if run.record.status not in ("queued", "running"):
            return  # a run ends once: a late second finisher (a stalled worker, a watchdog) changes nothing
        self._set(run_id, status=status)
        run.failure, run.warnings = failure, list(warnings)
        self._emit(run_id, patient_stages.code_for_run_end(status))

    async def request_cancel(self, run_id: uuid.UUID) -> None:
        self._set(run_id, cancel_requested=True)

    async def list_evidence_reviews(self, case_id: uuid.UUID) -> list[dict[str, Any]]:
        return [dict(r) for r in self.evidence_reviews if r.get("case_id") == case_id]

    async def failed_runs_to_recover(
        self, max_age_hours: int
    ) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
        later = {r.record.case_id for r in self.runs.values() if r.record.status != "failed"}
        return [
            (rid, r.record.case_id, r.record.owner_user_id)
            for rid, r in self.runs.items()
            if r.record.status == "failed"
            and r.record.definition == "case_analysis"
            and (r.failure or {}).get("code") not in _NOT_RECOVERABLE
            and r.record.case_id not in later
            and not r.key.startswith(
                "auto-recover-"
            )  # one fresh review per failed first review, never a loop
            and time.time() - self.created.get(rid, time.time()) < max_age_hours * 3600
        ]

    async def active_runs(self) -> list[tuple[uuid.UUID, float, float]]:
        now = time.time()
        return [
            (rid, now - self.touched.get(rid, now), now - self.created.get(rid, now))
            for rid, r in self.runs.items()
            if r.record.status in ("queued", "running")
        ]

    async def run_by_execution(self, execution_id: str) -> RunRecord | None:
        return next(
            (
                r.record
                for r in self.runs.values()
                if r.execution_id == execution_id and r.record.status in ("queued", "running")
            ),
            None,
        )


# ═══ Postgres, system path ═══════════════════════════════════════════════════════════════════════════
class PostgresOrchestrationStore:
    def __init__(
        self,
        database: Database,
        on_failed: Callable[[uuid.UUID], Awaitable[object]] | None = None,
        progress_weights: Mapping[str, Mapping[str, float]] | None = None,
    ) -> None:
        self._db = database
        # workflow id -> {stage id: weight}, as JSON for the one statement that writes a step and the run's progress.
        # None or empty: the progress is the share of finished stages (what it always was).
        self._weights_json = (
            json.dumps({k: dict(v) for k, v in progress_weights.items()}) if progress_weights else None
        )
        self._on_failed = (
            on_failed  # gives the credit of a run that failed back (idempotent, a no-op when uncharged)
        )
        # run id -> the highest progress step already written by THIS process (saves a round trip per stage; the
        # database is the authority and ignores a code that is not later than the newest one it holds).
        self._emitted: dict[uuid.UUID, int] = {}

    async def _emit(self, run_id: uuid.UUID, code: str | None) -> None:
        """Append one generic progress code to the patient feed. Cosmetic: it can never fail a run."""
        if code is None:
            return
        step = patient_stages.rank(code)
        if step and self._emitted.get(run_id, 0) >= step:
            return
        try:
            async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
                await conn.execute(
                    text("select public.analysis_event_append(:r, :c)"), {"r": run_id, "c": code}
                )
            if step:
                self._emitted[run_id] = step
            if len(self._emitted) > 2000:  # bounded: forget the oldest runs (the database still decides)
                self._emitted.pop(next(iter(self._emitted)))
        # broad on purpose: the progress feed is cosmetic and must never fail or slow a run
        except Exception:
            logger.warning("analysis_event_failed code=%s", code)

    async def create_run(
        self,
        owner: uuid.UUID,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str,
        stage_ids: Sequence[str],
        version: int = 1,
        baseline_run_id: uuid.UUID | None = None,
        reanalysis_mode: str | None = None,
        user_note: str | None = None,
    ) -> tuple[uuid.UUID, bool]:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            run_id = (
                await conn.execute(
                    text(
                        "insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version,"
                        " orchestrator, idempotency_key, baseline_run_id, reanalysis_mode, user_note)"
                        " values (:o, :c, :d, :v, 'n8n', :k, :b, :rm, :un)"
                        " on conflict (case_id, idempotency_key) where idempotency_key is not null do nothing"
                        " returning id"
                    ),
                    {
                        "o": owner,
                        "c": case_id,
                        "d": workflow,
                        "v": str(version),
                        "k": idempotency_key,
                        "b": baseline_run_id,
                        "rm": reanalysis_mode,
                        "un": user_note,
                    },
                )
            ).scalar()
            if run_id is None:
                existing = (
                    await conn.execute(
                        text(
                            "select id from public.workflow_runs where case_id = :c and idempotency_key = :k"
                        ),
                        {"c": case_id, "k": idempotency_key},
                    )
                ).scalar_one()
                return existing, False
            for n, stage_id in enumerate(stage_ids, start=1):
                await conn.execute(
                    text(
                        "insert into public.workflow_steps (owner_user_id, case_id, run_id, n, node)"
                        " values (:o, :c, :r, :n, :node)"
                    ),
                    {"o": owner, "c": case_id, "r": run_id, "n": n, "node": stage_id},
                )
            # The first event, in the same transaction as the run: the patient sees "received" from the start.
            await conn.execute(text("select public.analysis_event_append(:r, 'received')"), {"r": run_id})
            return run_id, True

    async def get_run(self, run_id: uuid.UUID) -> RunRecord | None:
        return await self._run_where("id = :r", {"r": run_id})

    async def run_by_execution(self, execution_id: str) -> RunRecord | None:
        return await self._run_where(
            "external_execution_id = :e and status in ('queued', 'running')", {"e": execution_id}
        )

    async def _run_where(self, where: str, params: dict[str, Any]) -> RunRecord | None:
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            "select id, case_id, owner_user_id, status, orchestrator, definition,"
                            " cancel_requested_at is not null as cancel, baseline_run_id,"
                            " reanalysis_mode, user_note"
                            " from public.workflow_runs"
                            f" where {where} limit 1"
                        ),
                        params,
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return RunRecord(
            row["id"],
            row["case_id"],
            row["owner_user_id"],
            row["status"],
            row["orchestrator"],
            row["definition"],
            row["cancel"],
            row["baseline_run_id"],
            row["reanalysis_mode"],
            row["user_note"],
        )

    async def mark_running(self, run_id: uuid.UUID, execution_id: str | None) -> None:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            await conn.execute(
                text(
                    "update public.workflow_runs set status = case when status = 'queued' then 'running' else status end,"
                    " started_at = coalesce(started_at, now()),"
                    " external_execution_id = coalesce(:e, external_execution_id) where id = :r"
                ),
                {"r": run_id, "e": execution_id},
            )

    async def set_step(
        self,
        run_id: uuid.UUID,
        stage_id: str,
        status: str,
        *,
        note: str | None = None,
        error_code: str | None = None,
    ) -> None:
        # ONE statement (a data-modifying WITH), so the step and the run's progress are written in one round trip and
        # atomically. A statement cannot see its own WITH changes, so the progress counts the OTHER steps that are
        # finished and adds this step when its new status is a finished one.
        # The progress is weighted by how long each stage takes (registry/workflows.yaml `weight`, see progress.py): the
        # weights of this run's workflow are read from the JSON parameter by the run's own definition. A workflow with no
        # weights falls back to counting finished stages. It never goes down (greatest): a stage that is run again, or a
        # specialist's partial credit written by raise_progress, is not taken back by a later step.
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            await conn.execute(
                text(
                    "with step as (update public.workflow_steps set status = :s, note = :n, error_code = :e,"
                    " started_at = coalesce(started_at, now()),"
                    " finished_at = case when :s in ('done', 'warning', 'failed', 'skipped') then now() else null end,"
                    " attempts = attempts + case when :s = 'running' then 1 else 0 end"
                    " where run_id = :r and node = :node returning 1),"
                    " w as (select coalesce(cast(:w as jsonb) -> (select definition from public.workflow_runs"
                    " where id = :r), '{}'::jsonb) as m)"
                    " update public.workflow_runs set progress = greatest(progress, least(1, (select"
                    " case when t.total > 0 then"
                    " (coalesce(sum(coalesce((w.m ->> s.node)::numeric, 0))"
                    " filter (where s.status in ('done', 'warning', 'skipped') and s.node <> :node), 0)"
                    " + case when :s in ('done', 'warning', 'skipped') then coalesce((w.m ->> :node)::numeric, 0)"
                    " else 0 end) / t.total"
                    " else (count(*) filter (where s.status in ('done', 'warning', 'skipped') and s.node <> :node)"
                    " + case when :s in ('done', 'warning', 'skipped') then 1 else 0 end)::numeric"
                    " / greatest(count(*), 1) end"
                    " from public.workflow_steps s, w,"
                    " (select coalesce(sum(value::numeric), 0) as total from jsonb_each_text((select m from w))) t"
                    " where s.run_id = :r group by t.total, w.m))) where id = :r"
                ),
                {
                    "r": run_id,
                    "node": stage_id,
                    "s": status,
                    "n": note,
                    "e": error_code,
                    "w": self._weights_json,
                },
            )
        if patient_stages.should_emit(status):
            await self._emit(run_id, patient_stages.code_for_stage(stage_id))

    async def raise_progress(self, run_id: uuid.UUID, progress: float) -> None:
        # Cosmetic and monotonic: only ever raises the number, never reaches 1 (finishing the run does that), and
        # does nothing once the run is no longer active.
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            await conn.execute(
                text(
                    "update public.workflow_runs set progress = greatest(progress, least(cast(:p as numeric), 0.99))"
                    " where id = :r and status in ('queued', 'running')"
                ),
                {"r": run_id, "p": round(min(max(progress, 0.0), 0.99), 4)},
            )

    async def step_statuses(self, run_id: uuid.UUID) -> dict[str, tuple[str, str | None, str | None]]:
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            rows = (
                await conn.execute(
                    text(
                        "select node, status, note, error_code from public.workflow_steps where run_id = :r"
                    ),
                    {"r": run_id},
                )
            ).all()
        return {r[0]: (r[1], r[2], r[3]) for r in rows}

    async def put_artifact(
        self,
        run_id: uuid.UUID,
        kind: str,
        key: str,
        schema_version: str,
        status: str,
        payload: dict[str, Any],
        reason_code: str | None = None,
    ) -> tuple[Artifact, bool]:
        # analysis_artifacts.status only accepts ok / unavailable / failed (a CHECK constraint). A specialist that nothing
        # pointed to is "skipped" in its payload, which is what every reader uses; the column carries "unavailable" plus
        # its reason code. Without this the insert raised IntegrityError and the item was lost (Medication Safety on a
        # case with no medicines), which made the whole collect stage "some_specialists_unavailable".
        if status not in _ARTIFACT_COLUMN_STATUSES:
            status = "unavailable"
        # ONE autocommit statement that returns the stored row: no BEGIN/COMMIT and no second read for a new row
        # (about 5 fewer round trips on every stage). Only when the row already existed (conflict, nothing returned)
        # is it read back, so the first write still wins and is what the caller gets.
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            "insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key,"
                            " schema_version, status, reason_code, payload)"
                            " select r.owner_user_id, r.case_id, r.id, :k, :key, :sv, :st, :rc, cast(:p as jsonb)"
                            " from public.workflow_runs r where r.id = :r"
                            " on conflict (run_id, kind, key) do nothing"
                            " returning kind, key, schema_version, status, reason_code, payload"
                        ),
                        {
                            "r": run_id,
                            "k": kind,
                            "key": key,
                            "sv": schema_version,
                            "st": status,
                            "rc": reason_code,
                            "p": json.dumps(payload),
                        },
                    )
                )
                .mappings()
                .first()
            )
            inserted = row is not None
            if row is None:
                row = (
                    (
                        await conn.execute(
                            text(
                                "select kind, key, schema_version, status, reason_code, payload"
                                " from public.analysis_artifacts where run_id = :r and kind = :k and key = :key"
                            ),
                            {"r": run_id, "k": kind, "key": key},
                        )
                    )
                    .mappings()
                    .one()
                )
        return _artifact(row), inserted

    async def get_artifact(self, run_id: uuid.UUID, kind: str, key: str = "-") -> Artifact | None:
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            "select kind, key, schema_version, status, reason_code, payload"
                            " from public.analysis_artifacts where run_id = :r and kind = :k and key = :key"
                        ),
                        {"r": run_id, "k": kind, "key": key},
                    )
                )
                .mappings()
                .first()
            )
        return _artifact(row) if row else None

    async def list_artifacts(self, run_id: uuid.UUID, kind: str) -> list[Artifact]:
        async with self._db.system_statement(SystemOperation.ORCHESTRATION) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            "select kind, key, schema_version, status, reason_code, payload"
                            " from public.analysis_artifacts where run_id = :r and kind = :k order by key"
                        ),
                        {"r": run_id, "k": kind},
                    )
                )
                .mappings()
                .all()
            )
        return [_artifact(r) for r in rows]

    async def mark_document_unreadable(
        self, run_id: uuid.UUID, document_id: uuid.UUID, reason: str, ocr_confidence: float | None
    ) -> bool:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            changed = (
                await conn.execute(
                    text("select public.mark_document_unreadable(:r, :d, :why, cast(:c as numeric))"),
                    {"r": run_id, "d": document_id, "why": reason, "c": ocr_confidence},
                )
            ).scalar_one()
        return bool(changed)

    async def load_case_inputs(self, run_id: uuid.UUID) -> CaseInputs | None:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            "select c.id as case_id, c.owner_user_id, c.concern, c.proposed_treatment, c.intent,"
                            " c.report_language, r.user_note, p.age_years, p.age_months, p.age_group, p.sex from public.workflow_runs r"
                            " join public.cases c on c.id = r.case_id and c.owner_user_id = r.owner_user_id"
                            " join public.patients p on p.id = c.patient_id and p.owner_user_id = c.owner_user_id"
                            " where r.id = :r"
                        ),
                        {"r": run_id},
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            docs = (
                await conn.execute(
                    text(
                        "select id, type, status, storage_path, mime_type, size_bytes, pages"
                        " from public.documents where case_id = :c and status in ('ready', 'partially_read')"
                        # The first analysis reads the person's own records; a second-opinion run reads only the
                        # second doctor's document.
                        " and role = case when (select definition from public.workflow_runs where id = :r)"
                        " = 'second_opinion' then 'second_opinion' else 'record' end order by id"
                    ),
                    {"c": row["case_id"], "r": run_id},
                )
            ).all()
        return CaseInputs(
            row["case_id"],
            row["owner_user_id"],
            row["concern"],
            row["proposed_treatment"],
            row["intent"],
            int(row["age_years"]),
            row["sex"],
            [DocInfo(str(d[0]), d[1], d[2], d[3], d[4], d[5], d[6]) for d in docs],
            row["report_language"],
            row["user_note"],
            None if row["age_months"] is None else int(row["age_months"]),
            row["age_group"],
            # "other" when the case is for someone the owner looks after, else None. Only a yes/no is read (see
            # for_someone_else); public.people is never touched by the system role. See test_system_path_never_reads_people.
            "other" if await self._for_someone_else(row["case_id"]) else None,
        )

    async def _for_someone_else(self, case_id: uuid.UUID) -> bool:
        """Whether the case is for someone other than the account owner. Its own short session and never a reason to
        fail a run: if the column is not there yet or the read fails for any reason, the wording stays as it was."""
        try:
            async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
                value = (
                    await conn.execute(
                        text("select for_someone_else from public.cases where id = :c"), {"c": case_id}
                    )
                ).scalar()
            return bool(value)
        except Exception as exc:  # broad on purpose: wording must never fail an analysis
            logger.warning("for_someone_else_unavailable error=%s", type(exc).__name__)
            return False

    async def copy_artifacts(
        self, from_run: uuid.UUID, to_run: uuid.UUID, kinds: Sequence[str], skip_keys: Sequence[str] = ()
    ) -> int:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            result = await conn.execute(
                text(
                    "insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key,"
                    " schema_version, status, reason_code, payload)"
                    " select t.owner_user_id, t.case_id, t.id, a.kind, a.key, a.schema_version, a.status,"
                    " a.reason_code, a.payload from public.analysis_artifacts a"
                    " join public.workflow_runs t on t.id = :to and t.case_id = a.case_id"
                    " and t.owner_user_id = a.owner_user_id"
                    " where a.run_id = :from and a.kind = any(:kinds) and not (a.key = any(:skip))"
                    " on conflict (run_id, kind, key) do nothing"
                ),
                {"from": from_run, "to": to_run, "kinds": list(kinds), "skip": list(skip_keys)},
            )
        return int(result.rowcount or 0)

    async def finish_run(
        self, run_id: uuid.UUID, status: str, failure: dict[str, str] | None, warnings: list[str]
    ) -> None:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            result = await conn.execute(
                text(
                    "update public.workflow_runs set status = :s, failure = cast(:f as jsonb), warnings = :w,"
                    " finished_at = now(), progress = case when :s = 'failed' then progress else 1 end"
                    " where id = :r and status in ('queued', 'running')"  # a run ends once
                ),
                {"r": run_id, "s": status, "f": json.dumps(failure) if failure else None, "w": warnings},
            )
        if result.rowcount != 1:
            return  # already ended by someone else: neither its status nor its credit is touched again
        await self._emit(run_id, patient_stages.code_for_run_end(status))
        self._emitted.pop(run_id, None)
        if status == "failed" and self._on_failed is not None:
            try:
                await self._on_failed(run_id)
            # broad on purpose: a refund error must not hide the run outcome; it is logged and retried by recovery
            except Exception:
                logger.exception(
                    "credit_refund_failed"
                )  # never hide the run's own outcome behind a refund error

    async def list_evidence_reviews(self, case_id: uuid.UUID) -> list[dict[str, Any]]:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            "select document_id, item_kind, item_id, version, action, corrected, run_id"
                            " from public.evidence_reviews where case_id = :c order by created_at"
                        ),
                        {"c": case_id},
                    )
                )
                .mappings()
                .all()
            )
        return [dict(r) for r in rows]

    async def failed_runs_to_recover(
        self, max_age_hours: int
    ) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            rows = (
                await conn.execute(
                    text(
                        "select r.id, r.case_id, r.owner_user_id from public.workflow_runs r"
                        " where r.status = 'failed' and r.definition = 'case_analysis'"
                        " and r.created_at > now() - make_interval(hours => :h)"
                        " and coalesce(r.failure->>'code', '') not in"
                        "   ('run_cancelled', 'already_running', 'orchestrator_unavailable')"
                        " and r.idempotency_key not like 'auto-recover-%'"
                        " and not exists (select 1 from public.workflow_runs x"
                        "   where x.case_id = r.case_id and x.created_at > r.created_at)"
                        " order by r.created_at limit 20"
                    ),
                    {"h": max_age_hours},
                )
            ).all()
        return [(row[0], row[1], row[2]) for row in rows]

    async def active_runs(self) -> list[tuple[uuid.UUID, float, float]]:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            rows = (
                await conn.execute(
                    text(
                        "select r.id,"
                        " extract(epoch from (now() - greatest(r.updated_at,"
                        "   coalesce((select max(s.updated_at) from public.workflow_steps s where s.run_id = r.id), r.updated_at),"
                        "   coalesce((select max(a.created_at) from public.analysis_artifacts a where a.run_id = r.id), r.updated_at)))),"
                        " extract(epoch from (now() - r.created_at))"
                        " from public.workflow_runs r where r.status in ('queued', 'running')"
                    )
                )
            ).all()
        return [(row[0], float(row[1]), float(row[2])) for row in rows]

    async def request_cancel(self, run_id: uuid.UUID) -> None:
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            await conn.execute(
                text(
                    "update public.workflow_runs set cancel_requested_at = coalesce(cancel_requested_at, now()) where id = :r"
                ),
                {"r": run_id},
            )

    async def set_auto_case_title(self, case_id: uuid.UUID, base: str) -> bool:
        """Name the case after its main problem ("Fever and cough"; the creation date is added in the database), only when
        Rohini AI named it. A title the person chose is never touched."""
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            return bool(
                (
                    await conn.execute(
                        text("select public.set_auto_case_title(:c, :t)"), {"c": case_id, "t": base}
                    )
                ).scalar_one()
            )


def _artifact(row: Any) -> Artifact:
    payload = row["payload"]
    return Artifact(
        row["kind"],
        row["key"],
        row["schema_version"],
        row["status"],
        row["reason_code"],
        payload if isinstance(payload, dict) else json.loads(payload),
    )
