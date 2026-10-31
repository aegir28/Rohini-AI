"""Razorpay: create an order, and verify the two signatures that prove a payment (the browser's confirmation
and the provider's webhook). Only the key id is ever sent to a browser; the secrets stay on the server and
are never logged."""

import hashlib
import hmac
import logging
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from pydantic import SecretStr

from app.core.errors import AppError
from app.schemas.errors import ErrorCode

logger = logging.getLogger("advisorai.payments")
API = "https://api.razorpay.com/v1"


@dataclass(frozen=True, slots=True)
class PaymentInfo:
    """What Razorpay itself says about a payment (never what the browser says)."""

    status: str  # created | authorized | captured | refunded | failed
    amount_minor: int  # paise for INR, cents for USD
    currency: str
    order_id: str | None


class OrderGateway(Protocol):
    async def create_order(self, amount_minor: int, currency: str, receipt: str) -> str: ...

    async def fetch_payment(self, payment_id: str) -> PaymentInfo: ...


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


def currency_unavailable() -> AppError:
    return AppError(
        ErrorCode.PAYMENTS_CURRENCY_UNAVAILABLE,
        "Payments in this currency are not available right now.",
        status_code=503,
    )


class RazorpayOrders:
    def __init__(self, key_id: str, key_secret: SecretStr, client: httpx.AsyncClient | None = None) -> None:
        self._auth = (key_id, key_secret.get_secret_value())
        self._client = client

    async def create_order(self, amount_minor: int, currency: str, receipt: str) -> str:
        body: dict[str, Any] = {"amount": amount_minor, "currency": currency, "receipt": receipt[:40]}
        try:
            if self._client is not None:
                response = await self._client.post(f"{API}/orders", json=body, auth=self._auth, timeout=15.0)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.post(f"{API}/orders", json=body, auth=self._auth, timeout=15.0)
            if response.status_code != 200:
                logger.warning("razorpay_order_failed status=%d currency=%s", response.status_code, currency)
                # Razorpay refuses an order in a currency the account may not take (for example when
                # international payments are not switched on) with a 400: the person is only told that this
                # currency is not available.
                if response.status_code == 400 and currency != "INR":
                    raise currency_unavailable()
                raise unavailable()
            order_id = response.json().get("id")
        except (httpx.HTTPError, ValueError):
            logger.warning("razorpay_order_unreachable")
            raise unavailable() from None
        if not isinstance(order_id, str) or not order_id:
            raise unavailable()
        return order_id

    async def fetch_payment(self, payment_id: str) -> PaymentInfo:
        """Asks Razorpay for the payment, so a credit is never added on the browser's word alone."""
        try:
            if self._client is not None:
                response = await self._client.get(
                    f"{API}/payments/{payment_id}", auth=self._auth, timeout=15.0
                )
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(f"{API}/payments/{payment_id}", auth=self._auth, timeout=15.0)
            if response.status_code != 200:
                logger.warning("razorpay_payment_lookup_failed status=%d", response.status_code)
                raise unavailable()
            data = response.json()
        except (httpx.HTTPError, ValueError):
            logger.warning("razorpay_payment_lookup_unreachable")
            raise unavailable() from None
        status, amount = data.get("status"), data.get("amount")
        currency, order_id = data.get("currency"), data.get("order_id")
        if not isinstance(status, str) or not isinstance(amount, int) or not isinstance(currency, str):
            raise unavailable()
        return PaymentInfo(status, amount, currency, order_id if isinstance(order_id, str) else None)
