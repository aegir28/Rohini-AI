"""Starting and cancelling an n8n-orchestrated analysis (the user-facing half).

Ownership is proven under RLS first (a person can only start a run for their own case). The run row is then
created on the system path, idempotently per (case, Idempotency-Key): a retried request returns the same run
and does not trigger n8n a second time. If n8n cannot be reached the run is failed with a person-safe reason.
"""

import uuid

from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db import cases as case_repo
from app.db.database import Database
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


class AnalysisStarter:
    def __init__(
        self, database: Database, store: OrchestrationStore, n8n: N8nClient, workflows: WorkflowRegistry
    ) -> None:
        self._db, self._store, self._n8n, self._wf = database, store, n8n, workflows

    async def start(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        idempotency_key: str,
        workflow: str = "case_analysis",
        baseline_run_id: uuid.UUID | None = None,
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
