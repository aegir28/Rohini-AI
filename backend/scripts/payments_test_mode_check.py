"""Test-mode payment check: success, failure, cancel, refund and a repeated webhook, against a RUNNING backend.

    uv run python scripts/payments_test_mode_check.py

Everything comes from environment variables (names only here, values never printed or written anywhere):

    ROHINI_API_BASE_URL               e.g. https://your-backend.onrender.com/api/v1
    ROHINI_TEST_USER_JWT              a normal signed-in test user's access token (never an administrator's)
    ADVISORAI_RAZORPAY_WEBHOOK_SECRET the SAME test-mode webhook secret the backend has

How it works: it asks the backend for a real order (POST /credits/orders, which creates it at Razorpay in TEST mode),
then sends the backend the signed notices Razorpay would send (payment.captured, payment.failed, refund.processed),
signed with the webhook secret, and reads the person's balance after each step. No card is needed.

Safety: it refuses to run unless the order Razorpay returns was made with a TEST key (`rzp_test_...`). A live key makes
it stop before any notice is sent. It prints PASS/FAIL per step and nothing secret.
Exit code 0 only when every step passes.
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from typing import Any

import httpx

PACK = os.environ.get("ROHINI_TEST_PACK", "pack_1")
CURRENCY = os.environ.get("ROHINI_TEST_CURRENCY", "INR")


def sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def notice(
    kind: str, order_id: str, payment_id: str, amount: int, currency: str, refund_id: str | None = None
) -> bytes:
    payment = {"entity": {"id": payment_id, "order_id": order_id, "amount": amount, "currency": currency}}
    payload: dict[str, Any] = {"payment": payment}
    if refund_id:
        payload["refund"] = {"entity": {"id": refund_id, "amount": amount, "payment_id": payment_id}}
    return json.dumps({"event": kind, "payload": payload}, separators=(",", ":")).encode()


class Check:
    def __init__(self) -> None:
        self.failed = 0

    def step(self, name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))
        if not ok:
            self.failed += 1


def main() -> int:
    base = os.environ.get("ROHINI_API_BASE_URL", "").rstrip("/")
    jwt = os.environ.get("ROHINI_TEST_USER_JWT", "")
    secret = os.environ.get("ADVISORAI_RAZORPAY_WEBHOOK_SECRET", "")
    missing = [
        n
        for n, v in (
            ("ROHINI_API_BASE_URL", base),
            ("ROHINI_TEST_USER_JWT", jwt),
            ("ADVISORAI_RAZORPAY_WEBHOOK_SECRET", secret),
        )
        if not v
    ]
    if missing:
        print("FAIL  environment variables not set: " + ", ".join(missing))
        return 2
    c = Check()
    http = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {jwt}"}, timeout=30.0)

    def balance() -> int:
        r = http.get("/credits")
        r.raise_for_status()
        return int(r.json()["balance"])

    def new_order() -> dict[str, Any]:
        r = http.post("/credits/orders", json={"pack_id": PACK, "currency": CURRENCY})
        if r.status_code != 201:
            raise SystemExit(
                f"FAIL  could not create an order (HTTP {r.status_code}): is the buy switch on in test mode?"
            )
        order: dict[str, Any] = r.json()
        if not str(order.get("key_id", "")).startswith("rzp_test_"):
            raise SystemExit(
                "STOP  the backend returned a key that is not a test key: nothing was sent. Use test mode only."
            )
        return order

    def send(body: bytes, event_id: str, good_signature: bool = True) -> int:
        sig = sign(body, secret) if good_signature else "0" * 64
        return http.post(
            "/payments/razorpay/webhook",
            content=body,
            headers={
                "X-Razorpay-Signature": sig,
                "X-Razorpay-Event-Id": event_id,
                "Content-Type": "application/json",
            },
        ).status_code

    start = balance()
    print(f"Start: balance {start} (pack {PACK}, {CURRENCY})")

    # 1. success: a captured payment adds the pack's reports
    o1 = new_order()
    pay1, qty = f"pay_test{uuid.uuid4().hex[:14]}", int(o1["quantity"])
    cap = notice("payment.captured", o1["order_id"], pay1, int(o1["amount_minor"]), o1["currency"])
    ev1 = f"evt_test_{uuid.uuid4().hex[:12]}"
    c.step("success: signed payment.captured accepted", send(cap, ev1) == 200)
    after = balance()
    c.step(f"success: balance went up by {qty}", after == start + qty, f"{start} -> {after}")

    # 2. repeated webhook: the same notice again changes nothing
    c.step("repeat: the same notice is accepted", send(cap, ev1) == 200)
    again = balance()
    c.step("repeat: balance unchanged (credited once)", again == after, f"{after} -> {again}")

    # 3. failure: a failed payment adds nothing
    o2 = new_order()
    failed = notice(
        "payment.failed",
        o2["order_id"],
        f"pay_test{uuid.uuid4().hex[:14]}",
        int(o2["amount_minor"]),
        o2["currency"],
    )
    c.step("failure: payment.failed accepted", send(failed, f"evt_test_{uuid.uuid4().hex[:12]}") == 200)
    c.step("failure: balance unchanged", balance() == again)

    # 4. cancel: an order nobody pays for adds nothing
    new_order()
    time.sleep(1)
    c.step("cancel: an unpaid order adds nothing", balance() == again)

    # 5. refund: the pack's reports are taken back
    refund = notice(
        "refund.processed",
        o1["order_id"],
        pay1,
        int(o1["amount_minor"]),
        o1["currency"],
        f"rfnd_test{uuid.uuid4().hex[:12]}",
    )
    c.step(
        "refund: signed refund.processed accepted", send(refund, f"evt_test_{uuid.uuid4().hex[:12]}") == 200
    )
    c.step("refund: balance back to the start", balance() == start, f"expected {start}")

    # 6. a notice with a wrong signature is refused and changes nothing
    c.step(
        "bad signature: refused with 400",
        send(cap, f"evt_test_{uuid.uuid4().hex[:12]}", good_signature=False) == 400,
    )
    c.step("bad signature: balance unchanged", balance() == start)

    print("RESULT: " + ("PASS" if not c.failed else f"FAIL ({c.failed} step(s))"))
    return 1 if c.failed else 0


if __name__ == "__main__":
    sys.exit(main())
