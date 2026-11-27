"""The signed-in person's data rights: download everything held about them, withdraw every consent, and
write to us (privacy concern, wrong report, correction request) with a status they can see. See
company/engineering/gate-data-rights.md. No user id comes from the request: the token is the person."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import Field, StringConstraints

from app.api.dependencies import DataRightsServiceDep, client_ip
from app.auth.dependencies import CurrentUserDep
from app.schemas.common import WireModel

router = APIRouter(tags=["data-rights"])

_NO_STORE = {"Cache-Control": "no-store"}


class TicketIn(WireModel):
    kind: Literal["privacy_concern", "report_error", "correction", "other"]
    # Only for a wrong report: the case the report belongs to. It must be the caller's own case.
    case_id: Annotated[uuid.UUID, Field(strict=False)] | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]


class TicketCreated(WireModel):
    id: uuid.UUID


class Ticket(WireModel):
    id: uuid.UUID
    kind: str
    case_id: uuid.UUID | None = None
    message: str
    status: str
    resolution: str | None = None
    created_at: datetime
    updated_at: datetime


class ConsentWithdrawal(WireModel):
    share_links_revoked: int = Field(ge=0)
    notice_devices_removed: int = Field(ge=0)
    reminders_stopped: int = Field(ge=0)
    app_consent_cleared: bool


@router.get(
    "/me/data-export",
    operation_id="exportMyData",
    summary="Download everything the app holds about me, as one readable JSON file",
    response_class=Response,
    responses={200: {"content": {"application/json": {}}, "description": "The file (attachment)."}},
)
async def export_my_data(request: Request, user: CurrentUserDep, rights: DataRightsServiceDep) -> Response:
    body = await rights.export(user, client_ip=client_ip(request))
    return Response(
        content=body,
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="rohini-ai-my-data.json"',
            **_NO_STORE,
        },
    )


@router.post(
    "/me/consent/withdraw",
    response_model=ConsentWithdrawal,
    operation_id="withdrawAllConsents",
    summary="Withdraw every consent: revoke share links, stop notices and reminders, clear the app consent",
)
async def withdraw_all_consents(
    request: Request, user: CurrentUserDep, rights: DataRightsServiceDep
) -> ConsentWithdrawal:
    result = await rights.withdraw_all(user, client_ip=client_ip(request))
    return ConsentWithdrawal.model_validate(
        {
            "share_links_revoked": int(result.get("share_links_revoked", 0)),
            "notice_devices_removed": int(result.get("notice_devices_removed", 0)),
            "reminders_stopped": int(result.get("reminders_stopped", 0)),
            "app_consent_cleared": bool(result.get("app_consent_cleared", False)),
        }
    )


@router.post(
    "/me/support-tickets",
    status_code=status.HTTP_201_CREATED,
    response_model=TicketCreated,
    operation_id="createSupportTicket",
    summary="Send us a privacy concern, a wrong report or a correction request",
)
async def create_support_ticket(
    body: TicketIn, request: Request, user: CurrentUserDep, rights: DataRightsServiceDep
) -> TicketCreated:
    new_id = await rights.create_ticket(
        user, kind=body.kind, case_id=body.case_id, message=body.message, client_ip=client_ip(request)
    )
    return TicketCreated(id=new_id)


@router.get(
    "/me/support-tickets",
    response_model=list[Ticket],
    response_model_exclude_none=True,
    operation_id="listMySupportTickets",
    summary="My requests and their status",
)
async def list_my_support_tickets(user: CurrentUserDep, rights: DataRightsServiceDep) -> list[dict[str, Any]]:
    return await rights.my_tickets(user)
