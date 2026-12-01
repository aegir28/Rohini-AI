"""/cases/{id}/second-opinion: upload the second doctor's document and compare it with the first analysis.

The second doctor's document uses the same secure two-step upload as every record (signed URL, then
`completeUpload` on the documents route) but is marked `second_opinion`, so it never mixes into the person's
own records and the first analysis never reads it. Starting the comparison picks the case's newest finished
analysis as the baseline here, under the caller's own RLS. The comparison never names a winner.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request, status

from app.api.dependencies import DatabaseDep, DocumentServiceDep
from app.api.orchestration import StartedRun
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.db import cases as case_repo
from app.orchestration.reader import ResultReader
from app.orchestration.starter import AnalysisStarter
from app.schemas.case_api import UploadUrlRequest, UploadUrlResponse
from app.schemas.comparison import SecondOpinionState
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found

router = APIRouter(prefix="/cases/{case_id}/second-opinion", tags=["second-opinion"])
_RESPONSES: dict[int | str, dict[str, Any]] = {404: {"description": "No such case for this account."}}


def _starter(request: Request) -> AnalysisStarter:
    starter = request.app.state.analysis_starter
    if starter is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Analysis is not available right now.", status_code=503)
    return starter  # type: ignore[no-any-return]


@router.get(
    "",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=SecondOpinionState,
    response_model_exclude_none=True,
    operation_id="getSecondOpinion",
    summary="Whether a second opinion has been added and compared",
    responses=_RESPONSES,
)
async def get_second_opinion(
    case_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep
) -> SecondOpinionState:
    async with database.user_session(user) as conn:
        if await case_repo.get_case(conn, user.user_id, case_id) is None:
            raise case_not_found()
    state, name = await ResultReader(database).second_opinion_state(user, case_id)
    body: dict[str, Any] = {"status": state}
    if name is not None:
        body["document_name"] = name
    return SecondOpinionState.model_validate(body)


@router.post(
    "/upload-url",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=UploadUrlResponse,
    operation_id="createSecondOpinionUploadUrl",
    summary="A short-lived signed URL to upload the second doctor's document",
    responses=_RESPONSES | {409: {"description": "Document limit reached."}},
)
async def create_second_opinion_upload_url(
    case_id: uuid.UUID, body: UploadUrlRequest, user: CurrentUserDep, documents: DocumentServiceDep
) -> UploadUrlResponse:
    return await documents.create_upload(user, case_id, body, role="second_opinion")


@router.post(
    "/analysis",
    dependencies=PROFILE_SCOPED_CASE,
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StartedRun,
    operation_id="startSecondOpinion",
    summary="Compare the second opinion with the first analysis (idempotent per Idempotency-Key)",
    responses=_RESPONSES
    | {409: {"description": "No finished analysis, no document, or a run is already active."}},
)
async def start_second_opinion(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    request: Request,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")],
) -> StartedRun:
    run_id, created = await _starter(request).start_second_opinion(user, case_id, idempotency_key)
    return StartedRun(run_id=str(run_id), created=created)
