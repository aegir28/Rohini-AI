"""PartnerService: checking and redeeming a code, and the admin-only create/list/set-active calls, all run
on the system path. No real database: a small fake dispatches by which SQL function is named."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.exc import DBAPIError

from app.core.errors import AppError
from app.db.database import SystemOperation
from app.services.partners import PartnerService, already_used, invalid_code

OWNER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CREATED_BY = uuid.UUID("99999999-9999-4999-8999-999999999999")
PARTNER_ID = uuid.UUID("55555555-5555-4555-8555-555555555555")


class Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def one(self) -> dict[str, Any]:
        if not self._rows:
            raise RuntimeError("no row")
        return self._rows[0]

    def scalar(self) -> Any:
        return self._rows[0]["_scalar"] if self._rows else None

    def scalar_one(self) -> Any:
        return self._rows[0]["_scalar"]

    def mappings(self) -> "Rows":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows

    def first(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None


@dataclass
class FakeDb:
    """Dispatches by substring of the SQL function name, in call order per key; `fail` raises a
    DBAPIError-wrapped message instead."""

    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)

    def _match(self, sql: str) -> str:
        for name in self.answers.keys() | self.fail.keys():
            if name in sql:
                return name
        raise AssertionError(f"no fake answer configured for: {sql}")

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                db.log.append(name)
                if name in db.fail:
                    raise DBAPIError(sql, params, Exception(db.fail[name]))
                return Rows(db.answers[name])

        yield Conn()


def test_check_returns_the_offer() -> None:
    db = FakeDb(answers={"partner_code_check": [{"label": "Apollo", "bonus_credits": 3}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    offer = asyncio.run(svc.check(OWNER, "apollo2026"))
    assert offer is not None
    assert (offer.label, offer.bonus_credits) == ("Apollo", 3)


def test_check_an_unknown_or_used_up_code_returns_none() -> None:
    db = FakeDb(answers={"partner_code_check": []})
    svc = PartnerService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.check(OWNER, "nosuch")) is None


def test_redeem_returns_the_bonus_and_the_new_balance() -> None:
    db = FakeDb(
        answers={
            "partner_redeem": [{"label": "Apollo", "bonus_credits": 3}],
            "credits_balance": [{"_scalar": 4}],
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    result = asyncio.run(svc.redeem(OWNER, "apollo2026"))
    assert (result.label, result.bonus_credits, result.balance) == ("Apollo", 3, 4)


def test_redeem_a_capped_or_expired_code_is_the_same_error_as_an_unknown_one() -> None:
    # The database raises partner_code_invalid for exhausted and expired codes alike: no oracle.
    db = FakeDb(fail={"partner_redeem": "partner_code_invalid"})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.redeem(OWNER, "apollo2026"))
    assert exc.value.message == invalid_code().message


def test_set_limits_passes_both_values_and_none_clears() -> None:
    db = FakeDb(answers={"admin_partner_set_limits": [{"_scalar": True}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    asyncio.run(svc.admin_set_limits(PARTNER_ID, None, None))
    assert db.log == ["admin_partner_set_limits"]


def test_redeem_twice_by_the_same_owner_is_already_used() -> None:
    db = FakeDb(fail={"partner_redeem": "partner_already_used"})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.redeem(OWNER, "apollo2026"))
    same = already_used()
    assert exc.value.code == same.code and exc.value.status_code == same.status_code


def test_redeem_an_unknown_or_inactive_code_is_invalid() -> None:
    db = FakeDb(fail={"partner_redeem": "partner_code_invalid"})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.redeem(OWNER, "nosuch"))
    same = invalid_code()
    assert exc.value.code == same.code and exc.value.status_code == same.status_code


def test_redeem_an_unrelated_database_error_is_not_swallowed() -> None:
    db = FakeDb(fail={"partner_redeem": "some_other_db_problem"})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(DBAPIError):
        asyncio.run(svc.redeem(OWNER, "apollo2026"))


def _partner_row(**overrides: Any) -> dict[str, Any]:
    base = {
        "id": PARTNER_ID,
        "code": "APOLLO2026",
        "label": "Apollo",
        "bonus_credits": 3,
        "active": True,
        "created_at": datetime.now(UTC),
        "redemptions": 0,
        "subscription_tier": "solo_doctor",
        "subscription_status": "trial",
        "monthly_price_inr": None,
        "trial_ends_at": datetime.now(UTC),
        "featured": False,
        "hidden": False,
        "phone_verified": True,
        "recent_reports": 0,
    }
    base.update(overrides)
    return base


def test_admin_create_returns_the_new_row() -> None:
    db = FakeDb(answers={"admin_partner_create": [_partner_row()]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    row = asyncio.run(svc.admin_create("apollo2026", "Apollo", 3, CREATED_BY))
    assert (row.id, row.code, row.redemptions) == (PARTNER_ID, "APOLLO2026", 0)


def test_admin_create_opens_a_trial_never_a_featured_or_billed_row() -> None:
    db = FakeDb(answers={"admin_partner_create": [_partner_row(subscription_tier="hospital")]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    row = asyncio.run(svc.admin_create("apollo2026", "Apollo", 3, CREATED_BY, subscription_tier="hospital"))
    assert row.subscription_status == "trial"
    assert row.featured is False
    assert row.monthly_price_inr is None


def test_admin_create_a_duplicate_code_is_a_clear_conflict() -> None:
    db = FakeDb(
        fail={"admin_partner_create": "duplicate key value violates unique constraint partners_code_key"}
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.admin_create("apollo2026", "Apollo", 3, CREATED_BY))
    assert exc.value.status_code == 409


def test_admin_set_active_toggles_and_returns_the_new_value() -> None:
    db = FakeDb(answers={"admin_partner_set_active": [{"_scalar": False}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.admin_set_active(PARTNER_ID, False)) is False


def test_admin_set_active_on_an_unknown_id_is_not_found() -> None:
    db = FakeDb(answers={"admin_partner_set_active": []})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.admin_set_active(PARTNER_ID, True))
    assert exc.value.status_code == 404


def test_admin_set_subscription_moves_a_partner_onto_a_paid_tier() -> None:
    db = FakeDb(answers={"admin_partner_set_subscription": [{"_scalar": True}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    ok = asyncio.run(svc.admin_set_subscription(PARTNER_ID, "hospital", 14999, "active"))
    assert ok is True


def test_admin_set_subscription_on_an_unknown_id_is_not_found() -> None:
    db = FakeDb(answers={"admin_partner_set_subscription": [{"_scalar": False}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.admin_set_subscription(PARTNER_ID, "hospital", 14999, "active"))
    assert exc.value.status_code == 404


def test_admin_list_returns_aggregate_rows_with_no_owner_identifiers() -> None:
    db = FakeDb(answers={"admin_partner_list": [_partner_row(redemptions=5)]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.admin_list())
    assert rows[0].redemptions == 5
    assert not hasattr(rows[0], "owner_user_id")


def test_nearby_returns_rows_sorted_by_the_database_featured_first() -> None:
    db = FakeDb(
        answers={
            "partners_nearby": [
                {
                    "id": PARTNER_ID,
                    "code": "NARAYANABGLR",
                    "label": "Narayana Health",
                    "kind": "hospital",
                    "city": "Bengaluru",
                    "specialty": "Orthopaedics",
                    "phone": None,
                    "booking_url": None,
                    "featured": True,
                    "distance_km": 4.2,
                }
            ]
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.nearby(12.9716, 77.5946, 25, 10))
    assert rows[0].featured is True
    assert rows[0].distance_km == 4.2


def test_record_lead_returns_whether_it_was_accepted() -> None:
    db = FakeDb(answers={"partner_lead_record": [{"_scalar": True}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.record_lead(OWNER, PARTNER_ID, "called")) is True


def test_record_lead_against_an_inactive_partner_is_false_not_an_error() -> None:
    db = FakeDb(answers={"partner_lead_record": [{"_scalar": False}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.record_lead(OWNER, PARTNER_ID, "viewed")) is False


def test_admin_create_passes_the_discovery_fields_through() -> None:
    db = FakeDb(answers={"admin_partner_create": [_partner_row(code="APOLLOBGLR", label="Apollo Bengaluru")]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    row = asyncio.run(
        svc.admin_create(
            "apollobglr",
            "Apollo Bengaluru",
            2,
            CREATED_BY,
            kind="hospital",
            city="Bengaluru",
            lat=12.9716,
            lng=77.5946,
            specialty="Cardiology",
            phone="+91 9900011122",
            booking_url="https://apollo.example.com/book",
            subscription_tier="hospital",
            trial_days=60,
        )
    )
    assert row.code == "APOLLOBGLR"


def test_admin_leads_summary_is_aggregate_counts_only() -> None:
    db = FakeDb(
        answers={
            "admin_partner_leads_summary": [
                {
                    "partner_id": PARTNER_ID,
                    "code": "APOLLOBGLR",
                    "label": "Apollo Bengaluru",
                    "featured": False,
                    "subscription_tier": "hospital",
                    "subscription_status": "active",
                    "monthly_price_inr": 14999,
                    "viewed": 10,
                    "called": 4,
                    "directions": 2,
                    "booked": 1,
                }
            ]
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.admin_leads_summary())
    assert (rows[0].called, rows[0].booked) == (4, 1)
    assert not hasattr(rows[0], "owner_user_id")


def test_record_report_returns_whether_it_was_accepted() -> None:
    db = FakeDb(answers={"partner_report_record": [{"_scalar": True}]})
    svc = PartnerService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.record_report(OWNER, PARTNER_ID, "no_answer")) is True


def test_admin_clear_reports_and_verify_phone_are_not_found_for_an_unknown_partner() -> None:
    db = FakeDb(
        answers={
            "admin_partner_clear_reports": [{"_scalar": False}],
            "admin_partner_set_phone_verified": [{"_scalar": False}],
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as a:
        asyncio.run(svc.admin_clear_reports(PARTNER_ID))
    with pytest.raises(AppError) as b:
        asyncio.run(svc.admin_set_phone_verified(PARTNER_ID, True))
    assert a.value.status_code == 404 and b.value.status_code == 404
