"""The kill switch (ADVISORAI_NEW_CASES_ENABLED off) also pauses SENDING a chat message; reading stays open, and an
urgent-help message is never blocked. Synthetic text only."""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.support import ISSUER, FakeDatabase, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
CASE = "33333333-3333-4333-8333-333333333333"
CHAT = f"/api/v1/cases/{CASE}/chat"
GATE_CODES = {"NEW_CASES_PAUSED", "NOT_INVITED"}


@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair()


def make_client(keys: KeyPair, **flags: Any) -> TestClient:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None, **flags)
    app = create_app(settings, database=FakeDatabase(row=None), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    return TestClient(app)


def auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


@pytest.fixture
def paused(keys: KeyPair) -> Iterator[TestClient]:
    with make_client(keys, new_cases_enabled=False) as c:
        yield c


def code_of(response: Any) -> str | None:
    code = response.json().get("error", {}).get("code")
    return code if isinstance(code, str) else None


def test_sending_a_chat_message_is_paused_with_the_friendly_message(
    paused: TestClient, keys: KeyPair
) -> None:
    response = paused.post(CHAT, headers=auth(keys), json={"message": "What does my report say?"})
    assert response.status_code == 423
    error = response.json()["error"]
    assert error["code"] == "NEW_CASES_PAUSED"
    assert "saved records are still available" in error["message"]
    assert response.headers["retry-after"] == "3600"


def test_reading_the_chat_stays_open(paused: TestClient, keys: KeyPair) -> None:
    assert code_of(paused.get(CHAT, headers=auth(keys))) not in GATE_CODES


@pytest.mark.parametrize("message", ["I want to die", "मैं मरना चाहता हूँ", "seene mein dard ho raha hai"])
def test_an_urgent_message_is_not_blocked_by_the_kill_switch(
    paused: TestClient, keys: KeyPair, message: str
) -> None:
    # It passes the gate; the case is "not found" only because this test has no database row.
    response = paused.post(CHAT, headers=auth(keys), json={"message": message})
    assert code_of(response) not in GATE_CODES


@pytest.mark.parametrize(
    ("message", "self_harm"),
    [
        ("seene mein dard ho raha hai", False),
        ("chest pain and I want to die", True),
        ("मैं मरना चाहता हूँ", True),
    ],
)
def test_when_paused_an_urgent_message_gets_only_the_urgent_text_and_no_model_answer(
    message: str, self_harm: bool
) -> None:
    import asyncio

    from app.chat.service import ChatService

    service = object.__new__(ChatService)  # _decide needs no database or model on this path
    drafts, counted = asyncio.run(
        service._decide(None, uuid.UUID(CASE), "en", message, 0, object(), paused=True)  # type: ignore[arg-type]
    )
    assert [d.kind for d in drafts] == ["urgent"] and counted is False
    assert ("Tele-MANAS" in drafts[0].text) is self_harm


def test_sending_is_open_by_default(keys: KeyPair) -> None:
    with make_client(keys) as c:
        response = c.post(CHAT, headers=auth(keys), json={"message": "What does my report say?"})
    assert code_of(response) not in GATE_CODES


def test_invite_only_never_blocks_chat_on_an_existing_case(keys: KeyPair) -> None:
    with make_client(keys, invite_only=True) as c:
        response = c.post(CHAT, headers=auth(keys), json={"message": "What does my report say?"})
    assert code_of(response) not in GATE_CODES
