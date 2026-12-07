"""/cases/{id}/documents: the document library and the secure two-step upload."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import DocumentServiceDep, client_ip
from app.api.launch_gate import require_new_work_allowed
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.schemas.case_api import DocumentItem, UploadUrlRequest, UploadUrlResponse
from app.schemas.common import WireModel
from app.schemas.errors import ErrorCode

router = APIRouter(prefix="/cases/{case_id}/documents", tags=["documents"], dependencies=PROFILE_SCOPED_CASE)

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No such case or document for this account."}
}


@router.get(
    "",
    response_model=list[DocumentItem],
    response_model_exclude_none=True,
    summary="The case's document library",
    operation_id="getDocuments",
    responses=_AUTH | _NOT_FOUND,
)
async def list_documents(
    case_id: uuid.UUID, user: CurrentUserDep, documents: DocumentServiceDep
) -> list[DocumentItem]:
    return await documents.list(user, case_id)


class ViewUrl(WireModel):
    url: str
    expires_in: int


@router.get(
    "/{document_id}/view-url",
    response_model=ViewUrl,
    summary="A short-lived address to show one of the caller's images in the report",
    operation_id="getDocumentViewUrl",
    responses=_AUTH | _NOT_FOUND,
)
async def get_view_url(
    case_id: uuid.UUID, document_id: uuid.UUID, request: Request, user: CurrentUserDep
) -> ViewUrl:
    service = request.app.state.document_urls
    if service is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Images are not available right now.", status_code=503)
    signed = await service.issue_download_url(
        user, document_id, client_ip=client_ip(request), case_id=case_id
    )
    return ViewUrl(url=signed.reveal(), expires_in=signed.expires_in)


@router.post(
    "/upload-url",
    response_model=UploadUrlResponse,
    summary="Get a short-lived signed URL to upload one file straight to private storage",
    operation_id="createUploadUrl",
    dependencies=[Depends(require_new_work_allowed)],
    responses=_AUTH | _NOT_FOUND | {409: {"description": "Document limit reached."}},
)
async def create_upload_url(
    case_id: uuid.UUID, body: UploadUrlRequest, user: CurrentUserDep, documents: DocumentServiceDep
) -> UploadUrlResponse:
    return await documents.create_upload(user, case_id, body)


@router.post(
    "/{document_id}/complete",
    response_model=DocumentItem,
    response_model_exclude_none=True,
    summary="Register the finished upload and validate the file (type, size, hash, pages)",
    operation_id="completeUpload",
    dependencies=[Depends(require_new_work_allowed)],
    responses=_AUTH | _NOT_FOUND | {409: {"description": "The file has not been uploaded yet."}},
)
async def complete_upload(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    user: CurrentUserDep,
    documents: DocumentServiceDep,
) -> DocumentItem:
    return await documents.complete_upload(user, case_id, document_id, client_ip=client_ip(request))


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove one document and its file",
    operation_id="removeDocument",
    responses=_AUTH | _NOT_FOUND,
)
async def remove_document(
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    user: CurrentUserDep,
    documents: DocumentServiceDep,
) -> Response:
    await documents.remove(user, case_id, document_id, client_ip=client_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
