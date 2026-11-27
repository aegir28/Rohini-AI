"""Shared route dependencies: the services built in `create_app`, or `503` when one is not configured."""

from typing import Annotated, cast

from fastapi import Depends, Request

from app.billing.service import BillingService
from app.chat.service import ChatService
from app.core.errors import AppError
from app.credits.service import CreditService
from app.db.database import Database
from app.push.service import PushService
from app.schemas.errors import ErrorCode
from app.services.account import AccountService
from app.services.appointments import AppointmentService
from app.services.case_share import CaseShareService
from app.services.cases import CaseService
from app.services.clinic import ClinicService
from app.services.documents import DocumentService
from app.services.partners import PartnerService
from app.services.people import PeopleService
from app.services.visit import VisitService


def _service[T](value: T | None) -> T:
    if value is None:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "The service is not ready.", status_code=503)
    return value


def get_database(request: Request) -> Database:
    return cast(Database, _service(request.app.state.database))


def get_case_service(request: Request) -> CaseService:
    return cast(CaseService, _service(request.app.state.cases))


def get_document_service(request: Request) -> DocumentService:
    return cast(DocumentService, _service(request.app.state.documents))


def get_people_service(request: Request) -> PeopleService:
    return cast(PeopleService, _service(request.app.state.people))


def get_chat_service(request: Request) -> ChatService:
    return cast(ChatService, _service(request.app.state.chat))


def get_credit_service(request: Request) -> CreditService:
    return cast(CreditService, _service(request.app.state.credits))


def get_account_service(request: Request) -> AccountService:
    return cast(AccountService, _service(request.app.state.accounts))


def get_push_service(request: Request) -> PushService:
    return cast(PushService, _service(request.app.state.push))


def get_case_share_service(request: Request) -> CaseShareService:
    return cast(CaseShareService, _service(request.app.state.case_share))


def get_partner_service(request: Request) -> PartnerService:
    return cast(PartnerService, _service(request.app.state.partners))


def get_appointment_service(request: Request) -> AppointmentService:
    return cast(AppointmentService, _service(request.app.state.appointments))


def get_visit_service(request: Request) -> VisitService:
    """Visit Flow v2. While the flag is off every route that needs it answers 404, as if it did not exist."""
    if not request.app.state.settings.visit_flow_enabled:
        raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
    return cast(VisitService, _service(request.app.state.visit))


def get_clinic_service(request: Request) -> ClinicService:
    return cast(ClinicService, _service(request.app.state.clinic))


def get_billing_service(request: Request) -> BillingService:
    return cast(BillingService, _service(request.app.state.billing))


def client_ip(request: Request) -> str | None:
    """The peer address, for the audit log's HMAC only. Behind a proxy, run uvicorn with
    `--proxy-headers --forwarded-allow-ips=<proxy>` so this is the real client."""
    return request.client.host if request.client else None


DatabaseDep = Annotated[Database, Depends(get_database)]
CaseServiceDep = Annotated[CaseService, Depends(get_case_service)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
PeopleServiceDep = Annotated[PeopleService, Depends(get_people_service)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
CreditServiceDep = Annotated[CreditService, Depends(get_credit_service)]
AccountServiceDep = Annotated[AccountService, Depends(get_account_service)]
PushServiceDep = Annotated[PushService, Depends(get_push_service)]
CaseShareServiceDep = Annotated[CaseShareService, Depends(get_case_share_service)]
PartnerServiceDep = Annotated[PartnerService, Depends(get_partner_service)]
ClinicServiceDep = Annotated[ClinicService, Depends(get_clinic_service)]
AppointmentServiceDep = Annotated[AppointmentService, Depends(get_appointment_service)]
VisitServiceDep = Annotated[VisitService, Depends(get_visit_service)]
BillingServiceDep = Annotated[BillingService, Depends(get_billing_service)]
