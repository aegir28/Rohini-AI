"""GET and update the signed-in user's own profile."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import Field, StringConstraints
from sqlalchemy import text

from app.api.dependencies import AccountServiceDep, DatabaseDep, client_ip
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.db.profiles import Profile, get_profile, record_consent
from app.schemas.common import WireModel
from app.schemas.errors import ErrorCode
from app.services.people import sync_self_from_profile

router = APIRouter(tags=["account"])


class MeResponse(WireModel):
    user_id: str
    display_name: str | None = None
    locale: str
    consented_at: datetime | None = None
    consent_version: str | None = None
    patient_age_years: int | None = None
    patient_age_months: int | None = None
    patient_age_group: str | None = None
    patient_sex: str | None = None
    data_mode: str


class ConsentInput(WireModel):
    version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,40}$")]


class AccountDeletionInput(WireModel):
    confirm: Literal["DELETE"]
    # False keeps the original answer (204, no body); true returns the deletion receipt (counts and what is kept).
    receipt: bool = False


class PatientProfileInput(WireModel):
    patient_age_years: int | None = Field(default=None, ge=0, le=120)
    patient_age_months: int | None = Field(default=None, ge=0, le=11)
    patient_age_group: (
        Literal["newborn", "infant", "child", "adolescent", "adult", "older_adult", "unknown"] | None
    ) = None
    patient_sex: Literal["F", "M", "X"] | None = None


def _me_body(profile: Profile, data_mode: str) -> MeResponse:
    body: dict[str, object] = {
        "user_id": str(profile.user_id),
        "locale": profile.locale,
        "data_mode": data_mode,
    }
    for key, value in (
        ("display_name", profile.display_name),
        ("consented_at", profile.consented_at),
        ("consent_version", profile.consent_version),
        ("patient_age_years", profile.patient_age_years),
        ("patient_age_months", profile.patient_age_months),
        ("patient_age_group", profile.patient_age_group),
        ("patient_sex", profile.patient_sex),
    ):
        if value is not None:
            body[key] = value
    return MeResponse.model_validate(body)


@router.get("/me", response_model=MeResponse, response_model_exclude_none=True, operation_id="getMe")
async def get_me(request: Request, user: CurrentUserDep, database: DatabaseDep) -> MeResponse:
    async with database.user_session(user) as connection:
        profile = await get_profile(connection, user.user_id)
    if profile is None:
        raise AppError(ErrorCode.PROFILE_NOT_FOUND, "Your profile could not be found.", status_code=404)
    return _me_body(profile, request.app.state.settings.data_mode)


@router.post(
    "/me/consent", response_model=MeResponse, response_model_exclude_none=True, operation_id="acceptConsent"
)
async def accept_consent(
    body: ConsentInput, request: Request, user: CurrentUserDep, database: DatabaseDep
) -> MeResponse:
    async with database.user_session(user) as connection:
        profile = await record_consent(connection, user.user_id, body.version)
    if profile is None:
        raise AppError(ErrorCode.PROFILE_NOT_FOUND, "Your profile could not be found.", status_code=404)
    return _me_body(profile, request.app.state.settings.data_mode)


@router.put(
    "/me/patient-profile",
    response_model=MeResponse,
    response_model_exclude_none=True,
    operation_id="updatePatientProfile",
)
async def update_patient_profile(
    body: PatientProfileInput, request: Request, user: CurrentUserDep, database: DatabaseDep
) -> MeResponse:
    async with database.user_session(user) as connection:
        await connection.execute(
            text(
                "update public.profiles set patient_age_years=:years, patient_age_months=:months, "
                "patient_age_group=:group_name, patient_sex=:sex, patient_profile_updated_at=now() "
                "where user_id=:user_id"
            ),
            {
                "years": body.patient_age_years,
                "months": body.patient_age_months,
                "group_name": body.patient_age_group,
                "sex": body.patient_sex,
                "user_id": user.user_id,
            },
        )
        profile = await get_profile(connection, user.user_id)
        if profile is not None:
            await sync_self_from_profile(
                connection, user.user_id
            )  # your own entry under Family is this profile
    if profile is None:
        raise AppError(ErrorCode.PROFILE_NOT_FOUND, "Your profile could not be found.", status_code=404)
    return _me_body(profile, request.app.state.settings.data_mode)


@router.post(
    "/me/account-deletion",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete my account and everything I stored",
    operation_id="deleteAccount",
    responses={
        200: {
            "description": "Only when the body asks for `receipt`: what was removed and what is kept, and why."
        },
        503: {"description": "Something could not be removed; nothing is lost, try again."},
    },
)
async def delete_account(
    body: AccountDeletionInput, request: Request, user: CurrentUserDep, accounts: AccountServiceDep
) -> Response:
    """Removes the person's files and rows and their sign-in. Paid orders stay without the owner; see
    docs/account-deletion-plan.md. The body must say `DELETE` so that a stray call cannot do this."""
    receipt = await accounts.delete(user, client_ip=client_ip(request))
    if body.receipt:
        return JSONResponse(receipt, headers={"Cache-Control": "no-store"})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
