"""/cases/{case_id}/share-links and the public /shared/{token}: full request/response round trip."""

import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = uuid.UUID("22222222-2222-4222-8222-222222222222")
RUN = uuid.UUID("33333333-3333-4333-8333-333333333333")
LINK = uuid.UUID("44444444-4444-4444-8444-444444444444")


class Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def one(self) -> Any:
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
    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    fail: dict[str, str] = field(default_factory=dict)

    def _match(self, sql: str) -> str:
        for name in self.answers.keys() | self.fail.keys():
            if name in sql:
                return name
        raise AssertionError(f"no fake answer configured for: {sql}")

    @asynccontextmanager
    async def user_session(self, user: Any) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql = str(statement)
                name = db._match(sql)
                if name in db.fail:
                    raise DBAPIError(sql, params, Exception(db.fail[name]))
                return Rows(db.answers[name])

        yield Conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                return Rows(db.answers[db._match(str(statement))])

        yield Conn()


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def client(fake: FakeDb, keys: KeyPair) -> Iterator[TestClient]:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None)
    app = create_app(settings, database=fake, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


# ── the owner's own management ──────────────────────────────────────────────────────────────────
def test_create_returns_the_token_once(keys: KeyPair) -> None:
    expires = datetime.now(UTC) + timedelta(hours=24)
    fake = FakeDb(
        answers={"case_share_create": [{"id": LINK, "token": "the-raw-token", "expires_at": expires}]}
    )
    for c in client(fake, keys):
        r = c.post(
            f"/api/v1/cases/{CASE}/share-links",
            json={"run_id": str(RUN), "hours": 24, "note": "Dr Mehta"},
            headers=auth(keys),
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["token"] == "the-raw-token" and body["id"] == str(LINK)


def test_create_for_an_unfinished_run_is_a_clear_conflict(keys: KeyPair) -> None:
    fake = FakeDb(fail={"case_share_create": "run_not_shareable"})
    for c in client(fake, keys):
        r = c.post(f"/api/v1/cases/{CASE}/share-links", json={"run_id": str(RUN)}, headers=auth(keys))
        assert r.status_code == 409, r.text
        assert r.json()["error"]["code"] == "SHARE_LINK_NOT_READY"


def test_create_needs_sign_in(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys):
        r = c.post(f"/api/v1/cases/{CASE}/share-links", json={"run_id": str(RUN)})
        assert r.status_code == 401


def test_list_is_filtered_to_this_case_and_never_carries_the_token(keys: KeyPair) -> None:
    other_case = uuid.uuid4()
    now = datetime.now(UTC)
    fake = FakeDb(
        answers={
            "case_share_list": [
                {
                    "id": LINK,
                    "case_id": CASE,
                    "run_id": RUN,
                    "note": "Dr Mehta",
                    "created_at": now,
                    "expires_at": now + timedelta(hours=1),
                    "revoked_at": None,
                    "max_views": None,
                    "view_count": 0,
                    "last_viewed_at": None,
                },
                {
                    "id": uuid.uuid4(),
                    "case_id": other_case,
                    "run_id": RUN,
                    "note": None,
                    "created_at": now,
                    "expires_at": now + timedelta(hours=1),
                    "revoked_at": None,
                    "max_views": None,
                    "view_count": 0,
                    "last_viewed_at": None,
                },
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/share-links", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body) == 1 and body[0]["id"] == str(LINK) and body[0]["status"] == "active"
        assert "token" not in body[0]


def test_revoke(keys: KeyPair) -> None:
    fake = FakeDb(answers={"case_share_revoke": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.delete(f"/api/v1/cases/{CASE}/share-links/{LINK}", headers=auth(keys))
        assert r.status_code == 204


def test_feedback_list_filtered_to_this_case(keys: KeyPair) -> None:
    other_case = uuid.uuid4()
    now = datetime.now(UTC)
    fake = FakeDb(
        answers={
            "case_share_feedback_list": [
                {"link_id": LINK, "case_id": CASE, "rating": "accurate", "note": "good", "created_at": now},
                {
                    "link_id": uuid.uuid4(),
                    "case_id": other_case,
                    "rating": "not_useful",
                    "note": None,
                    "created_at": now,
                },
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get(f"/api/v1/cases/{CASE}/share-links/feedback", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body) == 1 and body[0]["rating"] == "accurate"


# ── the public path ──────────────────────────────────────────────────────────────────────────────
def test_open_shared_case_needs_no_authorization_header(keys: KeyPair) -> None:
    fake = FakeDb(
        answers={
            "case_share_resolve": [
                {"owner_user_id": USER, "case_id": CASE, "run_id": RUN, "case_report": {"hello": "doctor"}}
            ]
        }
    )
    for c in client(fake, keys):
        r = c.get("/api/v1/shared/aValidLookingToken1234567890")
        assert r.status_code == 200, r.text
        assert r.json() == {"case_report": {"hello": "doctor"}}
        assert r.headers["cache-control"] == "no-store"


def test_open_shared_case_with_a_bogus_token_is_404_not_a_crash(keys: KeyPair) -> None:
    fake = FakeDb(answers={"case_share_resolve": []})
    for c in client(fake, keys):
        r = c.get("/api/v1/shared/aValidLookingToken1234567890")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "NOT_FOUND"


def test_a_malformed_token_shape_is_a_422_before_any_database_call(keys: KeyPair) -> None:
    fake = FakeDb()  # no answers configured: a database call here would raise AssertionError
    for c in client(fake, keys):
        r = c.get("/api/v1/shared/tooShort")  # under the 16-character minimum
        assert r.status_code == 422
        r2 = c.get("/api/v1/shared/has a space in it!!")  # not the allowed character set
        assert r2.status_code == 422


def test_submit_feedback_through_the_public_route(keys: KeyPair) -> None:
    fake = FakeDb(answers={"case_share_feedback_submit": [{"_scalar": True}]})
    for c in client(fake, keys):
        r = c.post(
            "/api/v1/shared/aValidLookingToken1234567890/feedback",
            json={"rating": "accurate", "note": "Matches my read"},
        )
        assert r.status_code == 204


def test_submit_feedback_for_a_dead_link_is_404(keys: KeyPair) -> None:
    fake = FakeDb(answers={"case_share_feedback_submit": [{"_scalar": False}]})
    for c in client(fake, keys):
        r = c.post("/api/v1/shared/aValidLookingToken1234567890/feedback", json={"rating": "accurate"})
        assert r.status_code == 404


def test_submit_feedback_rejects_a_bad_rating_shape(keys: KeyPair) -> None:
    fake = FakeDb()
    for c in client(fake, keys):
        r = c.post(
            "/api/v1/shared/aValidLookingToken1234567890/feedback", json={"rating": "not_a_real_option"}
        )
        assert r.status_code == 422
