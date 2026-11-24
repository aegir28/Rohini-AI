"""Starting and cancelling an n8n-orchestrated analysis (the user-facing half).

Ownership is proven under RLS first (a person can only start a run for their own case). The run row is then
created on the system path, idempotently per (case, Idempotency-Key): a retried request returns the same run
and does not trigger n8n a second time. If n8n cannot be reached the run is failed with a person-safe reason.
"""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.ledger import CreditLedger
from app.db import cases as case_repo
from app.db.database import Database, SystemOperation
from app.orchestration import own_description
from app.orchestration.contracts import OrchestrationStart
from app.orchestration.n8n_client import N8nClient, OrchestratorUnavailableError
from app.orchestration.store import OrchestrationStore
from app.orchestration.workflows import WorkflowConfigError, WorkflowRegistry
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found


def has_written_description(case: case_repo.CaseRow) -> bool:
    """Whether the person's own words are long enough to review (the same minimum the pipeline applies)."""
    parts = [case.concern.strip(), (case.proposed_treatment or "").strip()]
    return len(" ".join(p for p in parts if p)) >= own_description.MIN_CHARS


async def user_over_daily_share(conn: Any, owner: uuid.UUID, cap_micro_usd: int) -> bool:
    """True when this person's recorded model spend since 00:00 UTC has reached their share of the daily budget.

    Read from the person's own `model_usage` rows (visible to them under RLS), so no extra table and no extra
    personal data. 0 turns the cap off. Spend is recorded as calls finish, so a run still in flight is not yet
    counted: the cap stops the NEXT analysis, it does not abort one that has started."""
    if cap_micro_usd <= 0:
        return False
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    spent = (
        await conn.execute(
            text(
                "select coalesce(sum(cost_micro_usd), 0)::bigint from public.model_usage"
                " where owner_user_id = :o and created_at >= :s"
            ),
            {"o": owner, "s": start},
        )
    ).scalar_one()
    return int(spent) >= cap_micro_usd


# What a quick re-analysis reuses: the text of every document, the structured reading of every image and the facts
# taken from them (artifact kinds written by the document_text and fact_extraction stages).
REUSED_KINDS = ("document_text", "image_evidence", "facts", "extraction_stats", "document_issues")
MAX_NOTE_CHARS = 1000


class AnalysisStarter:
    def __init__(
        self,
        database: Database,
        store: OrchestrationStore,
        n8n: N8nClient,
        workflows: WorkflowRegistry,
        credits: CreditLedger | None = None,
        cost: int = 1,
        user_daily_cap_micro_usd: int = 0,
    ) -> None:
        self._db, self._store, self._n8n, self._wf = database, store, n8n, workflows
        self._credits, self._cost = credits, cost
        self._user_cap = user_daily_cap_micro_usd  # 0 = off (the default: behaviour unchanged)
        # One start at a time per case in this process: the "is a run active?" check and the run's creation must not
        # interleave, or two requests with different keys both start (and both charge).
        self._case_locks: dict[uuid.UUID, asyncio.Lock] = {}

    async def start(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str = "case_analysis",
        baseline_run_id: uuid.UUID | None = None,
        reanalysis_mode: str | None = None,
        user_note: str | None = None,
    ) -> tuple[uuid.UUID, bool]:
        lock = self._case_locks.setdefault(case_id, asyncio.Lock())
        async with lock:
            return await self._start(
                user, case_id, idempotency_key, workflow, baseline_run_id, reanalysis_mode, user_note
            )

    async def _start(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str = "case_analysis",
        baseline_run_id: uuid.UUID | None = None,
        reanalysis_mode: str | None = None,
        user_note: str | None = None,
    ) -> tuple[uuid.UUID, bool]:
        async with self._db.user_session(user) as conn:
            case = await case_repo.get_case(conn, user.user_id, case_id)
            if case is None:
                raise case_not_found()
            ready = (
                await conn.execute(
                    text(
                        "select count(*) from public.documents"
                        " where case_id = :c and owner_user_id = :o and status in ('ready', 'partially_read') and role = :role"
                    ),
                    {
                        "c": case_id,
                        "o": user.user_id,
                        "role": "second_opinion" if workflow == "second_opinion" else "record",
                    },
                )
            ).scalar_one()
            active = (
                await conn.execute(
                    text(
                        "select id from public.workflow_runs where case_id = :c and owner_user_id = :o"
                        " and status in ('queued', 'running') limit 1"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).first()
            over_share = await user_over_daily_share(conn, user.user_id, self._user_cap)
        if over_share:
            # Before any run row or charge exists: nothing to refund, and the shared budget is left for others.
            raise AppError(
                ErrorCode.HTTP_ERROR,
                "You have reached today's limit for reviews. Your case is saved; please try again tomorrow.",
                status_code=429,
                headers={"Retry-After": "3600"},
            )
        # A document is optional for a standard review: the person's own written description is evidence enough
        # to start (the pipeline reads it as its own source and the report says it rests on nothing else). A
        # second-opinion comparison still needs the second doctor's document.
        if ready < 1 and not (workflow != "second_opinion" and has_written_description(case)):
            message = (
                "Add the second doctor's document before comparing."
                if workflow == "second_opinion"
                else "Add at least one document before starting."
            )
            raise AppError(ErrorCode.CONFLICT, message, status_code=409)
        try:
            definition = self._wf.get(workflow)
        except WorkflowConfigError:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown analysis type.", status_code=400) from None
        run_id, created = await self._store.create_run(
            user.user_id,
            case_id,
            idempotency_key,
            definition.id,
            definition.stage_ids,
            definition.version,
            baseline_run_id,
            reanalysis_mode,
            user_note,
        )
        if not created:
            return run_id, False  # a retry of the same request: same run, no second trigger
        if active is not None:
            await self._store.finish_run(
                run_id,
                "failed",
                {
                    "code": "already_running",
                    "title": "Already running",
                    "body": "An analysis is already running for this case.",
                },
                [],
            )
            raise AppError(
                ErrorCode.CONFLICT, "An analysis is already running for this case.", status_code=409
            )
        if self._credits is not None:
            try:
                await self._credits.spend(user.user_id, run_id, self._cost)  # idempotent per run
            except AppError:
                await self._store.finish_run(
                    run_id,
                    "failed",
                    {
                        "code": "insufficient_credits",
                        "title": "No reports left",
                        "body": "You are out of reports. Your case is saved.",
                    },
                    [],
                )
                raise
        if reanalysis_mode == "quick" and baseline_run_id is not None:
            # A quick re-analysis keeps the cached reading of every document and image (and the facts taken from
            # them); the person's own description is read again, because the note changes it.
            await self._store.copy_artifacts(
                baseline_run_id, run_id, REUSED_KINDS, skip_keys=(own_description.OWN_DESCRIPTION_ID,)
            )
        try:
            await self._n8n.start(
                OrchestrationStart(
                    schema_version="orchestration_start.v1",
                    run_id=str(run_id),
                    case_id=str(case_id),
                    workflow=definition.id,
                    resume=False,
                )
            )
        except OrchestratorUnavailableError:
            await self._store.finish_run(
                run_id,
                "failed",
                {
                    "code": "orchestrator_unavailable",
                    "title": "We could not start the analysis",
                    "body": "The analysis service is not available right now. Please try again in a few minutes.",
                },
                [],
            )
            raise AppError(
                ErrorCode.SERVICE_UNAVAILABLE,
                "The analysis service is not available right now.",
                status_code=503,
            ) from None
        return run_id, True

    async def recover_failed_runs(self, max_age_hours: int = 72) -> int:
        """Give every person whose first review FAILED (and who has had nothing since) a fresh review. One per failed run
        (the idempotency key names it), so it is never repeated. Returns how many were started."""
        started = 0
        definition = self._wf.get("case_analysis")
        for failed_id, case_id, owner in await self._store.failed_runs_to_recover(max_age_hours):
            run_id, created = await self._store.create_run(
                owner,
                case_id,
                f"auto-recover-{failed_id}",
                definition.id,
                definition.stage_ids,
                definition.version,
            )
            if not created:
                continue
            try:
                await self._n8n.start(
                    OrchestrationStart(
                        schema_version="orchestration_start.v1",
                        run_id=str(run_id),
                        case_id=str(case_id),
                        workflow=definition.id,
                        resume=False,
                    )
                )
                started += 1
            except OrchestratorUnavailableError:
                await self._store.finish_run(
                    run_id,
                    "failed",
                    {"code": "orchestrator_unavailable", "title": "Not started", "body": ""},
                    [],
                )
        return started

    async def _baseline(self, conn: Any, user_id: uuid.UUID, case_id: uuid.UUID) -> Any:
        return (
            await conn.execute(
                text(
                    "select id, created_at from public.workflow_runs where case_id = :c and owner_user_id = :o"
                    " and definition = 'case_analysis' and status in ('complete', 'partial')"
                    " order by finished_at desc nulls last, created_at desc limit 1"
                ),
                {"c": case_id, "o": user_id},
            )
        ).first()

    async def reanalyze(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        idempotency_key: str,
        *,
        note: str | None = None,
        mode: str = "auto",
    ) -> tuple[uuid.UUID, bool, str]:
        """Review the case again with the newest rules, lessons and checks. `quick` reuses the cached reading of the
        documents and images; `full` reads everything again; `auto` (the default) is quick unless files were added
        since the last review. The note is kept on the run as the person's own words. Returns (run, created, mode)."""
        note = (note or "").strip()[:MAX_NOTE_CHARS] or None
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            baseline = await self._baseline(conn, user.user_id, case_id)
            added = 0
            if baseline is not None:
                added = (
                    await conn.execute(
                        text(
                            "select count(*) from public.documents where case_id = :c and owner_user_id = :o"
                            " and role = 'record' and created_at > :t"
                        ),
                        {"c": case_id, "o": user.user_id, "t": baseline[1]},
                    )
                ).scalar_one()
        resolved = mode if mode in ("quick", "full") else ("full" if added or baseline is None else "quick")
        if added and resolved == "quick":
            resolved = "full"  # new files always need to be read
        run_id, created = await self.start(
            user,
            case_id,
            idempotency_key,
            "case_analysis",
            baseline[0] if baseline is not None else None,
            resolved,
            note,
        )
        return run_id, created, resolved

    async def admin_reanalyze(self, case_id: uuid.UUID, mode: str, idempotency_key: str) -> str:
        """An administrator starts a re-analysis of any case after a fix (never reads or changes the report here).
        Returns "started", "running" (one is already going), "no_baseline" or "not_found"."""
        async with self._db.system_session(SystemOperation.ORCHESTRATION) as conn:
            # The owner is read from the case's own finished review (the pipeline role sees a case only while a
            # run is active): no earlier review means there is nothing to compare with, or no such case.
            baseline = (
                await conn.execute(
                    text(
                        "select id, owner_user_id from public.workflow_runs where case_id = :c"
                        " and definition = 'case_analysis' and status in ('complete', 'partial')"
                        " order by finished_at desc nulls last, created_at desc limit 1"
                    ),
                    {"c": case_id},
                )
            ).first()
            any_run = (
                await conn.execute(
                    text("select 1 from public.workflow_runs where case_id = :c limit 1"), {"c": case_id}
                )
            ).first()
            active = (
                await conn.execute(
                    text(
                        "select 1 from public.workflow_runs where case_id = :c and status in ('queued', 'running')"
                    ),
                    {"c": case_id},
                )
            ).first()
        if any_run is None:
            return "not_found"
        if baseline is None:
            return "no_baseline"
        owner: uuid.UUID = baseline[1]
        if active is not None:
            return "running"
        definition = self._wf.get("case_analysis")
        run_id, created = await self._store.create_run(
            owner,
            case_id,
            idempotency_key,
            definition.id,
            definition.stage_ids,
            definition.version,
            baseline[0],
            mode if mode in ("quick", "full") else "quick",
            None,
        )
        if not created:
            return "started"
        if mode != "full":
            await self._store.copy_artifacts(
                baseline[0], run_id, REUSED_KINDS, skip_keys=(own_description.OWN_DESCRIPTION_ID,)
            )
        try:
            await self._n8n.start(
                OrchestrationStart(
                    schema_version="orchestration_start.v1",
                    run_id=str(run_id),
                    case_id=str(case_id),
                    workflow=definition.id,
                    resume=False,
                )
            )
        except OrchestratorUnavailableError:
            await self._store.finish_run(
                run_id, "failed", {"code": "orchestrator_unavailable", "title": "Not started", "body": ""}, []
            )
            return "unavailable"
        return "started"

    async def versions(self, user: CurrentUser, case_id: uuid.UUID) -> list[dict[str, object]]:
        """The finished reviews of a case, oldest first: Report v1, v2, v3 ... (the newest is shown by default)."""
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            rows = (
                await conn.execute(
                    text(
                        "select id, created_at, finished_at, reanalysis_mode, user_note from public.workflow_runs"
                        " where case_id = :c and owner_user_id = :o and definition = 'case_analysis'"
                        " and status in ('complete', 'partial') order by created_at"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).all()
        # An absent value is left OUT, never null: the wire models reject an explicit null (this answered 500 for every
        # case whose review had no note, in the live logs).
        return [
            {
                "version": n,
                "run_id": str(r[0]),
                **({"created_at": r[1].isoformat()} if r[1] else {}),
                "mode": r[3] or "first",
                **({"note": r[4]} if r[4] else {}),
            }
            for n, r in enumerate(rows, start=1)
        ]

    async def start_second_opinion(
        self, user: CurrentUser, case_id: uuid.UUID, idempotency_key: str
    ) -> tuple[uuid.UUID, bool]:
        """Compare the second doctor's document with the case's newest finished analysis. The baseline is chosen
        here, under the caller's own RLS, never by the client."""
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            baseline = (
                await conn.execute(
                    text(
                        "select id from public.workflow_runs where case_id = :c and owner_user_id = :o"
                        " and definition = 'case_analysis' and status in ('complete', 'partial')"
                        " order by finished_at desc nulls last, created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).first()
        if baseline is None:
            raise AppError(
                ErrorCode.CONFLICT,
                "Run the first analysis before comparing a second opinion.",
                status_code=409,
            )
        return await self.start(user, case_id, idempotency_key, "second_opinion", baseline[0])

    async def resume(self, user: CurrentUser, run_id: uuid.UUID) -> None:
        """Re-send the start message for a run that is still active (n8n restarted mid-run). The master
        workflow skips completed stages and the backend returns stored results, so nothing is redone or re-billed."""
        async with self._db.user_session(user) as conn:
            row = (
                await conn.execute(
                    text(
                        "select case_id, status, definition from public.workflow_runs where id = :r and owner_user_id = :o"
                    ),
                    {"r": run_id, "o": user.user_id},
                )
            ).first()
        if row is None:
            raise AppError(ErrorCode.RUN_NOT_FOUND, "Run could not be found.", status_code=404)
        if row[1] not in ("queued", "running"):
            raise AppError(ErrorCode.CONFLICT, "This analysis has already ended.", status_code=409)
        try:
            await self._n8n.start(
                OrchestrationStart(
                    schema_version="orchestration_start.v1",
                    run_id=str(run_id),
                    case_id=str(row[0]),
                    workflow=str(row[2]),
                    resume=True,
                )
            )
        except OrchestratorUnavailableError:
            raise AppError(
                ErrorCode.SERVICE_UNAVAILABLE,
                "The analysis service is not available right now.",
                status_code=503,
            ) from None

    async def cancel(self, user: CurrentUser, run_id: uuid.UUID) -> None:
        async with self._db.user_session(user) as conn:
            owned = (
                await conn.execute(
                    text("select 1 from public.workflow_runs where id = :r and owner_user_id = :o"),
                    {"r": run_id, "o": user.user_id},
                )
            ).first()
        if owned is None:
            raise AppError(ErrorCode.RUN_NOT_FOUND, "Run could not be found.", status_code=404)
        await self._store.request_cancel(run_id)

    async def report(self, user: CurrentUser, run_id: uuid.UUID, kind: str) -> dict[str, object] | None:
        """One artifact of the caller's own run (RLS: the owner reads their own, nothing else)."""
        async with self._db.user_session(user) as conn:
            row = (
                await conn.execute(
                    text(
                        "select payload from public.analysis_artifacts"
                        " where run_id = :r and owner_user_id = :o and kind = :k and key = '-'"
                    ),
                    {"r": run_id, "o": user.user_id, "k": kind},
                )
            ).first()
        return None if row is None else dict(row[0])
