"""The server runs the red-flag screen when a case is created, even if the client never did. Synthetic text only."""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.support import ISSUER, FakeDatabase, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")


@pytest.fixture(scope="module")
def keys() -> KeyPair:
    return make_keypair()


@pytest.fixture
def client(keys: KeyPair) -> Iterator[TestClient]:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None)
    app = create_app(settings, database=FakeDatabase(row=None), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def post(client: TestClient, keys: KeyPair, concern: str, **extra: Any) -> Any:
    body = {"concern": concern, "age_years": 40, "sex": "F", **extra}
    return client.post(
        "/api/v1/cases", headers={"Authorization": f"Bearer {mint(keys, claims(USER))}"}, json=body
    )


@pytest.mark.parametrize(
    ("concern", "category"),
    [
        ("I have chest pain right now", "cardiac"),
        ("I want to die", "self_harm"),
        ("मैं मरना चाहता हूँ", "self_harm"),
        ("seene mein dard ho raha hai", "cardiac"),
        ("saans nahi le pa raha", "breathing"),
        ("khoon nahi ruk raha", "bleeding"),
    ],
)
def test_a_red_flag_stops_case_creation_without_the_client_check(
    client: TestClient, keys: KeyPair, concern: str, category: str
) -> None:
    response = post(client, keys, concern)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "URGENT_HELP_NEEDED"
    assert error["details"] == {"red_flag": True, "category": category}
    assert "112" in error["message"]
    assert concern not in response.text  # the person's words are never echoed back


def test_self_harm_message_points_to_help_and_never_to_a_doctor_verdict(
    client: TestClient, keys: KeyPair
) -> None:
    message = post(client, keys, "I want to die").json()["error"]["message"]
    assert "not alone" in message and "112" in message


def test_the_proposed_treatment_text_is_screened_too(client: TestClient, keys: KeyPair) -> None:
    response = post(client, keys, "Reports review", proposed_treatment="suicidal thoughts")
    assert response.json()["error"]["code"] == "URGENT_HELP_NEEDED"


def test_an_ordinary_concern_is_not_stopped(client: TestClient, keys: KeyPair) -> None:
    response = post(client, keys, "Is angioplasty necessary now?")
    assert response.json().get("error", {}).get("code") != "URGENT_HELP_NEEDED"


def test_history_is_not_stopped(client: TestClient, keys: KeyPair) -> None:
    response = post(client, keys, "I had chest pain last year during exertion")
    assert response.json().get("error", {}).get("code") != "URGENT_HELP_NEEDED"


# ── the urgent-help text wins over the "paused" gate; the story reaches a case that already has files ────────────
def _paused_client(keys: KeyPair) -> TestClient:
    settings = Settings(
        environment="test", supabase_jwt_issuer=ISSUER, _env_file=None, new_cases_enabled=False
    )
    app = create_app(settings, database=FakeDatabase(row=None), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    return TestClient(app)


def test_an_emergency_is_answered_with_urgent_help_even_while_new_cases_are_paused(keys: KeyPair) -> None:
    with _paused_client(keys) as c:
        urgent = post(c, keys, "I have chest pain right now")
        ordinary = post(c, keys, "Is angioplasty necessary now?")
    assert urgent.status_code == 422 and urgent.json()["error"]["code"] == "URGENT_HELP_NEEDED"
    assert ordinary.status_code == 423 and ordinary.json()["error"]["code"] == "NEW_CASES_PAUSED"


def test_the_urgent_text_names_both_ambulance_numbers(client: TestClient, keys: KeyPair) -> None:
    message = post(client, keys, "I have chest pain right now").json()["error"]["message"]
    assert "112 or 108" in message


def put_concern(client: TestClient, keys: KeyPair, concern: str) -> Any:
    return client.put(
        f"/api/v1/cases/{uuid.uuid4()}/concern",
        headers={"Authorization": f"Bearer {mint(keys, claims(USER))}"},
        json={"concern": concern},
    )


@pytest.mark.parametrize(
    ("concern", "category"),
    [
        ("I have chest pain right now", "cardiac"),
        ("I want to die", "self_harm"),
        ("saans nahi le pa raha", "breathing"),
    ],
)
def test_the_story_sent_with_files_is_screened_by_the_server(
    client: TestClient, keys: KeyPair, concern: str, category: str
) -> None:
    response = put_concern(client, keys, concern)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "URGENT_HELP_NEEDED" and error["details"]["category"] == category
    assert concern not in response.text


def test_the_concern_endpoint_requires_sign_in_and_a_real_story(client: TestClient, keys: KeyPair) -> None:
    assert client.put(f"/api/v1/cases/{uuid.uuid4()}/concern", json={"concern": "x"}).status_code == 401
    assert put_concern(client, keys, "   ").status_code == 422
