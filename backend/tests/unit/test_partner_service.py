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


def test_admin_create_returns_the_new_row() -> None:
    db = FakeDb(
        answers={
            "admin_partner_create": [
                {
                    "id": PARTNER_ID,
                    "code": "APOLLO2026",
                    "label": "Apollo",
                    "bonus_credits": 3,
                    "active": True,
                    "created_at": datetime.now(UTC),
                    "redemptions": 0,
                }
            ]
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    row = asyncio.run(svc.admin_create("apollo2026", "Apollo", 3, CREATED_BY))
    assert (row.id, row.code, row.redemptions) == (PARTNER_ID, "APOLLO2026", 0)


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


def test_admin_list_returns_aggregate_rows_with_no_owner_identifiers() -> None:
    db = FakeDb(
        answers={
            "admin_partner_list": [
                {
                    "id": PARTNER_ID,
                    "code": "APOLLO2026",
                    "label": "Apollo",
                    "bonus_credits": 3,
                    "active": True,
                    "created_at": datetime.now(UTC),
                    "redemptions": 5,
                }
            ]
        }
    )
    svc = PartnerService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.admin_list())
    assert rows[0].redemptions == 5
    assert not hasattr(rows[0], "owner_user_id")
