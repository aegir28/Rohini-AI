"""CaseShareService: the owner's own calls run on the user (RLS) path; resolving a token and recording feedback
run on the system path. No real database: a small fake dispatches by which SQL function is named."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.exc import DBAPIError

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import SystemOperation
from app.services.case_share import CaseShareService, not_ready

USER = CurrentUser(user_id=uuid.UUID("11111111-1111-4111-8111-111111111111"))
CASE = uuid.UUID("22222222-2222-4222-8222-222222222222")
RUN = uuid.UUID("33333333-3333-4333-8333-333333333333")
LINK = uuid.UUID("44444444-4444-4444-8444-444444444444")


class Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def one(self) -> Any:
        if not self._rows:
            raise RuntimeError("no row")
        return type("Row", (), self._rows[0])()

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
    """Dispatches by substring of the SQL function name; `fail` raises a DBAPIError-wrapped message instead."""

    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)
    log: list[tuple[str, str]] = field(default_factory=list)  # (path, matched function)

    def _match(self, sql: str) -> str:
        for name in self.answers.keys() | self.fail.keys():
            if name in sql:
                return name
        raise AssertionError(f"no fake answer configured for: {sql}")

    @asynccontextmanager
    async def user_session(self, user: CurrentUser) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                db.log.append(("user", name))
                if name in db.fail:
                    raise DBAPIError(sql, params, Exception(db.fail[name]))
                return Rows(db.answers[name])

        yield Conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                db.log.append((str(operation), name))
                return Rows(db.answers[name])

        yield Conn()


def test_create_returns_the_token_and_expiry() -> None:
    expires = datetime.now(UTC) + timedelta(hours=24)
    db = FakeDb(answers={"case_share_create": [{"id": LINK, "token": "tok123", "expires_at": expires}]})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    link_id, token, exp = asyncio.run(svc.create(USER, CASE, RUN, 24, None, "Dr Mehta"))
    assert (link_id, token, exp) == (LINK, "tok123", expires)
    assert db.log == [("user", "case_share_create")]


def test_create_on_a_run_that_is_not_shareable_is_a_clear_error() -> None:
    db = FakeDb(fail={"case_share_create": "run_not_shareable"})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.create(USER, CASE, RUN, 24, None, None))
    assert exc.value is not None
    # not_ready() builds the exact same error, confirming the service recognises the database's own code
    same = not_ready()
    assert exc.value.code == same.code and exc.value.status_code == same.status_code


def test_an_unrelated_database_error_is_not_swallowed() -> None:
    db = FakeDb(fail={"case_share_create": "some_other_db_problem"})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    with pytest.raises(DBAPIError):
        asyncio.run(svc.create(USER, CASE, RUN, 24, None, None))


def test_list_returns_rows_with_a_computed_status() -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    future = datetime.now(UTC) + timedelta(hours=1)
    db = FakeDb(
        answers={
            "case_share_list": [
                {
                    "id": LINK,
                    "case_id": CASE,
                    "run_id": RUN,
                    "note": None,
                    "created_at": past,
                    "expires_at": future,
                    "revoked_at": None,
                    "max_views": None,
                    "view_count": 0,
                    "last_viewed_at": None,
                },
                {
                    "id": uuid.uuid4(),
                    "case_id": CASE,
                    "run_id": RUN,
                    "note": None,
                    "created_at": past,
                    "expires_at": past,  # already expired
                    "revoked_at": None,
                    "max_views": None,
                    "view_count": 0,
                    "last_viewed_at": None,
                },
                {
                    "id": uuid.uuid4(),
                    "case_id": CASE,
                    "run_id": RUN,
                    "note": None,
                    "created_at": past,
                    "expires_at": future,
                    "revoked_at": past,  # revoked wins over everything else
                    "max_views": None,
                    "view_count": 0,
                    "last_viewed_at": None,
                },
                {
                    "id": uuid.uuid4(),
                    "case_id": CASE,
                    "run_id": RUN,
                    "note": None,
                    "created_at": past,
                    "expires_at": future,
                    "revoked_at": None,
                    "max_views": 2,
                    "view_count": 2,  # cap reached
                    "last_viewed_at": None,
                },
            ]
        }
    )
    svc = CaseShareService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.list(USER))
    assert [r.status for r in rows] == ["active", "expired", "revoked", "exhausted"]


def test_revoke_returns_whether_a_row_was_actually_changed() -> None:
    db = FakeDb(answers={"case_share_revoke": [{"_scalar": True}]})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    assert asyncio.run(svc.revoke(USER, LINK)) is True


def test_feedback_list_is_read_on_the_user_path() -> None:
    db = FakeDb(
        answers={
            "case_share_feedback_list": [
                {
                    "link_id": LINK,
                    "case_id": CASE,
                    "rating": "accurate",
                    "note": None,
                    "created_at": datetime.now(UTC),
                }
            ]
        }
    )
    svc = CaseShareService(db)  # type: ignore[arg-type]
    rows = asyncio.run(svc.feedback(USER))
    assert rows[0].rating == "accurate"
    assert db.log == [("user", "case_share_feedback_list")]


def test_open_resolves_on_the_system_path_and_parses_the_payload() -> None:
    db = FakeDb(
        answers={
            "case_share_resolve": [
                {
                    "owner_user_id": USER.user_id,
                    "case_id": CASE,
                    "run_id": RUN,
                    "case_report": {"hello": "world"},
                }
            ]
        }
    )
    svc = CaseShareService(db)  # type: ignore[arg-type]
    resolved = asyncio.run(svc.open("some-token"))
    assert resolved.case_report == {"hello": "world"}
    assert db.log == [(str(SystemOperation.CASE_SHARE), "case_share_resolve")]


def test_open_parses_a_payload_sent_back_as_raw_json_text() -> None:
    db = FakeDb(
        answers={
            "case_share_resolve": [
                {"owner_user_id": USER.user_id, "case_id": CASE, "run_id": RUN, "case_report": '{"a": 1}'}
            ]
        }
    )
    svc = CaseShareService(db)  # type: ignore[arg-type]
    resolved = asyncio.run(svc.open("some-token"))
    assert resolved.case_report == {"a": 1}


def test_open_a_bad_token_is_not_found() -> None:
    db = FakeDb(answers={"case_share_resolve": []})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.open("wrong-token"))
    assert exc.value.status_code == 404


def test_submit_feedback_accepted() -> None:
    db = FakeDb(answers={"case_share_feedback_submit": [{"_scalar": True}]})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    asyncio.run(svc.submit_feedback("tok", "accurate", "looks right"))  # no exception


def test_submit_feedback_on_a_dead_link_is_not_found() -> None:
    db = FakeDb(answers={"case_share_feedback_submit": [{"_scalar": False}]})
    svc = CaseShareService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.submit_feedback("tok", "accurate", None))
    assert exc.value.status_code == 404


def test_submit_feedback_rejects_an_unknown_rating_before_touching_the_database() -> None:
    db = FakeDb()
    svc = CaseShareService(db)  # type: ignore[arg-type]
    with pytest.raises(AppError) as exc:
        asyncio.run(svc.submit_feedback("tok", "bogus", None))
    assert exc.value.status_code == 400
    assert db.log == []
