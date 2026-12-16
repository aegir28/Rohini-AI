"""/cases/{id}/chat: ask short questions about ONE case.

Owner-only (another person's case is "not found"). The answer comes only from that case's report, Fact Ledger and the
person's own prescription review, plus general background passages with citations. Failures never reach the person as
errors: a reply that could not be given is a calm message."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Request

from app.api.dependencies import ChatServiceDep
from app.api.launch_gate import chat_paused
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.safety import warning_signs
from app.schemas.chat import AskRequest, ChatHistory, ChatReply

router = APIRouter(prefix="/cases/{case_id}/chat", tags=["chat"], dependencies=PROFILE_SCOPED_CASE)

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No such case for this account."}}


@router.get(
    "",
    response_model=ChatHistory,
    response_model_exclude_none=True,
    operation_id="getCaseChat",
    summary="The caller's questions about this case and the answers, with the questions left",
    responses=_AUTH | _NOT_FOUND,
)
async def get_chat(case_id: uuid.UUID, user: CurrentUserDep, chat: ChatServiceDep) -> ChatHistory:
    return await chat.history(user, case_id)


@router.post(
    "",
    response_model=ChatReply,
    response_model_exclude_none=True,
    operation_id="askAboutCase",
    summary="Ask one short question about this case",
    responses=_AUTH | _NOT_FOUND,
)
async def ask(
    case_id: uuid.UUID,
    body: AskRequest,
    request: Request,
    user: CurrentUserDep,
    chat: ChatServiceDep,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")
    ] = None,
) -> ChatReply:
    # Kill switch (ADVISORAI_NEW_CASES_ENABLED off): sending a message answers the friendly "paused" message, reading stays
    # open. The one exception is an urgent-help message (a red flag or self-harm words), which still gets the urgent text.
    paused = chat_paused(request)
    if paused is not None and warning_signs.urgent_category(body.message) is None:
        raise paused
    return await chat.ask(user, case_id, body, idempotency_key, paused=paused is not None)
