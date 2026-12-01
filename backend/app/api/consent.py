"""/consent and /onboarding/tutorial: one versioned consent and a once-per-account tutorial (Rohini AI 2.0).

See docs/v2/api-contract.md. The owner is always the verified caller."""

from datetime import datetime
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Request
from pydantic import StringConstraints

from app.api.dependencies import DatabaseDep
from app.auth.dependencies import CurrentUserDep
from app.core.config import Settings
from app.schemas.common import WireModel
from app.services import consent as consent_service
from app.services.consent import ConsentState

router = APIRouter(tags=["onboarding"])

_VERSION = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,40}$")]


class ConsentStatus(WireModel):
    scope: Literal["account"]
    current_version: str
    current_policy_version: str
    accepted: bool
    accepted_version: str | None = None
    accepted_policy_version: str | None = None
    accepted_at: datetime | None = None
    requires_consent: bool


class ConsentAccept(WireModel):
    version: _VERSION
    policy_version: _VERSION
    scope: Literal["account"] = "account"


class TutorialStatus(WireModel):
    completed: bool
    completed_at: datetime | None = None


class TutorialAction(WireModel):
    action: Literal["complete", "reset"]


def _status(state: ConsentState) -> ConsentStatus:
    body: dict[str, object] = {
        "scope": consent_service.SCOPE,
        "current_version": state.current_version,
        "current_policy_version": state.current_policy_version,
        "accepted": state.accepted,
        "requires_consent": not state.accepted,
    }
    for key, value in (
        ("accepted_version", state.accepted_version),
        ("accepted_policy_version", state.accepted_policy_version),
        ("accepted_at", state.accepted_at),
    ):
        if value is not None:
            body[key] = value
    return ConsentStatus.model_validate(body)


def _tutorial(at: datetime | None) -> TutorialStatus:
    return TutorialStatus.model_validate({"completed": at is not None} | ({"completed_at": at} if at else {}))


@router.get(
    "/consent/status",
    response_model=ConsentStatus,
    response_model_exclude_none=True,
    operation_id="getConsentStatus",
    summary="Has this account accepted the CURRENT consent version?",
)
async def get_consent_status(request: Request, user: CurrentUserDep, database: DatabaseDep) -> ConsentStatus:
    settings = cast(Settings, request.app.state.settings)
    async with database.user_session(user) as conn:
        return _status(await consent_service.consent_state(conn, user.user_id, settings))


@router.post(
    "/consent",
    response_model=ConsentStatus,
    response_model_exclude_none=True,
    operation_id="acceptAccountConsent",
    summary="Accept the current consent version (once per version; repeating it changes nothing)",
    responses={409: {"description": "The version sent is not the current one (CONSENT_VERSION_MISMATCH)."}},
)
async def post_consent(
    body: ConsentAccept, request: Request, user: CurrentUserDep, database: DatabaseDep
) -> ConsentStatus:
    settings = cast(Settings, request.app.state.settings)
    async with database.user_session(user) as conn:
        return _status(
            await consent_service.accept_consent(
                conn, user.user_id, settings, body.version, body.policy_version
            )
        )


@router.get(
    "/onboarding/tutorial",
    response_model=TutorialStatus,
    response_model_exclude_none=True,
    operation_id="getTutorialStatus",
    summary="Has this account completed the tutorial?",
)
async def get_tutorial(user: CurrentUserDep, database: DatabaseDep) -> TutorialStatus:
    async with database.user_session(user) as conn:
        return _tutorial(await consent_service.tutorial_completed_at(conn, user.user_id))


@router.post(
    "/onboarding/tutorial",
    response_model=TutorialStatus,
    response_model_exclude_none=True,
    operation_id="setTutorialStatus",
    summary="Mark the tutorial complete, or reset it so it can be replayed",
)
async def post_tutorial(body: TutorialAction, user: CurrentUserDep, database: DatabaseDep) -> TutorialStatus:
    async with database.user_session(user) as conn:
        return _tutorial(await consent_service.set_tutorial(conn, user.user_id, body.action == "complete"))
