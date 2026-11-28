"""Deleting an account: the order of the steps, calm retryable failures, the audit entry with no personal content,
and the endpoint's guard. Fakes only; the SQL function is a dry-run plan (docs/account-deletion-plan.md)."""

import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.audit.writer import AuditAction
from app.auth.admin import AuthAdminError
from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.core.errors import AppError
from app.db.database import SystemOperation
from app.main import create_app
from app.services.account import AccountService, anonymous_target
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = uuid.UUID("33333333-3333-4333-8333-333333333333")
DOC = uuid.UUID("44444444-4444-4444-8444-444444444444")
COUNTS = {
    "people": 2,
    "cases": 3,
    "documents": 1,
    "reports": 2,
    "chat_messages": 5,
    "share_links": 1,
    "appointments": 0,
    "notice_devices": 1,
    "tickets": 0,
    "credit_orders": 1,
}


class Result:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return self._rows

    def scalar_one(self) -> Any:
        return self._rows[0]


class Connection:
    def __init__(self, log: list[str], rows: list[Any]) -> None:
        self._log = log
        self._rows = rows

    async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Result:
        sql = str(statement)
        if "my_data_counts" in sql:
            self._log.append("counts")
            return Result([COUNTS])
        self._log.append(
            "documents" if "public.documents" in sql else "erase" if "account_erase_prepare" in sql else sql
        )
        return Result(self._rows if "public.documents" in sql else [])


class Database:
    def __init__(self, log: list[str]) -> None:
        self.log = log
        self.operations: list[SystemOperation] = []

    @asynccontextmanager
    async def user_session(self, user: CurrentUser) -> AsyncIterator[Connection]:
        yield Connection(self.log, [(CASE, DOC)])

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> AsyncIterator[Connection]:
        self.operations.append(operation)
        yield Connection(self.log, [])


class Storage:
    def __init__(self, log: list[str], fail: bool = False) -> None:
        self.log = log
        self.fail = fail
        self.deleted: list[str] = []

    async def delete_objects(self, paths: list[Any]) -> None:
        from app.storage.gateway import StorageError

        if self.fail:
            raise StorageError("down")
        self.log.append("files")
        self.deleted += [str(p) for p in paths]


class Admin:
    def __init__(self, log: list[str], fail: bool = False) -> None:
        self.log = log
        self.fail = fail

    async def delete_user(self, user_id: uuid.UUID) -> None:
        if self.fail:
            raise AuthAdminError("down")
        self.log.append("auth-user")


class Audit:
    def __init__(self, log: list[str]) -> None:
        self.log = log
        self.entries: list[dict[str, Any]] = []

    async def record_completed(self, action: AuditAction, **kwargs: Any) -> None:
        self.log.append("audit")
        self.entries.append({"action": action, **kwargs})


def build(
    storage_fail: bool = False, admin_fail: bool = False
) -> tuple[AccountService, list[str], Storage, Audit, Database]:
    log: list[str] = []
    database, storage, audit = Database(log), Storage(log, storage_fail), Audit(log)
    service = AccountService(database, audit, storage, Admin(log, admin_fail))  # type: ignore[arg-type]
    return service, log, storage, audit, database


@pytest.mark.anyio
async def test_the_steps_run_in_a_safe_order_and_remove_the_files() -> None:
    service, log, storage, _, database = build()
    await service.delete(CurrentUser(USER), client_ip=None)
    assert log == ["documents", "counts", "files", "erase", "auth-user", "audit"]
    assert storage.deleted == [f"{USER}/{CASE}/{DOC}"]
    assert database.operations == [SystemOperation.ACCOUNT_ERASE]


@pytest.mark.anyio
async def test_the_audit_entry_has_no_actor_no_user_id_and_no_content() -> None:
    service, _, _, audit, _ = build()
    await service.delete(CurrentUser(USER), client_ip="203.0.113.7")
    (entry,) = audit.entries
    assert entry["action"] == AuditAction.DATA_DELETION
    assert entry["actor"] is None
    assert entry["target_type"] == "account"
    assert str(USER) not in entry["target_id"] and entry["target_id"] == anonymous_target(USER)
    assert entry["metadata"] == {"scope": "account", "count": 1}


@pytest.mark.anyio
async def test_a_file_failure_stops_before_anything_else_is_removed() -> None:
    service, log, _, audit, _ = build(storage_fail=True)
    with pytest.raises(AppError) as failed:
        await service.delete(CurrentUser(USER), client_ip=None)
    assert failed.value.status_code == 503
    assert log == ["documents", "counts"] and not audit.entries


@pytest.mark.anyio
async def test_a_sign_in_failure_is_a_calm_retryable_503_and_writes_no_audit_entry() -> None:
    service, log, _, audit, _ = build(admin_fail=True)
    with pytest.raises(AppError) as failed:
        await service.delete(CurrentUser(USER), client_ip=None)
    assert failed.value.status_code == 503
    assert "try again" in failed.value.message.lower()
    assert "audit" not in log and not audit.entries


@pytest.mark.anyio
async def test_without_the_admin_connection_nothing_is_touched() -> None:
    log: list[str] = []
    service = AccountService(Database(log), Audit(log), Storage(log), None)  # type: ignore[arg-type]
    with pytest.raises(AppError) as unavailable:
        await service.delete(CurrentUser(USER), client_ip=None)
    assert unavailable.value.status_code == 503 and log == []


# ── the endpoint ────────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair("key-1")


@pytest.fixture
def client(keys: KeyPair) -> Iterator[TestClient]:
    service, *_ = build()
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None)
    app = create_app(settings, database=Database([]), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    app.state.accounts = service
    with TestClient(app) as c:
        yield c


def headers(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def test_the_endpoint_needs_a_sign_in(client: TestClient) -> None:
    assert client.post("/api/v1/me/account-deletion", json={"confirm": "DELETE"}).status_code == 401


@pytest.mark.parametrize("body", [{}, {"confirm": "delete"}, {"confirm": True}, {"confirm": "yes"}])
def test_the_endpoint_refuses_anything_but_the_word_delete(
    client: TestClient, keys: KeyPair, body: dict[str, Any]
) -> None:
    assert client.post("/api/v1/me/account-deletion", json=body, headers=headers(keys)).status_code == 422


def test_the_endpoint_answers_204_when_confirmed(client: TestClient, keys: KeyPair) -> None:
    response = client.post("/api/v1/me/account-deletion", json={"confirm": "DELETE"}, headers=headers(keys))
    assert response.status_code == 204 and response.content == b""
