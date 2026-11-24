"""Launch safety: the kill switch (ADVISORAI_NEW_CASES_ENABLED) and the invite-only gate (ADVISORAI_INVITE_ONLY).

Synthetic ids and addresses only. Defaults must leave behaviour unchanged.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.launch_gate import check_new_work_allowed
from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from tests.support import ISSUER, FakeDatabase, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
OTHER = uuid.UUID("22222222-2222-4222-8222-222222222222")
CASE = "33333333-3333-4333-8333-333333333333"
GATE_CODES = {"NEW_CASES_PAUSED", "NOT_INVITED"}

# The gated writes. The body is empty on purpose: the gate must answer before anything else.
GATED = [
    ("post", "/api/v1/cases"),
    ("post", f"/api/v1/cases/{CASE}/documents/upload-url"),
    ("post", f"/api/v1/cases/{CASE}/documents/{CASE}/complete"),
    ("post", f"/api/v1/cases/{CASE}/analysis"),
    ("post", f"/api/v1/cases/{CASE}/reanalysis"),
]
READS = [("get", "/api/v1/cases"), ("get", f"/api/v1/cases/{CASE}/documents")]


@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair()


def make_client(keys: KeyPair, **flags: Any) -> TestClient:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None, **flags)
    app = create_app(settings, database=FakeDatabase(row=None), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    return TestClient(app)


def headers(keys: KeyPair, sub: uuid.UUID = USER, email: str | None = None) -> dict[str, str]:
    extra = {"email": email} if email else None
    return {"Authorization": f"Bearer {mint(keys, claims(sub, extra=extra))}"}


@pytest.fixture
def paused(keys: KeyPair) -> Iterator[TestClient]:
    with make_client(keys, new_cases_enabled=False) as c:
        yield c


def test_defaults_are_unchanged() -> None:
    s = Settings(environment="test", _env_file=None)
    assert s.new_cases_enabled is True
    assert s.invite_only is False
    assert s.invite_user_ids == [] and s.invite_emails == []


@pytest.mark.parametrize(("method", "path"), GATED)
def test_default_settings_never_answer_with_a_gate_code(keys: KeyPair, method: str, path: str) -> None:
    with make_client(keys) as c:
        response = getattr(c, method)(path, headers=headers(keys), json={})
    assert response.json().get("error", {}).get("code") not in GATE_CODES


@pytest.mark.parametrize(("method", "path"), GATED)
def test_kill_switch_pauses_new_work_with_a_friendly_message(
    paused: TestClient, keys: KeyPair, method: str, path: str
) -> None:
    response = getattr(paused, method)(path, headers=headers(keys), json={})
    assert response.status_code == 423
    error = response.json()["error"]
    assert error["code"] == "NEW_CASES_PAUSED"
    assert "temporarily paused" in error["message"]
    assert "saved records are still available" in error["message"]
    assert response.headers["retry-after"] == "3600"


@pytest.mark.parametrize(("method", "path"), READS)
def test_kill_switch_leaves_reading_open(paused: TestClient, keys: KeyPair, method: str, path: str) -> None:
    response = getattr(paused, method)(path, headers=headers(keys))
    assert response.json().get("error", {}).get("code") not in GATE_CODES


def test_kill_switch_still_requires_sign_in(paused: TestClient) -> None:
    response = paused.post("/api/v1/cases", json={})
    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), GATED)
def test_invite_only_with_an_empty_list_lets_nobody_in(keys: KeyPair, method: str, path: str) -> None:
    with make_client(keys, invite_only=True) as c:
        response = getattr(c, method)(path, headers=headers(keys), json={})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_INVITED"


def test_invite_only_lets_a_listed_user_id_through(keys: KeyPair) -> None:
    with make_client(keys, invite_only=True, invite_user_ids=[USER]) as c:
        listed = c.post("/api/v1/cases", headers=headers(keys), json={})
        other = c.post("/api/v1/cases", headers=headers(keys, OTHER), json={})
    assert listed.json().get("error", {}).get("code") not in GATE_CODES
    assert other.json()["error"]["code"] == "NOT_INVITED"


def test_invite_only_lets_a_listed_email_through_case_insensitively(keys: KeyPair) -> None:
    with make_client(keys, invite_only=True, invite_emails="  Tester@Example.test , ") as c:
        listed = c.post("/api/v1/cases", headers=headers(keys, email="TESTER@example.test"), json={})
        other = c.post("/api/v1/cases", headers=headers(keys, email="someone@example.test"), json={})
        none = c.post("/api/v1/cases", headers=headers(keys), json={})
    assert listed.json().get("error", {}).get("code") not in GATE_CODES
    assert other.json()["error"]["code"] == "NOT_INVITED"
    assert none.json()["error"]["code"] == "NOT_INVITED"


def test_invite_only_does_not_block_reading(keys: KeyPair) -> None:
    with make_client(keys, invite_only=True) as c:
        response = c.get("/api/v1/cases", headers=headers(keys))
    assert response.json().get("error", {}).get("code") not in GATE_CODES


def test_the_kill_switch_wins_over_a_listed_invite() -> None:
    settings = Settings(
        environment="test", _env_file=None, new_cases_enabled=False, invite_only=True, invite_user_ids=[USER]
    )
    with pytest.raises(AppError) as raised:
        check_new_work_allowed(settings, CurrentUser(USER))
    assert raised.value.code == "NEW_CASES_PAUSED"


def test_the_environment_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_NEW_CASES_ENABLED", "false")
    monkeypatch.setenv("ADVISORAI_INVITE_ONLY", "true")
    monkeypatch.setenv("ADVISORAI_INVITE_USER_IDS", f"{USER}, {OTHER}")
    monkeypatch.setenv("ADVISORAI_INVITE_EMAILS", "A@example.test,b@example.test")
    s = Settings(environment="test", _env_file=None)
    assert s.new_cases_enabled is False and s.invite_only is True
    assert s.invite_user_ids == [USER, OTHER]
    assert s.invite_emails == ["a@example.test", "b@example.test"]
