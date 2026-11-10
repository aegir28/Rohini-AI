"""Register or remove the signed-in person's phone for "your summary is ready" notices."""

from typing import Annotated, Literal

from fastapi import APIRouter, Response, status
from pydantic import StringConstraints

from app.api.dependencies import PushServiceDep
from app.auth.dependencies import CurrentUserDep
from app.schemas.common import WireModel

router = APIRouter(tags=["push"])

Token = Annotated[str, StringConstraints(min_length=20, max_length=4096, pattern=r"^[A-Za-z0-9_:\-\.]+$")]


class PushDeviceInput(WireModel):
    token: Token
    locale: Literal["en", "hi", "hinglish"] = "en"


class PushDeviceRemoveInput(WireModel):
    token: Token


@router.post("/me/push-devices", status_code=status.HTTP_204_NO_CONTENT)
async def register_push_device(body: PushDeviceInput, user: CurrentUserDep, push: PushServiceDep) -> Response:
    await push.register(user, body.token, body.locale)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/push-devices/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_push_device(
    body: PushDeviceRemoveInput, user: CurrentUserDep, push: PushServiceDep
) -> Response:
    # POST, not DELETE with a body: some proxies drop a DELETE body, and the token must not be in the URL.
    await push.unregister(user, body.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
