"""POST /runs/{run_id}/pdf: the finished report as a PDF, for the run's owner only.

The PDF is built server-side from the stored, verified, structured results (no document is read, no model is
called), under the caller's own row-level security: another person's run is the same 404 as one that does not
exist."""

import uuid

from fastapi import APIRouter, Response
from sqlalchemy import text

from app.api.dependencies import DatabaseDep
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.orchestration.reader import FINISHED, ResultReader
from app.orchestration.results import KINDS_FOR
from app.reports.patient_pdf import build_patient_pdf
from app.schemas.errors import ErrorCode

router = APIRouter(prefix="/runs", tags=["reports"])

_NO_REPORT = "No finished report for this run."
_KINDS = set(KINDS_FOR["trace"]) | {"report"}


def _not_found() -> AppError:
    return AppError(ErrorCode.RUN_NOT_FOUND, _NO_REPORT, status_code=404)


@router.post(
    "/{run_id}/pdf",
    operation_id="createReportPdf",
    summary="The finished report as a PDF (built from the stored results; no model is called)",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {}}, "description": "The report as a PDF file."},
        404: {"description": "No such run, or no finished report for it."},
    },
)
async def create_report_pdf(run_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep) -> Response:
    async with database.user_session(user) as conn:
        run = (
            await conn.execute(
                text(
                    "select r.case_id, r.definition, r.status, c.code from public.workflow_runs r"
                    " join public.cases c on c.id = r.case_id and c.owner_user_id = r.owner_user_id"
                    " where r.id = :r and r.owner_user_id = :o"
                ),
                {"r": run_id, "o": user.user_id},
            )
        ).first()
        if run is None or run[1] != "case_analysis" or run[2] not in FINISHED:
            raise _not_found()
        case_id, code = run[0], str(run[3])
        titles = {
            str(r[0]): str(r[1])
            for r in (
                await conn.execute(
                    text("select id, title from public.documents where case_id = :c and owner_user_id = :o"),
                    {"c": case_id, "o": user.user_id},
                )
            ).all()
        }
    reader = ResultReader(database)
    results = await reader.load(user, run_id, case_id, "case_analysis", _KINDS)
    if results.report is None:
        raise _not_found()
    second = await reader.latest_run(user, case_id, "second_opinion")
    comparison_results = None
    if second is not None and second[1] == str(run_id):
        comparison_results = await reader.load(user, second[0], case_id, "second_opinion", {"comparison"})
    body = build_patient_pdf(results, titles, comparison_results=comparison_results, case_code=code)
    return Response(
        content=body,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="advisorai-report-{code}.pdf"',
            "Cache-Control": "no-store",
        },
    )
