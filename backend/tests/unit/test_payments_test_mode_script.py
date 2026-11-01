"""The test-mode payment script signs notices exactly the way the backend verifies them, and refuses a live key."""

import importlib.util
import json
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.credits.razorpay import webhook_signature_ok

SPEC = importlib.util.spec_from_file_location(
    "payments_check", Path(__file__).parents[2] / "scripts/payments_test_mode_check.py"
)
assert SPEC and SPEC.loader
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


def test_the_script_signs_what_the_backend_verifies() -> None:
    body = check.notice("payment.captured", "order_x", "pay_x", 19900, "INR")
    assert webhook_signature_ok(body, check.sign(body, "whsec_test"), SecretStr("whsec_test"))
    assert not webhook_signature_ok(body, check.sign(body, "other"), SecretStr("whsec_test"))
    event = json.loads(body)
    assert event["event"] == "payment.captured" and event["payload"]["payment"]["entity"]["amount"] == 19900


def test_a_refund_notice_carries_the_refund_entity() -> None:
    event = json.loads(check.notice("refund.processed", "order_x", "pay_x", 100, "INR", "rfnd_x"))
    assert event["payload"]["refund"]["entity"]["id"] == "rfnd_x"


def test_it_stops_when_the_environment_is_missing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("ROHINI_API_BASE_URL", "ROHINI_TEST_USER_JWT", "ADVISORAI_RAZORPAY_WEBHOOK_SECRET"):
        monkeypatch.delenv(name, raising=False)
    assert check.main() == 2
    out = capsys.readouterr().out
    assert "ROHINI_API_BASE_URL" in out and "FAIL" in out
