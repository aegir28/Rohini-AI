"""Razorpay: create an order, and verify the two signatures that prove a payment (the browser's confirmation
and the provider's webhook). Only the key id is ever sent to a browser; the secrets stay on the server and
are never logged."""

import hashlib
import hmac
import logging
from typing import Any, Protocol

import httpx
from pydantic import SecretStr

from app.core.errors import AppError
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.payments")
API = "https://api.razorpay.com/v1"


class OrderGateway(Protocol):
    async def create_order(self, amount_paise: int, receipt: str) -> str: ...


def checkout_signature_ok(order_id: str, payment_id: str, signature: str, secret: SecretStr) -> bool:
    """Razorpay Checkout's proof: HMAC-SHA256 of `order_id|payment_id` with the key secret."""
    expected = hmac.new(
        secret.get_secret_value().encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256
    )
    return hmac.compare_digest(expected.hexdigest(), signature)


def webhook_signature_ok(raw_body: bytes, signature: str, secret: SecretStr) -> bool:
    """The webhook's proof: HMAC-SHA256 of the raw request body with the webhook secret."""
    expected = hmac.new(secret.get_secret_value().encode(), raw_body, hashlib.sha256)
    return hmac.compare_digest(expected.hexdigest(), signature)


def unavailable() -> AppError:
    return AppError(ErrorCode.PAYMENTS_UNAVAILABLE, "Payments are not available right now.", status_code=503)


class RazorpayOrders:
    def __init__(self, key_id: str, key_secret: SecretStr, client: httpx.AsyncClient | None = None) -> None:
        self._auth = (key_id, key_secret.get_secret_value())
        self._client = client

    async def create_order(self, amount_paise: int, receipt: str) -> str:
        body: dict[str, Any] = {"amount": amount_paise, "currency": "INR", "receipt": receipt[:40]}
        try:
            if self._client is not None:
                response = await self._client.post(f"{API}/orders", json=body, auth=self._auth, timeout=15.0)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.post(f"{API}/orders", json=body, auth=self._auth, timeout=15.0)
            if response.status_code != 200:
                logger.warning("razorpay_order_failed status=%d", response.status_code)
                raise unavailable()
            order_id = response.json().get("id")
        except (httpx.HTTPError, ValueError):
            logger.warning("razorpay_order_unreachable")
            raise unavailable() from None
        if not isinstance(order_id, str) or not order_id:
            raise unavailable()
        return order_id
