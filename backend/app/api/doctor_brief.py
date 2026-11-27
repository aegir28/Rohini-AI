"""GET /cases/{id}/doctor-brief: the one-page factual brief of the caller's OWN finished case (read-only).

Behind ADVISORAI_DOCTOR_BRIEF_ENABLED (default off: 404). Built from the stored case report by the pure
`build_doctor_brief`: no model call, no network, nothing written. Another person's case is the same 404 as
one that does not exist; a case with no finished analysis yet is `RUN_NOT_FOUND`.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Request

from app.api.dependencies import DatabaseDep
from app.api.results import _no_results, _results
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.schemas.errors import ErrorCode
from app.services.doctor_brief import DoctorBrief, build_doctor_brief

router = APIRouter(prefix="/cases/{case_id}/doctor-brief", tags=["doctor-brief"])


@router.get(
    "",
    response_model=DoctorBrief,
    operation_id="getDoctorBrief",
    summary="A one-page factual brief of the case, as the doctor would see it",
    responses={
        404: {"description": "No such case, no finished analysis yet, or the feature is switched off."}
    },
)
async def get_doctor_brief(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep, request: Request
) -> DoctorBrief:
    settings: Any = request.app.state.settings
    if not settings.doctor_brief_enabled:
        raise AppError(ErrorCode.NOT_FOUND, "This is not available.", status_code=404)
    results = await _results(request, user, database, case_id, "case-report")
    if results.case_report is None:
        raise _no_results()
    return build_doctor_brief(results.case_report)
