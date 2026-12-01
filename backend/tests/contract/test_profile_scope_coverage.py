"""Every patient-facing route that names a case or a run carries the `X-Profile-Id` header requirement.

A route added later under `/cases/{case_id}/...` or `/analysis|runs/{run_id}/...` without the profile-scope dependency
fails here: add `dependencies=PROFILE_SCOPED_CASE` / `PROFILE_SCOPED_RUN` (app/api/profile_scope.py), or mark the route
operator-only. Account-level routes (consent, tutorial, credits, people, data rights) must NOT take the header."""

from typing import Any

import pytest

from app.core.config import Settings
from app.main import create_app

HEADER = "X-Profile-Id"
ACCOUNT_LEVEL = ("/api/v1/consent", "/api/v1/onboarding", "/api/v1/credits", "/api/v1/people", "/api/v1/me")


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return create_app(Settings(environment="test", _env_file=None)).openapi()


def _operations(spec: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    return [
        (path, method, op)
        for path, item in spec["paths"].items()
        for method, op in item.items()
        if method in {"get", "post", "put", "patch", "delete"}
    ]


def _takes_profile(op: dict[str, Any]) -> bool:
    return any(p["name"] == HEADER and p["in"] == "header" for p in op.get("parameters", []))


def test_every_patient_case_and_run_route_is_profile_scoped(spec: dict[str, Any]) -> None:
    missing = [
        f"{method.upper()} {path}"
        for path, method, op in _operations(spec)
        if ("{case_id}" in path or "/analysis/{run_id}" in path or "/runs/{run_id}" in path)
        and op.get("x-audience") != "operator"
        and not path.startswith("/api/v1/admin")
        and not _takes_profile(op)
    ]
    assert not missing, "not profile-scoped: " + ", ".join(missing)


def test_case_creation_and_listing_take_the_header_too(spec: dict[str, Any]) -> None:
    assert _takes_profile(spec["paths"]["/api/v1/cases"]["get"])
    assert _takes_profile(spec["paths"]["/api/v1/cases"]["post"])


def test_account_level_and_operator_routes_are_not_profile_scoped(spec: dict[str, Any]) -> None:
    wrong = [
        f"{method.upper()} {path}"
        for path, method, op in _operations(spec)
        if _takes_profile(op)
        and (
            path.startswith(ACCOUNT_LEVEL)
            or path.startswith("/api/v1/admin")
            or op.get("x-audience") == "operator"
        )
    ]
    assert not wrong, "must not take the profile header: " + ", ".join(wrong)
