"""Payment failures and webhook signature failures reach the optional alert webhook, by kind and a short code only.
With no webhook configured nothing is sent and nothing breaks."""

import uuid
from collections.abc import Mapping
from typing import Any

import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.alerts import _line
from app.core.errors import AppError
from app.credits.service import CreditService
from app.schemas.credits import ConfirmPayment
from tests.unit.test_credits_unit import (
    SECRET,
    WEBHOOK,
    FakeLedger,
    FakeRazorpay,
    bought,
    confirm_body,
    hook,
    send,
)

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


class Recorder:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Mapping[str, str | int] | None]] = []

    async def send(self, kind: str, detail: Mapping[str, str | int] | None = None) -> bool:
        self.sent.append((kind, detail))
        return True


def shop(alerts: Recorder | None) -> tuple[CreditService, FakeRazorpay, CurrentUser]:
    ledger, razor, user = FakeLedger(), FakeRazorpay(), CurrentUser(uuid.uuid4())
    ledger.seed(user.user_id, 1)
    service = CreditService(
        ledger,  # type: ignore[arg-type]
        payments_enabled=True,
        key_id="rzp_test_abcdef",
        key_secret=SECRET,
        webhook_secret=WEBHOOK,
        orders=razor,
        google_voided_token=SecretStr("voided-token-0123456789"),
        alerts=alerts,
    )
    return service, razor, user


async def test_a_bad_webhook_signature_raises_an_alert_with_no_payload() -> None:
    rec = Recorder()
    service, razor, user = shop(rec)
    order_id, payment = await bought(service, razor, user)
    raw = hook("payment.captured", order_id, payment, 79900)
    assert await service.webhook(raw, "0" * 64) is False
    assert rec.sent == [("webhook_signature_failure", {"reason": "razorpay"})]
    assert order_id not in str(rec.sent) and payment not in str(rec.sent)


async def test_a_bad_checkout_signature_raises_a_payment_failure_alert() -> None:
    rec = Recorder()
    service, razor, user = shop(rec)
    order_id, payment = await bought(service, razor, user)
    bad = ConfirmPayment(razorpay_order_id=order_id, razorpay_payment_id=payment, razorpay_signature="0" * 64)
    with pytest.raises(AppError):
        await service.confirm(user, bad)
    assert rec.sent == [("payment_failure", {"reason": "checkout_signature_rejected"})]


async def test_a_payment_failed_notice_and_an_amount_mismatch_raise_alerts() -> None:
    rec = Recorder()
    service, razor, user = shop(rec)
    order_id, payment = await bought(service, razor, user)
    await send(service, hook("payment.failed", order_id, payment, 79900), "evt_f")
    assert ("payment_failure", {"reason": "razorpay_payment_failed"}) in rec.sent
    await send(service, hook("payment.captured", order_id, payment, 1), "evt_m")
    assert ("payment_failure", {"reason": "amount_or_currency_mismatch"}) in rec.sent


async def test_a_wrong_voided_check_token_raises_an_alert() -> None:
    rec = Recorder()
    service, _, _ = shop(rec)
    service._google = object()  # type: ignore[assignment]
    with pytest.raises(AppError):
        await service.play_check_voided("wrong")
    assert rec.sent == [("webhook_signature_failure", {"reason": "play_voided_check_token"})]


async def test_good_traffic_raises_no_alert_and_no_webhook_configured_changes_nothing() -> None:
    rec = Recorder()
    service, razor, user = shop(rec)
    order_id, payment = await bought(service, razor, user)
    assert (await service.confirm(user, confirm_body(order_id, payment))).added == 5
    assert await send(service, hook("payment.captured", order_id, payment, 79900), "evt_ok") is True
    assert rec.sent == []
    quiet, razor2, user2 = shop(None)
    order2, pay2 = await bought(quiet, razor2, user2)
    assert await quiet.webhook(hook("payment.captured", order2, pay2, 79900), "0" * 64) is False


def test_the_alert_line_carries_only_kind_and_reason() -> None:
    detail: dict[str, Any] = {"reason": "razorpay", "email": "x@example.com", "order": "order_1"}
    assert _line("webhook_signature_failure", detail) == (
        "Rohini AI alert: webhook_signature_failure (reason=razorpay)"
    )
