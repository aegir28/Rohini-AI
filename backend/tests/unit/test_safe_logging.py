"""An exception message can quote the data that failed (a pydantic error quotes its input, a database error quotes a
row). In this system that can be a person's medical text, so logs carry the exception TYPE and CODE LOCATION only."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from app.core.errors import ErrorBoundaryMiddleware
from app.core.logging import exception_summary
from app.orchestration.service import Handler
from tests.orch_support import make_rig

pytestmark = pytest.mark.anyio

SECRET_TEXT = "Asha Verma takes Metformin 500 mg and has a wound on the left leg"


class _Model(BaseModel):
    count: int


def _validation_error() -> ValidationError:
    try:
        _Model.model_validate({"count": SECRET_TEXT})
    except ValidationError as exc:
        return exc
    raise AssertionError("expected a validation error")


def test_the_summary_names_the_type_and_the_place_never_the_message() -> None:
    exc = _validation_error()
    assert "Asha" in str(exc)  # the raw message really does quote the input
    summary = exception_summary(exc)
    assert summary.startswith("ValidationError at ")
    assert "test_safe_logging.py" in summary and "_validation_error" in summary
    for leaked in ("Asha", "Metformin", "wound", "500"):
        assert leaked not in summary


def test_the_summary_is_bounded_and_survives_an_exception_with_no_traceback() -> None:
    assert exception_summary(ValueError(SECRET_TEXT)) == "ValueError at unknown"

    def deep(n: int) -> None:
        if n == 0:
            raise RuntimeError(SECRET_TEXT)
        deep(n - 1)

    try:
        deep(30)
    except RuntimeError as exc:
        assert exception_summary(exc).count(" in ") <= 6


async def test_a_stage_that_fails_on_bad_data_is_logged_without_the_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = await make_rig()

    async def boom(*_: object) -> tuple[str, str | None, dict[str, int], dict[str, bool]]:
        raise _validation_error()

    rig.service._handlers["intake_safety"] = Handler(single=boom)
    caplog.set_level(logging.DEBUG)
    result = await rig.service.run_stage(rig.run_id, "intake_safety")
    assert result.status == "failed" and result.code == "stage_internal_error"
    lines = [r.getMessage() for r in caplog.records if "orchestration stage failed" in r.getMessage()]
    assert lines and "stage=intake_safety" in lines[0] and "ValidationError at " in lines[0]
    assert not any(
        SECRET_TEXT[:12] in r.getMessage() or "Metformin" in r.getMessage() for r in caplog.records
    )
    assert not any(r.exc_info for r in caplog.records if "orchestration stage failed" in r.getMessage())


def test_an_unhandled_api_error_is_logged_without_its_message(caplog: pytest.LogCaptureFixture) -> None:
    app = FastAPI()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError(SECRET_TEXT)

    app.add_middleware(ErrorBoundaryMiddleware)
    caplog.set_level(logging.DEBUG)
    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500 and SECRET_TEXT not in response.text
    lines = [r for r in caplog.records if "Unhandled error" in r.getMessage()]
    assert lines and "RuntimeError at " in lines[0].getMessage()
    assert not any("Asha" in r.getMessage() or "Metformin" in r.getMessage() for r in caplog.records)
    assert not any(r.exc_info for r in lines)
