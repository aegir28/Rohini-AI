"""Structured error fields, the optional error tracker (off by default, scrubbed when on) and the health routes."""

import logging
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core import monitoring
from app.core.config import Settings
from app.core.monitoring import error_fields, init_error_tracker, report_exception, scrub_event
from app.main import create_app


def test_the_tracker_is_off_by_default() -> None:
    assert Settings(_env_file=None).error_tracker_dsn is None
    assert init_error_tracker(None, release="1", environment="test") is False
    assert monitoring._reporter is None


def test_a_dsn_without_the_sdk_installed_leaves_it_off_and_does_not_raise(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import sys

    if "sentry_sdk" in sys.modules or _has_sdk():
        pytest.skip("the SDK is installed here; this case is about it being absent")
    dsn = "https://publickey@example.invalid/1"
    with caplog.at_level(logging.WARNING, logger="advisorai.monitoring"):
        assert init_error_tracker(dsn, release="1", environment="test") is False
    assert "publickey" not in caplog.text and "stays off" in caplog.text


def _has_sdk() -> bool:
    try:
        import sentry_sdk  # noqa: F401
    except ImportError:
        return False
    return True


def test_scrub_event_drops_bodies_headers_users_messages_and_breadcrumbs() -> None:
    event: dict[str, Any] = {
        "event_id": "e1",
        "level": "error",
        "request": {
            "data": {"concern": "my chest hurts"},
            "headers": {"Authorization": "Bearer eyJabc.def.ghi"},
            "cookies": "s=1",
            "query_string": "token=abc",
            "url": "https://x/shared/SECRETTOKEN",
        },
        "user": {"id": "u1", "email": "a@example.com", "ip_address": "1.2.3.4"},
        "breadcrumbs": {"values": [{"message": "GET /shared/SECRETTOKEN"}]},
        "extra": {"body": "my chest hurts"},
        "server_name": "host-1",
        "tags": {"route": "/api/v1/cases/{case_id}", "method": "POST", "error_type": "ValueError", "x": "y"},
        "exception": {
            "values": [
                {
                    "type": "ValidationError",
                    "value": "input_value='my chest hurts'",
                    "stacktrace": {
                        "frames": [
                            {
                                "filename": "app/x.py",
                                "function": "f",
                                "lineno": 3,
                                "vars": {"body": "my chest hurts"},
                                "context_line": "x = 1",
                            }
                        ]
                    },
                }
            ]
        },
    }
    clean = scrub_event(event)
    assert clean is not None
    text = repr(clean)
    for secret in ("chest", "Bearer", "a@example.com", "1.2.3.4", "SECRETTOKEN", "host-1", "token=abc"):
        assert secret not in text
    assert set(clean) <= {"event_id", "level", "tags", "exception"}
    value = clean["exception"]["values"][0]
    assert value["type"] == "ValidationError" and value["value"] == ""
    assert value["stacktrace"]["frames"] == [{"filename": "app/x.py", "function": "f", "lineno": 3}]
    assert clean["tags"] == {"route": "/api/v1/cases/{case_id}", "method": "POST", "error_type": "ValueError"}


class _Route:
    path = "/api/v1/shared/{token}"


def test_error_fields_use_the_route_template_not_the_raw_path_and_no_message() -> None:
    try:
        raise ValueError("secret row: my chest hurts")
    except ValueError as exc:
        scope = {"method": "GET", "path": "/api/v1/shared/SECRETTOKEN", "route": _Route()}
        line = error_fields(exc, scope, release="1.2.3", environment="production")  # type: ignore[arg-type]
    assert "event=unhandled_error" in line and "error_type=ValueError" in line
    assert "route=/api/v1/shared/{token}" in line and "method=GET" in line
    assert "release=1.2.3" in line and "env=production" in line and "where=" in line
    assert "SECRETTOKEN" not in line and "chest" not in line


def test_an_unmatched_route_is_reported_as_such() -> None:
    assert "route=unmatched" in error_fields(
        RuntimeError("x"), {"method": "GET", "path": "/secret"}, release="1", environment="test"
    )


def test_report_exception_is_a_no_op_when_off_and_never_raises_when_on() -> None:
    monitoring.set_reporter_for_tests(None)
    report_exception(RuntimeError("x"), {"method": "GET"})  # type: ignore[arg-type]
    seen: list[tuple[str, dict[str, str]]] = []

    def good(exc: BaseException, tags: dict[str, str]) -> None:
        seen.append((type(exc).__name__, tags))

    def bad(exc: BaseException, tags: dict[str, str]) -> None:
        raise OSError("tracker down")

    monitoring.set_reporter_for_tests(good)
    report_exception(RuntimeError("x"), {"method": "POST", "route": _Route()})  # type: ignore[arg-type]
    assert seen == [
        ("RuntimeError", {"route": "/api/v1/shared/{token}", "method": "POST", "error_type": "RuntimeError"})
    ]
    monitoring.set_reporter_for_tests(bad)
    report_exception(RuntimeError("x"), {"method": "GET"})  # type: ignore[arg-type]
    monitoring.set_reporter_for_tests(None)


def test_an_unhandled_error_is_logged_with_fields_returned_safely_and_reported(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(Settings(environment="test", _env_file=None))
    boom: FastAPI = app

    @boom.get("/boom/{item}")
    async def explode(item: str) -> None:
        raise RuntimeError("row quoted: my chest hurts")

    reported: list[dict[str, str]] = []
    monitoring.set_reporter_for_tests(lambda exc, tags: reported.append(tags))
    try:
        # the "advisorai" logger does not propagate, so attach the capture handler to it directly
        logging.getLogger("advisorai").addHandler(caplog.handler)
        response = TestClient(app, raise_server_exceptions=False).get("/boom/SECRETVALUE")
    finally:
        logging.getLogger("advisorai").removeHandler(caplog.handler)
        monitoring.set_reporter_for_tests(None)
    assert response.status_code == 500 and "chest" not in response.text
    line = " ".join(r.getMessage() for r in caplog.records if r.name == "advisorai.errors")
    assert "event=unhandled_error" in line and "error_type=RuntimeError" in line
    assert "route=/boom/{item}" in line
    assert "chest" not in line and "SECRETVALUE" not in line
    assert reported and reported[0]["route"] == "/boom/{item}"


def test_health_is_up_and_ready_says_not_ready_without_a_database_and_leaks_nothing() -> None:
    settings = Settings(
        environment="test", error_tracker_dsn=SecretStr("https://k@example.invalid/1"), _env_file=None
    )
    with TestClient(create_app(settings)) as client:
        up = client.get("/api/v1/health")
        assert up.status_code == 200 and up.json()["status"] == "ok"
        ready = client.get("/api/v1/health/ready")
        assert ready.status_code == 503
        assert "example.invalid" not in ready.text and "postgres" not in ready.text
