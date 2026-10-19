"""Credits without a database: signature checks, the Razorpay order call, and the service's refusals."""

import hashlib
import hmac
import json
import uuid
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.credits.razorpay import RazorpayOrders, checkout_signature_ok, webhook_signature_ok
from app.credits.service import CreditService
from app.schemas.credits import ConfirmPayment, NewOrder

SECRET = SecretStr("unit-secret-0123456789")


def mac(secret: SecretStr, message: bytes) -> str:
    return hmac.new(secret.get_secret_value().encode(), message, hashlib.sha256).hexdigest()


def test_the_checkout_signature_is_order_pipe_payment() -> None:
    good = mac(SECRET, b"order_A|pay_B")
    assert checkout_signature_ok("order_A", "pay_B", good, SECRET)
    assert not checkout_signature_ok("order_A", "pay_C", good, SECRET)
    assert not checkout_signature_ok("order_A", "pay_B", good, SecretStr("another-secret-value"))


def test_the_webhook_signature_covers_the_raw_body() -> None:
    body = json.dumps({"event": "payment.captured"}).encode()
    assert webhook_signature_ok(body, mac(SECRET, body), SECRET)
    assert not webhook_signature_ok(body + b" ", mac(SECRET, body), SECRET)


@pytest.mark.anyio
async def test_an_order_is_created_with_basic_auth_and_the_amount_in_paise() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"].startswith("Basic ")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "order_XYZ123"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        order = await RazorpayOrders("rzp_test_abcdef", SECRET, client).create_order(5000, "jenny-1")
    assert order == "order_XYZ123" and seen["auth"]
    assert seen["body"] == {"amount": 5000, "currency": "INR", "receipt": "jenny-1"}


@pytest.mark.anyio
async def test_a_provider_failure_is_a_calm_503() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"description": "secret detail"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(AppError) as failed:
            await RazorpayOrders("rzp_test_abcdef", SECRET, client).create_order(5000, "r")
    assert failed.value.status_code == 503 and "secret" not in str(failed.value)


class NoLedger:
    """Any ledger call is a bug in these tests."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"unexpected ledger call: {name}")


@pytest.mark.anyio
async def test_without_payment_keys_buying_is_unavailable_and_never_touches_the_ledger() -> None:
    service = CreditService(NoLedger(), price_inr=50, max_per_order=20)  # type: ignore[arg-type]
    assert not service.can_buy
    user = CurrentUser(uuid.uuid4())
    with pytest.raises(AppError) as unavailable:
        await service.create_order(user, NewOrder(quantity=1))
    assert unavailable.value.status_code == 503
    confirm = ConfirmPayment(
        razorpay_order_id="order_A12345", razorpay_payment_id="pay_B12345", razorpay_signature="ab" * 16
    )
    with pytest.raises(AppError) as no_keys:
        await service.confirm(user, confirm)
    assert no_keys.value.status_code == 503
    with pytest.raises(AppError):
        await service.webhook(b"{}", "ab")
