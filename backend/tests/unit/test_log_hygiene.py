"""Gate: sensitive_log_review_hosting. No log line may carry a share token, a bearer token, a cookie, a query
string, an exception message or a fixture patient name."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import ErrorBoundaryMiddleware
from app.core.log_safety import safe_path
from app.core.logging import RedactingFormatter, redact
from app.core.request_id import RequestIdMiddleware

TOKEN = "Zk3Qw9Lm2Xv8Rt5Yp1Nc7Bd4Hs6Jf0Ga"  # synthetic, share-link shaped
NAME = "Asha Verma"  # synthetic fixture patient
FACT = "Metformin 500 mg twice daily"


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(ErrorBoundaryMiddleware)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/api/v1/shared/{token}")
    async def shared(token: str) -> dict[str, str]:
        return {"ok": "1"}

    @app.post("/api/v1/shared/{token}/facts/{fact_id}")
    async def fact(token: str, fact_id: str) -> dict[str, str]:
        return {"ok": "1"}

    @app.get("/boom/{token}")
    async def boom(token: str) -> None:
        raise RuntimeError(f"{NAME} {FACT} {TOKEN}")

    return app


def _all_text(caplog: pytest.LogCaptureFixture) -> str:
    formatter = RedactingFormatter("%(name)s: %(message)s")
    return "\n".join(formatter.format(r) for r in caplog.records)


def test_a_share_link_request_is_logged_without_its_token(caplog: pytest.LogCaptureFixture) -> None:
    client = TestClient(_app(), raise_server_exceptions=False)
    with caplog.at_level(logging.INFO, logger="advisorai.request"):
        client.get(
            f"/api/v1/shared/{TOKEN}?token={TOKEN}&name={NAME}",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        client.post(
            f"/api/v1/shared/{TOKEN}/facts/abc",
            json={"correction": FACT, "patient": NAME},
            headers={"Cookie": f"session={TOKEN}"},
        )
    text = _all_text(caplog)
    assert "/api/v1/shared/" in text
    for leaked in (TOKEN, NAME, "Asha", FACT, "Metformin", "name=", "session="):
        assert leaked not in text


def test_an_unmatched_path_still_hides_token_like_segments(caplog: pytest.LogCaptureFixture) -> None:
    client = TestClient(_app(), raise_server_exceptions=False)
    with caplog.at_level(logging.INFO, logger="advisorai.request"):
        client.get(f"/api/v1/unknown/{TOKEN}/9f1c2d3e-1111-4222-8333-444455556666")
        client.get("/api/v1/shared/short/more")
    text = _all_text(caplog)
    assert TOKEN not in text and "9f1c2d3e" not in text and "short" not in text


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/api/v1/shared/abc", "/api/v1/shared/{token}"),
        ("/api/v1/shared/abc/facts/f1", "/api/v1/shared/{token}/facts/f1"),
        (f"/x/{TOKEN}", "/x/{token}"),
        ("/api/v1/cases/9f1c2d3e-1111-4222-8333-444455556666/people", "/api/v1/cases/{id}/people"),
        ("/api/v1/health?token=abc", "/api/v1/health"),
    ],
)
def test_safe_path(path: str, expected: str) -> None:
    assert safe_path(path) == expected


def test_the_formatter_redacts_tokens_cookies_and_headers() -> None:
    line = f"GET /api/v1/shared/{TOKEN} Authorization: Bearer {TOKEN} Cookie: sb-session={TOKEN}"
    assert TOKEN not in redact(line)


def test_a_traceback_prints_no_exception_message(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("advisorai.test_hygiene")
    with caplog.at_level(logging.INFO, logger="advisorai.test_hygiene"):
        try:
            raise ValueError(f"{NAME} takes {FACT}")
        except ValueError:
            logger.warning("something failed", exc_info=True)
    text = _all_text(caplog)
    assert "ValueError at" in text
    for leaked in ("Asha", "Metformin", FACT):
        assert leaked not in text


def test_unhandled_errors_do_not_log_the_message(caplog: pytest.LogCaptureFixture) -> None:
    client = TestClient(_app(), raise_server_exceptions=False)
    with caplog.at_level(logging.DEBUG, logger="advisorai"):
        assert client.get(f"/boom/{TOKEN}?q={NAME}").status_code == 500
    text = _all_text(caplog)
    for leaked in (TOKEN, "Asha", "Metformin"):
        assert leaked not in text


def test_the_uvicorn_access_log_is_off() -> None:
    from app.core.logging import configure_logging

    configure_logging("INFO")
    assert logging.getLogger("uvicorn.access").disabled is True
