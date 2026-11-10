"""Push notifications: registering a phone, the Firebase sender, the notice itself, and the hook at the end of a run."""

import asyncio
import json
import re
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from app.orchestration.runner import LocalRunner
from app.push.fcm import FcmGateway, SendResult
from app.push.service import BODY, PushService
from tests.support import ISSUER, FakeDatabase, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = uuid.UUID("33333333-3333-4333-8333-333333333333")
TOKEN = "fcm-token-AAAA:BBBB_cccc-dddd.eeee"
ROOT = Path(__file__).resolve().parents[3]


# ── a database that returns phones ───────────────────────────────────────────────────────────────
class Rows:
    def __init__(self, rows: list[tuple[str, str]]) -> None:
        self._rows = rows

    def all(self) -> list[tuple[str, str]]:
        return self._rows


class PhonesDb:
    def __init__(self, phones: list[tuple[str, str]]) -> None:
        self.phones = phones
        self.log: list[tuple[str, SystemOperation | str, dict[str, Any]]] = []

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                db.log.append((str(statement), operation, dict(params or {})))
                return Rows(db.phones)

        yield Conn()

    @asynccontextmanager
    async def user_session(self, user: CurrentUser) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                db.log.append((str(statement), f"user:{user.user_id}", dict(params or {})))
                return Rows([])

        yield Conn()


class FakeGateway:
    def __init__(self, result: SendResult = "sent") -> None:
        self.result: SendResult = result
        self.sent: list[tuple[str, str, str, dict[str, str]]] = []

    async def send(self, token: str, title: str, body: str, data: dict[str, str]) -> SendResult:
        self.sent.append((token, title, body, data))
        return self.result


def service(phones: list[tuple[str, str]], gateway: FakeGateway | None) -> tuple[PushService, PhonesDb]:
    db = PhonesDb(phones)
    return PushService(db, gateway), db  # type: ignore[arg-type]


# ── the notice ───────────────────────────────────────────────────────────────────────────────────
def test_the_notice_says_only_that_a_summary_is_ready_in_the_phones_language() -> None:
    gateway = FakeGateway()
    svc, _ = service([("t-en", "en"), ("t-hi", "hi"), ("t-hl", "hinglish")], gateway)
    assert asyncio.run(svc.notify_summary_ready(USER, CASE)) == 3
    assert [s[2] for s in gateway.sent] == [BODY["en"], BODY["hi"], BODY["hinglish"]]
    assert {s[1] for s in gateway.sent} == {"Rohini AI"}
    # the only thing besides the words is the case id, so a tap can open it
    assert all(s[3] == {"kind": "summary_ready", "case_id": str(CASE)} for s in gateway.sent)


def test_no_notice_text_names_a_person_a_case_or_anything_medical() -> None:
    for text in BODY.values():
        assert len(text.split()) <= 5
        assert not re.search(r"\d|report|heart|scan|cancer|blood|result|diagnos", text, re.I)


def test_an_unknown_phone_language_falls_back_to_english() -> None:
    gateway = FakeGateway()
    svc, _ = service([("t", "fr")], gateway)
    asyncio.run(svc.notify_summary_ready(USER, CASE))
    assert gateway.sent[0][2] == BODY["en"]


def test_a_dead_token_is_forgotten_but_a_failed_send_keeps_the_phone() -> None:
    gone = FakeGateway("invalid_token")
    svc, db = service([("dead-token", "en")], gone)
    assert asyncio.run(svc.notify_summary_ready(USER, CASE)) == 0
    assert any("push_device_forget" in sql and params == {"token": "dead-token"} for sql, _, params in db.log)

    flaky = FakeGateway("failed")
    svc, db = service([("flaky-token", "en")], flaky)
    assert asyncio.run(svc.notify_summary_ready(USER, CASE)) == 0
    assert not any("push_device_forget" in sql for sql, _, _ in db.log)


def test_with_no_gateway_nothing_is_read_or_sent() -> None:
    svc, db = service([("t", "en")], None)
    assert asyncio.run(svc.notify_summary_ready(USER, CASE)) == 0
    assert db.log == []


def test_phones_are_read_and_forgotten_only_on_the_push_system_operation() -> None:
    svc, db = service([("t", "en")], FakeGateway("invalid_token"))
    asyncio.run(svc.notify_summary_ready(USER, CASE))
    assert {op for _, op, _ in db.log} == {SystemOperation.PUSH}


def test_registering_acts_as_the_signed_in_person() -> None:
    svc, db = service([], None)
    user = CurrentUser(user_id=USER)
    asyncio.run(svc.register(user, TOKEN, "hi"))
    asyncio.run(svc.register(user, TOKEN, "fr"))  # an unknown language is stored as English
    asyncio.run(svc.unregister(user, TOKEN))
    assert [(op, p) for _, op, p in db.log] == [
        (f"user:{USER}", {"token": TOKEN, "locale": "hi"}),
        (f"user:{USER}", {"token": TOKEN, "locale": "en"}),
        (f"user:{USER}", {"token": TOKEN}),
    ]


# ── Firebase ─────────────────────────────────────────────────────────────────────────────────────
def service_account() -> SecretStr:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    return SecretStr(
        json.dumps(
            {
                "client_email": "push@proj.iam.gserviceaccount.com",
                "private_key": pem,
                "project_id": "rohini-test",
                "token_uri": "https://oauth2.example/token",
            }
        )
    )


def fcm(handler: Any) -> FcmGateway:
    return FcmGateway(service_account(), httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def ok_token(request: httpx.Request) -> httpx.Response | None:
    if request.url.host == "oauth2.example":
        return httpx.Response(200, json={"access_token": "at-123", "expires_in": 3600})
    return None


def test_firebase_gets_a_private_high_priority_message_for_the_summary_channel() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if (r := ok_token(request)) is not None:
            return r
        seen.append(request)
        return httpx.Response(200, json={"name": "projects/rohini-test/messages/1"})

    result = asyncio.run(fcm(handler).send(TOKEN, "Rohini AI", "Your summary is ready.", {"case_id": "c1"}))
    assert result == "sent"
    request = seen[0]
    assert request.url.path == "/v1/projects/rohini-test/messages:send"
    assert request.headers["authorization"] == "Bearer at-123"
    message = json.loads(request.content)["message"]
    assert message["token"] == TOKEN
    assert message["notification"] == {"title": "Rohini AI", "body": "Your summary is ready."}
    assert message["data"] == {"case_id": "c1"}
    assert message["android"]["priority"] == "HIGH"
    assert message["android"]["notification"] == {"channel_id": "summary_ready", "visibility": "PRIVATE"}


@pytest.mark.parametrize(
    ("status", "expected"), [(404, "invalid_token"), (400, "invalid_token"), (500, "failed"), (403, "failed")]
)
def test_firebase_answers_become_a_short_status(status: int, expected: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return ok_token(request) or httpx.Response(status, json={"error": {"message": "secret detail"}})

    assert asyncio.run(fcm(handler).send(TOKEN, "t", "b", {})) == expected


def test_a_network_failure_is_a_failed_send_not_an_exception() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if (r := ok_token(request)) is not None:
            return r
        raise httpx.ConnectError("down")

    assert asyncio.run(fcm(handler).send(TOKEN, "t", "b", {})) == "failed"


def test_the_access_token_is_reused_until_it_nears_expiry() -> None:
    token_calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.example":
            token_calls.append(1)
            return httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
        return httpx.Response(200, json={})

    gateway = fcm(handler)
    asyncio.run(gateway.send(TOKEN, "t", "b", {}))
    asyncio.run(gateway.send(TOKEN, "t", "b", {}))
    assert len(token_calls) == 1


def test_a_key_that_is_not_a_service_account_is_refused_without_echoing_it() -> None:
    with pytest.raises(RuntimeError) as err:
        FcmGateway(SecretStr('{"nope": "super-secret-value"}'))
    assert "super-secret-value" not in str(err.value)


# ── the endpoints ────────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair("key-1")


@pytest.fixture
def database() -> FakeDatabase:
    return FakeDatabase(row=None)


@pytest.fixture
def client(keys: KeyPair, database: FakeDatabase) -> Iterator[TestClient]:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None)
    app = create_app(settings, database=database, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def push_statements(database: FakeDatabase) -> list[tuple[str, dict[str, Any]]]:
    # the app's own start-up also reads the database (the run watchdog), so look only at push statements
    return [(sql, params) for sql, params in database.executed if "push_device" in sql]


def auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def test_a_signed_in_person_registers_and_removes_their_phone(
    client: TestClient, keys: KeyPair, database: FakeDatabase
) -> None:
    r = client.post("/api/v1/me/push-devices", json={"token": TOKEN, "locale": "hi"}, headers=auth(keys))
    assert r.status_code == 204
    r = client.post("/api/v1/me/push-devices/remove", json={"token": TOKEN}, headers=auth(keys))
    assert r.status_code == 204
    assert [u.user_id for u in database.users] == [USER, USER]
    pushed = push_statements(database)
    assert "push_device_register" in pushed[0][0] and pushed[0][1] == {"token": TOKEN, "locale": "hi"}
    assert "push_device_unregister" in pushed[1][0] and pushed[1][1] == {"token": TOKEN}


def test_registering_needs_sign_in(client: TestClient, database: FakeDatabase) -> None:
    assert client.post("/api/v1/me/push-devices", json={"token": TOKEN}).status_code == 401
    assert database.users == []


@pytest.mark.parametrize("token", ["short", "x" * 5000, "has spaces in it, not a token!!", ""])
def test_a_malformed_token_is_refused_before_the_database(
    client: TestClient, keys: KeyPair, database: FakeDatabase, token: str
) -> None:
    r = client.post("/api/v1/me/push-devices", json={"token": token}, headers=auth(keys))
    assert r.status_code == 422
    assert push_statements(database) == []


def test_the_token_is_never_in_the_url(client: TestClient) -> None:
    paths = [p for p in client.app.openapi()["paths"] if "push" in p]  # type: ignore[attr-defined]
    assert paths and not any("{" in p for p in paths)


# ── the end of a run ─────────────────────────────────────────────────────────────────────────────
def runner(status: str | None, hook: Any) -> LocalRunner:
    run = SimpleNamespace(owner_user_id=USER, case_id=CASE, status=status)

    class Store:
        async def get_run(self, _id: uuid.UUID) -> Any:
            return None if status is None else run

    r = LocalRunner(None, Store())  # type: ignore[arg-type]
    r.set_finished_hook(hook)
    return r


@pytest.mark.parametrize(
    ("status", "called"),
    [("complete", True), ("partial", True), ("failed", False), ("running", False), (None, False)],
)
def test_only_a_run_with_a_summary_triggers_the_hook(status: str | None, called: bool) -> None:
    calls: list[tuple[uuid.UUID, uuid.UUID]] = []

    async def hook(owner: uuid.UUID, case: uuid.UUID) -> None:
        calls.append((owner, case))

    asyncio.run(runner(status, hook)._tell_finished(uuid.uuid4()))
    assert calls == ([(USER, CASE)] if called else [])


def test_a_failing_hook_never_fails_the_run() -> None:
    async def hook(owner: uuid.UUID, case: uuid.UUID) -> None:
        raise RuntimeError("fcm exploded")

    asyncio.run(runner("complete", hook)._tell_finished(uuid.uuid4()))  # must not raise


# ── the migration ────────────────────────────────────────────────────────────────────────────────
def test_the_migration_gives_nobody_direct_access_to_the_tokens() -> None:
    sql = (ROOT / "supabase/migrations/20261110000001_push_devices.sql").read_text()
    assert "enable row level security" in sql and "force row level security" in sql
    assert "revoke all on public.push_devices from public, anon, authenticated, service_role;" in sql
    assert not re.search(r"grant\s+(select|insert|update|delete)[^;]*push_devices", sql, re.I)
    assert "references auth.users (id) on delete cascade" in sql  # deleting the account deletes the phones
    # the system role reads and forgets; people only register and remove their own phone
    assert "grant execute on function public.push_devices_for_owner(uuid) to app_system;" in sql
    assert "grant execute on function public.push_device_forget(text) to app_system;" in sql
    assert "grant execute on function public.push_device_register(text, text) to authenticated;" in sql
    reads = sql[
        sql.index("function public.push_devices_for_owner") : sql.index("function public.push_device_forget")
    ]
    assert "authenticated" not in reads.replace(
        "revoke all on function public.push_devices_for_owner(uuid) from public, anon, authenticated, service_role;",
        "",
    )
    assert "security definer set search_path = ''" in sql
    assert (ROOT / "supabase/rollback/20261110000001_push_devices.down.sql").exists()
