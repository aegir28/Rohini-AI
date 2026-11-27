"""Data rights (gate data_rights_workflows): export, withdraw consent, tickets, the deletion receipt.
Fakes only: the SQL functions are checked as text in test_data_rights_migration.py and need a scratch database
(supabase/tests/database/37_data_rights.test.sql) to run."""

import json
import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import DBAPIError

from app.audit.writer import AuditAction, validate_metadata
from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.core.errors import AppError
from app.core.ratelimit import _applicable
from app.db.database import SystemOperation
from app.main import create_app
from app.services.data_rights import DataRightsService, build_receipt
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

ME = uuid.UUID("11111111-1111-4111-8111-111111111111")
OTHER = uuid.UUID("22222222-2222-4222-8222-222222222222")
CASE = uuid.UUID("33333333-3333-4333-8333-333333333333")
ADMIN = uuid.UUID("99999999-9999-4999-8999-999999999999")
NAME = "Asha Verma"  # synthetic fixture patient

EXPORT = {
    "format": "rohini-ai-export-v1",
    "account": {"user_id": str(ME), "email": "asha@example.com"},
    "people": [{"display_name": NAME, "relation": "self"}],
    "cases": [{"id": str(CASE), "title": "Sample knee case"}],
    "chat_messages": [{"content": "Is the dose ok?"}],
    "share_links": [{"note": "Dr Mehta"}],
    "appointments": [],
    "support_tickets": [],
}


class Result:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one(self) -> Any:
        return self._value

    def mappings(self) -> "Result":
        return self

    def all(self) -> list[Any]:
        return list(self._value)


class Connection:
    def __init__(self, db: "Database") -> None:
        self.db = db

    async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Result:
        sql = str(statement)
        self.db.calls.append((sql, params or {}))
        if self.db.raise_with:
            raise DBAPIError(sql, params, Exception(self.db.raise_with))
        if "export_my_data" in sql:
            return Result(self.db.export)
        if "consent_withdraw_all" in sql:
            return Result(
                {
                    "share_links_revoked": 2,
                    "notice_devices_removed": 1,
                    "reminders_stopped": 1,
                    "app_consent_cleared": True,
                }
            )
        if "support_ticket_create" in sql:
            return Result(uuid.UUID("44444444-4444-4444-8444-444444444444"))
        if "support_ticket_list_mine" in sql:
            return Result(self.db.tickets)
        if "admin_support_ticket_list" in sql:
            return Result(self.db.tickets)
        if "admin_support_ticket_set" in sql:
            return Result(self.db.found)
        return Result(None)


class Database:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.users: list[uuid.UUID] = []
        self.operations: list[SystemOperation] = []
        self.export: Any = EXPORT
        self.tickets: list[dict[str, Any]] = []
        self.raise_with: str | None = None
        self.found = True

    @asynccontextmanager
    async def user_session(self, user: CurrentUser) -> AsyncIterator[Connection]:
        self.users.append(user.user_id)
        yield Connection(self)

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> AsyncIterator[Connection]:
        self.operations.append(operation)
        yield Connection(self)


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    async def record_completed(self, action: AuditAction, **kwargs: Any) -> None:
        validate_metadata(kwargs.get("metadata") or {})  # the real writer's allow-list
        self.entries.append({"action": action, **kwargs})


def build() -> tuple[DataRightsService, Database, Audit]:
    db, audit = Database(), Audit()
    return DataRightsService(db, audit), db, audit  # type: ignore[arg-type]


# ── export ──────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_export_runs_as_the_caller_and_returns_readable_json() -> None:
    service, db, _ = build()
    body = await service.export(CurrentUser(ME), client_ip=None)
    assert db.users == [ME] and db.operations == []  # the person's own session, never the system path
    assert (
        "select public.export_my_data()" in db.calls[0][0] and db.calls[0][1] == {}
    )  # no id from the request
    document = json.loads(body)
    assert document["format"] == "rohini-ai-export-v1" and document["people"][0]["display_name"] == NAME
    assert b"\n  " in body  # indented, so a person can open it in a text editor
    assert str(OTHER) not in body.decode()


@pytest.mark.anyio
async def test_export_accepts_a_json_string_from_the_driver() -> None:
    service, db, _ = build()
    db.export = json.dumps(EXPORT)
    assert json.loads(await service.export(CurrentUser(ME), client_ip=None))["account"]["user_id"] == str(ME)


@pytest.mark.anyio
async def test_export_audit_entry_is_content_free() -> None:
    service, _, audit = build()
    await service.export(CurrentUser(ME), client_ip="203.0.113.7")
    (entry,) = audit.entries
    assert entry["action"] == AuditAction.DATA_EXPORT and entry["actor"] == ME
    assert entry["metadata"] == {"scope": "account", "count": len(EXPORT)}
    text = json.dumps(entry, default=str)
    for leaked in (NAME, "asha@example.com", "Is the dose ok", "Dr Mehta", "knee"):
        assert leaked not in text


# ── withdraw consent ────────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_withdraw_all_runs_the_one_function_as_the_caller_and_audits_counts_only() -> None:
    service, db, audit = build()
    result = await service.withdraw_all(CurrentUser(ME), client_ip=None)
    assert result["share_links_revoked"] == 2 and result["app_consent_cleared"] is True
    assert db.users == [ME] and "consent_withdraw_all" in db.calls[0][0]
    (entry,) = audit.entries
    assert entry["action"] == AuditAction.CONSENT_WITHDRAW
    assert entry["metadata"] == {"scope": "all", "count": 2}


# ── tickets ─────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.anyio
async def test_a_ticket_is_stored_through_the_function_and_audited_without_its_text() -> None:
    service, db, audit = build()
    new_id = await service.create_ticket(
        CurrentUser(ME), kind="privacy_concern", case_id=None, message=f"{NAME} saw my report", client_ip=None
    )
    assert str(new_id).startswith("44444444")
    assert db.calls[0][1] == {"k": "privacy_concern", "c": None, "m": f"{NAME} saw my report"}
    (entry,) = audit.entries
    assert entry["action"] == AuditAction.SUPPORT_TICKET_CREATE and entry["metadata"] == {
        "scope": "privacy_concern"
    }
    assert NAME not in json.dumps(entry, default=str)


@pytest.mark.anyio
@pytest.mark.parametrize(("detail", "status"), [("too many tickets", 429), ("case not found", 404)])
async def test_ticket_limits_become_calm_errors(detail: str, status: int) -> None:
    service, db, audit = build()
    db.raise_with = detail
    with pytest.raises(AppError) as failed:
        await service.create_ticket(
            CurrentUser(ME), kind="report_error", case_id=CASE, message="wrong", client_ip=None
        )
    assert failed.value.status_code == status and not audit.entries


@pytest.mark.anyio
async def test_admin_list_and_status_change_use_the_system_path_and_audit_the_status_only() -> None:
    service, db, audit = build()
    db.tickets = [{"id": "x", "kind": "report_error", "status": "open"}]
    assert (await service.admin_list(10))[0]["kind"] == "report_error"
    assert await service.admin_set(ADMIN, CASE, "resolved", "Thank you, fixed.", client_ip=None) is True
    assert db.operations == [SystemOperation.ADMIN_METRICS] * 2
    (entry,) = audit.entries
    assert entry["action"] == AuditAction.SUPPORT_TICKET_UPDATE and entry["metadata"] == {
        "status": "resolved"
    }
    db.found = False
    audit.entries.clear()
    assert await service.admin_set(ADMIN, CASE, "closed", None, client_ip=None) is False
    assert not audit.entries


# ── the endpoints ───────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair("key-1")


@pytest.fixture
def rig(keys: KeyPair) -> Iterator[tuple[TestClient, Database, Audit]]:
    service, db, audit = build()
    settings = Settings(
        environment="test", supabase_jwt_issuer=ISSUER, admin_user_ids=[ADMIN], _env_file=None
    )
    app = create_app(settings, database=Database(), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    app.state.data_rights = service
    with TestClient(app) as client:
        yield client, db, audit


def auth(keys: KeyPair, user: uuid.UUID = ME) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(user))}"}


def test_every_endpoint_needs_a_sign_in(rig: tuple[TestClient, Database, Audit]) -> None:
    client, _, _ = rig
    assert client.get("/api/v1/me/data-export").status_code == 401
    assert client.post("/api/v1/me/consent/withdraw").status_code == 401
    assert (
        client.post("/api/v1/me/support-tickets", json={"kind": "other", "message": "hello"}).status_code
        == 401
    )
    assert client.get("/api/v1/me/support-tickets").status_code == 401


def test_the_export_is_an_attachment_that_is_never_cached(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair
) -> None:
    client, db, _ = rig
    response = client.get("/api/v1/me/data-export", headers=auth(keys))
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["people"][0]["display_name"] == NAME
    assert db.users == [ME]  # the caller from the token, nothing else


def test_the_export_takes_no_id_from_the_request(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair
) -> None:
    client, db, _ = rig
    client.get(f"/api/v1/me/data-export?user_id={OTHER}&owner={OTHER}", headers=auth(keys))
    assert db.users == [ME] and all(str(OTHER) not in sql and not params for sql, params in db.calls)


def test_the_withdraw_endpoint_answers_with_counts(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair
) -> None:
    client, _, _ = rig
    response = client.post("/api/v1/me/consent/withdraw", headers=auth(keys))
    assert response.status_code == 200
    assert response.json() == {
        "share_links_revoked": 2,
        "notice_devices_removed": 1,
        "reminders_stopped": 1,
        "app_consent_cleared": True,
    }


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "other"},
        {"kind": "other", "message": "no"},
        {"kind": "nonsense", "message": "hello there"},
        {"kind": "other", "message": "x" * 2001},
        {"kind": "other", "message": "hello there", "owner_user_id": str(OTHER)},
        {"kind": "other", "message": "hello there", "status": "resolved"},
    ],
)
def test_a_ticket_body_is_strict(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair, body: dict[str, Any]
) -> None:
    client, db, _ = rig
    assert client.post("/api/v1/me/support-tickets", json=body, headers=auth(keys)).status_code == 422
    assert not db.calls


def test_a_ticket_is_created_and_my_requests_show_a_status(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair
) -> None:
    client, db, _ = rig
    created = client.post(
        "/api/v1/me/support-tickets",
        json={"kind": "report_error", "case_id": str(CASE), "message": "The report says the wrong medicine"},
        headers=auth(keys),
    )
    assert created.status_code == 201 and "id" in created.json()
    db.tickets = [
        {
            "id": uuid.UUID(created.json()["id"]),
            "kind": "report_error",
            "case_id": CASE,
            "message": "The report says the wrong medicine",
            "status": "in_review",
            "resolution": None,
            "created_at": datetime(2026, 11, 27, 10, tzinfo=UTC),
            "updated_at": datetime(2026, 11, 27, 11, tzinfo=UTC),
        }
    ]
    listed = client.get("/api/v1/me/support-tickets", headers=auth(keys))
    assert listed.status_code == 200 and listed.json()[0]["status"] == "in_review"
    assert "resolution" not in listed.json()[0]


def test_the_admin_console_is_hidden_from_everyone_else(
    rig: tuple[TestClient, Database, Audit], keys: KeyPair
) -> None:
    client, db, _ = rig
    assert client.get("/api/v1/admin/support-tickets", headers=auth(keys)).status_code == 404
    patch = client.patch(
        f"/api/v1/admin/support-tickets/{CASE}", json={"status": "closed"}, headers=auth(keys)
    )
    assert patch.status_code == 404 and not db.calls
    db.tickets = [{"id": "t1", "kind": "privacy_concern", "status": "open", "message": "hello"}]
    assert client.get("/api/v1/admin/support-tickets", headers=auth(keys, ADMIN)).json()[0]["id"] == "t1"
    ok = client.patch(
        f"/api/v1/admin/support-tickets/{CASE}",
        json={"status": "resolved", "resolution": "Done"},
        headers=auth(keys, ADMIN),
    )
    assert ok.status_code == 204
    db.found = False
    missing = client.patch(
        f"/api/v1/admin/support-tickets/{CASE}", json={"status": "closed"}, headers=auth(keys, ADMIN)
    )
    assert missing.status_code == 404
    bad = client.patch(
        f"/api/v1/admin/support-tickets/{CASE}", json={"status": "deleted"}, headers=auth(keys, ADMIN)
    )
    assert bad.status_code == 422


# ── rate limits ─────────────────────────────────────────────────────────────────────────────────
def test_the_export_and_tickets_are_rate_limited() -> None:
    export = _applicable("GET", "/api/v1/me/data-export")
    limits = {r.bucket: (r.limit, r.window_s) for r in export}
    assert limits["data_export"] == (3, 3_600) and limits["data_export_day"] == (10, 86_400)
    (ticket, *_) = _applicable("POST", "/api/v1/me/support-tickets")
    assert ticket.bucket == "support_ticket" and ticket.limit == 5 and ticket.window_s == 3_600
    assert _applicable("POST", "/api/v1/me/consent/withdraw")[0].bucket == "consent_withdraw"


# ── the deletion receipt ────────────────────────────────────────────────────────────────────────
def test_the_receipt_lists_what_was_removed_and_what_is_kept_and_why() -> None:
    receipt = build_receipt({"cases": 3, "people": 2, "documents": 1, "extra": 9}, 4)
    assert receipt["removed"]["cases"] == 3 and receipt["removed"]["chat_messages"] == 0
    assert "extra" not in receipt["removed"] and receipt["files_removed"] == 4
    kept = {r["item"]: r["reason"] for r in receipt["retained"]}
    assert set(kept) == {"paid_orders", "audit_log", "backups"} and all(len(v) > 20 for v in kept.values())
    assert "health" not in json.dumps(receipt["retained"]).replace("no health details", "")
    assert build_receipt(None, 0)["removed"] is None  # counts unavailable: said plainly, deletion still done
