"""Google Play: read a one-time purchase, consume it, and list voided purchases, through the Google Play
Developer API
(androidpublisher v3). The service account's JSON key is read from the environment only; the token it earns,
the purchase
tokens and the key are never logged. A purchase token is only ever stored as a SHA-256 hash."""

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
import jwt
from pydantic import SecretStr

from app.core.errors import AppError
from app.credits.razorpay import unavailable
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.payments")
API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
SCOPE = "https://www.googleapis.com/auth/androidpublisher"

# purchases.products: purchaseState
PURCHASED, CANCELLED, PENDING = 0, 1, 2


@dataclass(frozen=True, slots=True)
class PlayPurchase:
    """What Google itself says about a purchase (never what the phone says)."""

    package_name: str
    product_id: str
    purchase_state: int  # 0 purchased, 1 cancelled, 2 pending
    order_id: str | None
    obfuscated_account_id: str | None
    consumed: bool
    quantity: int


@dataclass(frozen=True, slots=True)
class VoidedPurchase:
    order_id: str
    voided_time_ms: int


@dataclass(frozen=True, slots=True)
class PlaySubscription:
    """What Google itself says about a subscription purchase (subscriptionsv2). Used by clinic billing
    only."""

    product_id: str
    state: str  # Google's SUBSCRIPTION_STATE_* word
    expiry_time: str | None  # RFC 3339
    auto_renewing: bool
    acknowledged: bool
    latest_order_id: str | None
    obfuscated_account_id: str | None


class PlayGateway(Protocol):
    async def get_purchase(self, product_id: str, token: str) -> PlayPurchase: ...

    async def consume(self, product_id: str, token: str) -> None: ...

    async def voided_purchases(self, since_ms: int | None) -> list[VoidedPurchase]: ...


def account_hash(user_id: object) -> str:
    """The obfuscated account id the app attaches to every purchase: SHA-256 (hex, 64 chars) of the user id.
    It never
    leaves the phone as a user id, and the server compares it with the same hash of the signed-in user."""
    return hashlib.sha256(str(user_id).encode()).hexdigest()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class GooglePlayApi:
    """The real gateway. Failures become a calm 503; nothing from Google's answer reaches the person."""

    def __init__(
        self, package_name: str, service_account_json: SecretStr, client: httpx.AsyncClient | None = None
    ) -> None:
        self._package = package_name
        try:
            info = json.loads(service_account_json.get_secret_value())
            self._email: str = info["client_email"]
            self._key: str = info["private_key"]
            self._token_uri: str = info.get("token_uri", "https://oauth2.googleapis.com/token")
        except (ValueError, KeyError, TypeError):
            raise RuntimeError(
                "ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON is not a service-account key"
            ) from None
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

    async def _call(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            headers = {"Authorization": f"Bearer {await self._token()}"}
            return await self._client.request(method, url, headers=headers, **kwargs)
        except (httpx.HTTPError, ValueError, KeyError, jwt.PyJWTError):
            logger.warning("google_play_unreachable")
            raise unavailable() from None

    async def get_purchase(self, product_id: str, token: str) -> PlayPurchase:
        response = await self._call(
            "GET", f"{API}/{self._package}/purchases/products/{product_id}/tokens/{token}"
        )
        if response.status_code in (400, 404, 410):  # not a purchase of this app
            raise AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        if response.status_code != 200:
            logger.warning("google_play_lookup_failed status=%d", response.status_code)
            raise unavailable()
        try:
            body: dict[str, Any] = response.json()
            return PlayPurchase(
                package_name=self._package,
                product_id=product_id,
                purchase_state=int(body["purchaseState"]),
                order_id=body.get("orderId") or None,
                obfuscated_account_id=body.get("obfuscatedExternalAccountId") or None,
                consumed=int(body.get("consumptionState", 0)) == 1,
                quantity=int(body.get("quantity", 1)),
            )
        except (ValueError, KeyError, TypeError):
            raise unavailable() from None

    async def consume(self, product_id: str, token: str) -> None:
        response = await self._call(
            "POST", f"{API}/{self._package}/purchases/products/{product_id}/tokens/{token}:consume"
        )
        if response.status_code not in (200, 204):
            logger.warning("google_play_consume_failed status=%d", response.status_code)
            raise unavailable()

    async def voided_purchases(self, since_ms: int | None) -> list[VoidedPurchase]:
        found: list[VoidedPurchase] = []
        params: dict[str, Any] = {"type": 0, "maxResults": 100}  # type 0: in-app products only
        if since_ms is not None:
            params["startTime"] = since_ms
        for _ in range(20):  # at most 2000 per check
            response = await self._call(
                "GET", f"{API}/{self._package}/purchases/voidedpurchases", params=params
            )
            if response.status_code != 200:
                logger.warning("google_play_voided_failed status=%d", response.status_code)
                raise unavailable()
            try:
                body: dict[str, Any] = response.json()
                for item in body.get("voidedPurchases", []) or []:
                    if item.get("orderId"):
                        found.append(
                            VoidedPurchase(str(item["orderId"]), int(item.get("voidedTimeMillis", 0)))
                        )
                next_token = (body.get("tokenPagination") or {}).get("nextPageToken")
            except (ValueError, TypeError):
                raise unavailable() from None
            if not next_token:
                break
            params = {**params, "token": next_token}
        return found

    # ── subscriptions (clinic billing) ─────────────────────────────────────────────────────────────
    async def get_subscription(self, token: str) -> PlaySubscription:
        """purchases.subscriptionsv2.get: the one call that says whether a clinic's subscription is live."""
        response = await self._call("GET", f"{API}/{self._package}/purchases/subscriptionsv2/tokens/{token}")
        if response.status_code in (400, 404, 410):
            raise AppError(ErrorCode.PAYMENT_INVALID, "We could not confirm this purchase.", status_code=400)
        if response.status_code != 200:
            logger.warning("google_play_subscription_lookup_failed status=%d", response.status_code)
            raise unavailable()
        try:
            body: dict[str, Any] = response.json()
            item = (body.get("lineItems") or [{}])[0]
            ids = body.get("externalAccountIdentifiers") or {}
            return PlaySubscription(
                product_id=str(item["productId"]),
                state=str(body["subscriptionState"]),
                expiry_time=item.get("expiryTime") or None,
                auto_renewing=bool((item.get("autoRenewingPlan") or {}).get("autoRenewEnabled", False)),
                acknowledged=body.get("acknowledgementState") == "ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED",
                latest_order_id=body.get("latestOrderId") or None,
                obfuscated_account_id=ids.get("obfuscatedExternalAccountId") or None,
            )
        except (ValueError, KeyError, TypeError, IndexError):
            raise unavailable() from None

    async def acknowledge_subscription(self, product_id: str, token: str) -> None:
        """Google refunds a subscription that is not acknowledged within three days."""
        response = await self._call(
            "POST",
            f"{API}/{self._package}/purchases/subscriptions/{product_id}/tokens/{token}:acknowledge",
            json={},
        )
        if response.status_code not in (200, 204):
            logger.warning("google_play_subscription_ack_failed status=%d", response.status_code)
            raise unavailable()
