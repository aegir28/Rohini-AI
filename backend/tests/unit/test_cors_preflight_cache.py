from fastapi.testclient import TestClient

from app.main import create_app


def test_preflight_is_cached_by_the_browser() -> None:
    client = TestClient(create_app())
    r = client.options(
        "/api/v1/me",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers.get("access-control-max-age") == "600"
