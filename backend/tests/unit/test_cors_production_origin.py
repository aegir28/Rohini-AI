"""The deployed frontend (https://sevoai.netlify.app) must be able to call the backend from the browser.

CORS is configured only through `ADVISORAI_CORS_ORIGINS` (comma-separated, explicit origins, wildcard refused). A set
environment variable REPLACES the default (`http://localhost:3000`), so the production value lists both. The preflight
for `GET /api/v1/me` with an `Authorization` header must pass, an unrelated origin must not, and credentials mode
stays off (the API uses a bearer token, never cookies)."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from app.core.config import Settings
from app.main import create_app

PRODUCTION = "https://sevoai.netlify.app"
LOCAL = "http://localhost:3000"
ME = "/api/v1/me"


def _client(origins: str | None, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    if origins is None:
        monkeypatch.delenv("ADVISORAI_CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("ADVISORAI_CORS_ORIGINS", origins)
    return TestClient(create_app(Settings(environment="test", _env_file=None)))


@pytest.fixture
def prod(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with _client(f"{PRODUCTION},{LOCAL}", monkeypatch) as c:
        yield c


def _preflight(client: TestClient, origin: str, headers: str = "authorization") -> Response:
    response: Response = client.options(
        ME,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": headers,
        },
    )
    return response


def test_the_environment_variable_lists_the_production_origin_and_keeps_localhost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ADVISORAI_CORS_ORIGINS", f"{PRODUCTION},{LOCAL}")
    assert Settings(environment="test", _env_file=None).cors_origins == [PRODUCTION, LOCAL]


def test_the_production_origin_passes_the_preflight_for_me_with_an_authorization_header(
    prod: TestClient,
) -> None:
    response = _preflight(prod, PRODUCTION)
    assert response.status_code == 200
    headers = response.headers
    assert headers["access-control-allow-origin"] == PRODUCTION
    assert "authorization" in headers["access-control-allow-headers"].lower()
    assert "GET" in headers["access-control-allow-methods"]
    assert "access-control-allow-credentials" not in headers  # bearer token, no cookies


def test_localhost_development_still_passes(prod: TestClient) -> None:
    response = _preflight(prod, LOCAL)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == LOCAL


@pytest.mark.parametrize(
    "origin",
    ["https://evil.example", "https://sevoai.netlify.app.evil.example", "http://sevoai.netlify.app", "null"],
)
def test_an_unrelated_origin_is_rejected(prod: TestClient, origin: str) -> None:
    response = _preflight(prod, origin)
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    plain = prod.get(ME, headers={"Origin": origin})
    assert "access-control-allow-origin" not in plain.headers


def test_a_wildcard_is_never_returned_or_accepted(prod: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _preflight(prod, PRODUCTION).headers["access-control-allow-origin"] != "*"
    monkeypatch.setenv("ADVISORAI_CORS_ORIGINS", "*")
    with pytest.raises(ValueError, match="wildcard"):
        Settings(environment="test", _env_file=None)


def test_an_error_response_still_carries_the_cors_header_so_the_browser_can_read_it(prod: TestClient) -> None:
    """Unauthenticated (401), or 503 when the auth service is not configured, as in this unit-test app."""
    response = prod.get(ME, headers={"Origin": PRODUCTION})
    assert response.status_code in (401, 503)
    assert response.headers["access-control-allow-origin"] == PRODUCTION


def test_without_the_variable_only_localhost_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    """This is the failure seen in production before the variable was set: the default list has no Netlify origin."""
    with _client(None, monkeypatch) as client:
        assert _preflight(client, PRODUCTION).status_code == 400
        assert _preflight(client, LOCAL).status_code == 200


def test_origins_match_exactly_so_a_trailing_slash_entry_does_not_allow_the_site(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List the origin without a trailing slash or path, exactly as the browser sends it."""
    with _client(f"{PRODUCTION}/,{LOCAL}", monkeypatch) as client:
        assert _preflight(client, PRODUCTION).status_code == 400


ANALYSIS = "/api/v1/cases/00000000-0000-0000-0000-000000000001/analysis"


def test_the_preflight_for_starting_an_analysis_allows_the_idempotency_key_header(prod: TestClient) -> None:
    """The frontend sends `Idempotency-Key` on POST /cases/{id}/analysis; without it the preflight returned 400."""
    response = prod.options(
        ANALYSIS,
        headers={
            "Origin": PRODUCTION,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == PRODUCTION
    allowed = {h.strip().lower() for h in response.headers["access-control-allow-headers"].split(",")}
    assert {"authorization", "content-type", "idempotency-key"} <= allowed
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "access-control-allow-credentials" not in response.headers


def test_an_unlisted_custom_header_is_still_refused_by_the_preflight(prod: TestClient) -> None:
    response = prod.options(
        ANALYSIS,
        headers={
            "Origin": PRODUCTION,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,x-not-allowed",
        },
    )
    assert response.status_code == 400
