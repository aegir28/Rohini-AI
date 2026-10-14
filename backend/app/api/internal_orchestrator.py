"""/internal/orchestrator/v1: the capability API n8n calls. Not part of the public contract.

Every call is HMAC-signed (timestamp window + body hash), so only n8n (holding the shared secret) can drive a
run, and only for a run id it was handed. Responses carry ids, statuses and counts, never case content.
It is excluded from the OpenAPI document and absent entirely unless `n8n_enabled`.
"""

import hashlib
import logging
import re
import uuid
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.core.config import Settings
from app.core.errors import AppError
from app.orchestration.contracts import (
    BeginRequest,
    BeginResult,
    FanoutPlan,
    FinishResult,
    ItemResult,
    SkipRequest,
    StageResult,
)
from app.orchestration.service import OrchestrationService, StageError
from app.orchestration.signing import (
    KEY_ID_HEADER,
    SIGNATURE_HEADER,
    SIGNED_BODY_HEADER,
    SIGNED_PATH_HEADER,
    SIGNER_HEADER,
    TIMESTAMP_HEADER,
    check,
    explain_mismatch,
    key_id,
)
from app.schemas.errors import ErrorCode

PREFIX = "/internal/orchestrator/v1"
logger = logging.getLogger("advisorai.orchestrator.auth")
# The one kind of call n8n signs ahead of time and sends later: a fan-out work item (see Settings).
_ITEM_PATH = re.compile(rf"^{re.escape(PREFIX)}/runs/[^/]+/stages/[^/]+/items/[^/]+$")


def max_skew_for(path: str, settings: Settings) -> int:
    return (
        settings.n8n_item_max_clock_skew_seconds
        if _ITEM_PATH.match(path)
        else settings.n8n_max_clock_skew_seconds
    )


def _clip(value: str | None) -> str:
    """A header value safe to log: printable, short, `-` when absent."""
    if not value:
        return "-"
    return "".join(c for c in value[:64] if c.isprintable() and not c.isspace()) or "-"


async def require_signature(request: Request) -> None:
    settings = cast(Settings, request.app.state.settings)
    secret = settings.n8n_hmac_secret
    if not settings.n8n_enabled or secret is None:
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
    body = await request.body()
    path = request.url.path
    reason, skew = check(
        secret.get_secret_value().encode(),
        request.method,
        path,
        body,
        request.headers.get(TIMESTAMP_HEADER),
        request.headers.get(SIGNATURE_HEADER),
        max_skew_seconds=max_skew_for(path, settings),
    )
    if reason is not None:
        # The caller only ever learns "Invalid signature". The server log says which rule failed: a
        # stale timestamp (the skew in seconds), a signature that does not match what the backend
        # computed for this method, path and body, or a malformed header. For a mismatch it logs what
        # the backend actually received: the path, the body length and the first 12 hex characters of
        # the body's SHA-256, to be compared with the body n8n hashed. No secret, no signature.
        cause = "-"
        if reason == "signature_mismatch":
            cause = explain_mismatch(
                secret.get_secret_value().encode(),
                path,
                body,
                request.headers.get(SIGNED_PATH_HEADER),
                request.headers.get(SIGNED_BODY_HEADER),
                request.headers.get(KEY_ID_HEADER),
            )
        logger.warning(
            "n8n request rejected reason=%s cause=%s signer=%s key_id=%s expected_key_id=%s method=%s "
            "path=%s body_bytes=%d body_sha256=%s content_type=%s skew_s=%s",
            reason,
            cause,
            _clip(request.headers.get(SIGNER_HEADER)),
            _clip(request.headers.get(KEY_ID_HEADER)),
            key_id(secret.get_secret_value().encode()),
            request.method,
            path,
            len(body),
            hashlib.sha256(body).hexdigest()[:12],
            request.headers.get("content-type", "-"),
            skew,
        )
        raise AppError(ErrorCode.UNAUTHENTICATED, "Invalid signature.", status_code=401)


def get_service(request: Request) -> OrchestrationService:
    service = request.app.state.orchestration
    if service is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return cast(OrchestrationService, service)


ServiceDep = Annotated[OrchestrationService, Depends(get_service)]
router = APIRouter(
    prefix=PREFIX, include_in_schema=False, dependencies=[Depends(require_signature)], tags=["internal"]
)


def _raise(exc: StageError) -> AppError:
    if exc.code == "run_not_found":
        return AppError(ErrorCode.NOT_FOUND, exc.code, status_code=404)
    if exc.code.endswith("_missing") or exc.code == "skip_condition_mismatch":
        return AppError(ErrorCode.CONFLICT, exc.code, status_code=409)
    return AppError(ErrorCode.VALIDATION_ERROR, exc.code, status_code=400)


@router.post("/runs/{run_id}/begin")
async def begin(run_id: uuid.UUID, body: BeginRequest, service: ServiceDep) -> BeginResult:
    try:
        return await service.begin(run_id, body.execution_id)
    except StageError as exc:
        raise _raise(exc) from None


@router.post("/runs/{run_id}/stages/{stage_id}", response_model=StageResult)
async def run_stage(run_id: uuid.UUID, stage_id: str, service: ServiceDep) -> StageResult | JSONResponse:
    """A stage that FAILED is not a 200 (n8n showed "Success" for failed stages and no report ever came).
    The body is still the stage result. 422 = final (never retried by n8n), 503 = retryable."""
    try:
        result = await service.run_stage(run_id, stage_id)
    except StageError as exc:
        raise _raise(exc) from None
    if result.status == "failed":
        return JSONResponse(result.model_dump(mode="json"), status_code=503 if result.retryable else 422)
    return result


@router.post("/runs/{run_id}/stages/{stage_id}/skip")
async def skip_stage(run_id: uuid.UUID, stage_id: str, body: SkipRequest, service: ServiceDep) -> StageResult:
    try:
        return await service.skip_stage(run_id, stage_id, body.reason)
    except StageError as exc:
        raise _raise(exc) from None


@router.post("/runs/{run_id}/stages/{stage_id}/plan")
async def fanout_plan(run_id: uuid.UUID, stage_id: str, service: ServiceDep) -> FanoutPlan:
    try:
        return await service.fanout_plan(run_id, stage_id)
    except StageError as exc:
        raise _raise(exc) from None


@router.post("/runs/{run_id}/stages/{stage_id}/items/{item_id}")
async def run_item(run_id: uuid.UUID, stage_id: str, item_id: str, service: ServiceDep) -> ItemResult:
    try:
        return await service.run_item(run_id, stage_id, item_id)
    except StageError as exc:
        raise _raise(exc) from None


@router.post("/runs/{run_id}/finish")
async def finish(run_id: uuid.UUID, service: ServiceDep) -> FinishResult:
    try:
        return await service.finish(run_id)
    except StageError as exc:
        raise _raise(exc) from None


@router.post("/executions/{execution_id}/fail")
async def fail_execution(execution_id: str, service: ServiceDep) -> FinishResult:
    """Called by the n8n error-recovery workflow. Unknown or already-finished executions are a 404 no-op."""
    result = await service.fail_execution(execution_id)
    if result is None:
        raise AppError(ErrorCode.NOT_FOUND, "No active run for this execution.", status_code=404)
    return result
