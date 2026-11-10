"""Firebase Cloud Messaging (HTTP v1): send one notification to one phone. The service account's JSON key
comes from the environment only; the access token it earns, the phone tokens and the key are never logged.
A failure never reaches the person: it becomes a short status word the caller acts on."""

import json
import logging
import time
from typing import Any, Literal, Protocol

import httpx
import jwt
from pydantic import SecretStr

logger = logging.getLogger("advisorai.push")
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
CHANNEL_ID = "summary_ready"

SendResult = Literal["sent", "invalid_token", "failed"]


class PushGateway(Protocol):
    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> SendResult: ...


class FcmGateway:
    def __init__(self, service_account_json: SecretStr, client: httpx.AsyncClient | None = None) -> None:
        try:
            info = json.loads(service_account_json.get_secret_value())
            self._email: str = info["client_email"]
            self._key: str = info["private_key"]
            self._project: str = info["project_id"]
            self._token_uri: str = info.get("token_uri", "https://oauth2.googleapis.com/token")
        except (ValueError, KeyError, TypeError):
            raise RuntimeError("ADVISORAI_FCM_SERVICE_ACCOUNT_JSON is not a service-account key") from None
        self._client = client or httpx.AsyncClient(timeout=15.0)
        self._access: tuple[str, float] | None = None

    async def _token(self) -> str:
        now = time.time()
        if self._access and self._access[1] - 60 > now:
            return self._access[0]
        assertion = jwt.encode(
            {
                "iss": self._email,
                "scope": SCOPE,
                "aud": self._token_uri,
                "iat": int(now),
                "exp": int(now) + 3000,
            },
            self._key,
            algorithm="RS256",
        )
        response = await self._client.post(
            self._token_uri,
            data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        )
        response.raise_for_status()
        body = response.json()
        self._access = (str(body["access_token"]), now + int(body.get("expires_in", 3000)))
        return self._access[0]

    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> SendResult:
        message: dict[str, Any] = {
            "token": token,
            "notification": {"title": title, "body": body},
            "data": data,
            # PRIVATE: the lock screen shows only that a notice arrived until the phone is unlocked.
            "android": {
                "priority": "HIGH",
                "notification": {"channel_id": CHANNEL_ID, "visibility": "PRIVATE"},
            },
        }
        try:
            response = await self._client.post(
                SEND_URL.format(project=self._project),
                headers={"Authorization": f"Bearer {await self._token()}"},
                json={"message": message},
            )
        except (httpx.HTTPError, ValueError, KeyError, jwt.PyJWTError):
            logger.warning("fcm_unreachable")
            return "failed"
        if response.status_code == 200:
            return "sent"
        # 404 UNREGISTERED: app removed or token rotated. 400 INVALID_ARGUMENT: not a token of this project.
        if response.status_code in (400, 404):
            logger.info("fcm_invalid_token status=%d", response.status_code)
            return "invalid_token"
        logger.warning("fcm_send_failed status=%d", response.status_code)
        return "failed"
