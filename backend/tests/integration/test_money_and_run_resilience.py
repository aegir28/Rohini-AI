# ruff: noqa: F811  (the imported `shop` fixture is re-declared as a test argument)
"""Credits and run state under replays, double submits, races and a late second finisher, on real Postgres.

Rules asserted: a payment adds credits once however many times it is reported; an analysis is charged once however many
times it is submitted; a run that does not finish gets its credit back exactly once; a run ends once (a late
finisher can neither flip its status nor refund a delivered analysis)."""

import asyncio
import uuid
from typing import Any

import pytest

from app.credits.ledger import CreditLedger
from app.db.database import Database
from app.orchestration.starter import AnalysisStarter
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from tests.integration.conftest import insert_case
from tests.integration.test_cases_and_documents import MakeUser
from tests.integration.test_credits import (
    Shop,
    checkout_signature,
    shop,  # noqa: F401
    sign,
    webhook_body,
)

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


class Quiet:
    def __init__(self) -> None:
        self.started: list[Any] = []

    async def start(self, message: Any) -> None:
        self.started.append(message)


def starter_for(
    database: Database,
) -> tuple[AnalysisStarter, PostgresOrchestrationStore, CreditLedger, Quiet]:
    ledger = CreditLedger(database)
    store = PostgresOrchestrationStore(database, ledger.refund_run)
    quiet = Quiet()
    return (
        AnalysisStarter(database, store, quiet, WorkflowRegistry.from_file(), ledger, 1),
        store,
        ledger,
        quiet,
    )


# ── payments ────────────────────────────────────────────────────────────────────────────────────
async def test_the_same_webhook_three_times_adds_the_credits_once(shop: Shop, make_user: MakeUser) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    raw = webhook_body("payment.captured", order["order_id"], "pay_replay_0001", order["amount_paise"])
    headers = {"X-Razorpay-Signature": sign(raw)}
    for _ in range(3):
        r = await shop.client.post("/api/v1/payments/razorpay/webhook", content=raw, headers=headers)
        assert r.status_code == 200
    assert await shop.balance(user) == 1 + 5


async def test_the_same_webhook_arriving_at_once_adds_the_credits_once(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    raw = webhook_body("payment.captured", order["order_id"], "pay_race_0001", order["amount_paise"])
    headers = {"X-Razorpay-Signature": sign(raw)}
    rs = await asyncio.gather(
        *(
            shop.client.post("/api/v1/payments/razorpay/webhook", content=raw, headers=headers)
            for _ in range(5)
        )
    )
    assert {r.status_code for r in rs} == {200}
    assert await shop.balance(user) == 1 + 5


async def test_a_double_clicked_confirmation_and_the_webhook_together_add_once(
    shop: Shop, make_user: MakeUser
) -> None:
    user = await make_user()
    order = await shop.order(user, "pack_5")
    pay = shop.capture(order)  # Razorpay says it is captured; without that a confirmation adds nothing
    confirm = {
        "razorpay_order_id": order["order_id"],
        "razorpay_payment_id": pay,
        "razorpay_signature": checkout_signature(order["order_id"], pay),
    }
    raw = webhook_body("payment.captured", order["order_id"], pay, order["amount_paise"])
    calls = [
        shop.client.post("/api/v1/credits/confirm", json=confirm, headers=shop.h(user)),
        shop.client.post("/api/v1/credits/confirm", json=confirm, headers=shop.h(user)),
        shop.client.post(
            "/api/v1/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": sign(raw)}
        ),
    ]
    rs = await asyncio.gather(*calls)
    assert {r.status_code for r in rs} == {200}
    assert sum(r.json()["added"] for r in rs[:2]) in (0, 5)  # the webhook or one confirmation added them
    assert await shop.balance(user) == 1 + 5


# ── analyses ────────────────────────────────────────────────────────────────────────────────────
async def test_double_submitting_one_analysis_request_charges_once_and_starts_one_run(
    database: Database, make_user: MakeUser
) -> None:
    starter, _, ledger, quiet = starter_for(database)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    await ledger.apply(user.user_id, 5, "admin_grant", f"admin:{uuid.uuid4()}")
    before = await ledger.balance(user.user_id)
    results = await asyncio.gather(
        *(starter.start(user, case_id, "double-submit-key-1") for _ in range(4)), return_exceptions=True
    )
    ok = [r for r in results if not isinstance(r, BaseException)]
    assert len({run for run, _ in ok}) == 1 and sum(1 for _, created in ok if created) == 1
    assert await ledger.balance(user.user_id) == before - 1
    assert len(quiet.started) == 1


async def test_two_different_requests_at_once_for_one_case_run_once_and_charge_once(
    database: Database, make_user: MakeUser
) -> None:
    starter, _, ledger, quiet = starter_for(database)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    await ledger.apply(user.user_id, 5, "admin_grant", f"admin:{uuid.uuid4()}")
    before = await ledger.balance(user.user_id)
    results = await asyncio.gather(
        starter.start(user, case_id, "race-key-0001"),
        starter.start(user, case_id, "race-key-0002"),
        return_exceptions=True,
    )
    started = [r for r in results if not isinstance(r, BaseException)]
    assert len(started) == 1 and len(quiet.started) == 1, results
    assert await ledger.balance(user.user_id) == before - 1  # the refused twin was refunded or never charged


# ── a run ends once ─────────────────────────────────────────────────────────────────────────────
async def test_a_run_that_fails_is_refunded_once_and_a_late_finisher_changes_nothing(
    database: Database, make_user: MakeUser
) -> None:
    starter, store, ledger, _ = starter_for(database)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    run, _ = await starter.start(user, case_id, "end-once-key-1")
    assert await ledger.balance(user.user_id) == 0
    fail = {"code": "x", "title": "x", "body": "x"}
    await asyncio.gather(*(store.finish_run(run, "failed", fail, []) for _ in range(3)))
    assert await ledger.balance(user.user_id) == 1
    await store.finish_run(run, "complete", None, [])  # a stalled worker finishing late
    assert (await store.get_run(run)).status == "failed"  # type: ignore[union-attr]
    assert await ledger.balance(user.user_id) == 1


async def test_a_delivered_run_cannot_be_failed_and_refunded_afterwards(
    database: Database, make_user: MakeUser
) -> None:
    starter, store, ledger, _ = starter_for(database)
    user = await make_user()
    case_id = (await insert_case(database, user, with_document=True))["case"]
    run, _ = await starter.start(user, case_id, "end-once-key-2")
    await store.finish_run(run, "complete", None, [])
    await store.finish_run(run, "failed", {"code": "watchdog", "title": "x", "body": "x"}, [])
    assert (await store.get_run(run)).status == "complete"  # type: ignore[union-attr]
    assert await ledger.balance(user.user_id) == 0  # the analysis was delivered, so it stays paid for
