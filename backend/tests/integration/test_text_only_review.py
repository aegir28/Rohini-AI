# ruff: noqa: F811
"""A review that starts from the person's own words, with no document, against real PostgreSQL and the real API.

What is real here: the HTTP API, the roles and row-level security, the start gate, the run row, idempotency and the
failure and retry states, and reading the stored report back as the owner. What is scripted: the model and n8n (the
pipeline runs offline from tests/regression_cases.py and its finished run is stored through the production store,
the same way the other result-API tests do it). So this proves the workflow does not need a document and that its
report is stored and served; it does not prove a live model's quality."""

import uuid
from typing import Any

import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.db.database import Database, create_engine
from app.schemas.report import PatientReport
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import (  # noqa: F401  (rig_api is a fixture)
    _DB,
    PREFIX,
    MakeUser,
    RecordingN8n,
    persist,
    rig_api,
)
from tests.journey_support import run_case
from tests.regression_cases import case1_fatigue_headache

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

WRITTEN = "For about three weeks I have felt tired most days and I get a mild headache in the afternoon."


async def new_case(api: Api, user: CurrentUser, concern: str = WRITTEN) -> str:
    """A case with only a written description (no suggested treatment, no document)."""
    body = {"intent": "Understanding my symptoms", "concern": concern, "age_years": 41, "sex": "F"}
    r = await api.client.post(f"{PREFIX}/cases", json=body, headers=api.h(user))
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


def start(api: Api, user: CurrentUser, case_id: str, key: str) -> Any:
    return api.client.post(
        f"{PREFIX}/cases/{case_id}/analysis", headers={**api.h(user), "Idempotency-Key": key}
    )


async def test_a_review_starts_from_the_written_description_with_no_document(
    rig_api: tuple[Api, RecordingN8n], make_user: MakeUser, admin: Admin
) -> None:
    api, n8n = rig_api
    owner = await make_user()
    case_id = await new_case(api, owner)
    docs = await api.client.get(f"{PREFIX}/cases/{case_id}/documents", headers=api.h(owner))
    assert docs.status_code == 200 and docs.json() == []  # really no document

    r = await start(api, owner, case_id, "text-only-key-1")
    assert r.status_code == 202 and r.json()["created"] is True, r.text  # was 409 "Add at least one document"
    assert len(n8n.started) == 1 and n8n.started[0].workflow == "case_analysis"

    again = await start(api, owner, case_id, "text-only-key-1")  # a retry of the same request
    assert again.json() == {"run_id": r.json()["run_id"], "created": False}
    assert len(n8n.started) == 1  # one run, one trigger


async def test_a_one_word_description_with_no_document_still_cannot_start(
    rig_api: tuple[Api, RecordingN8n], make_user: MakeUser
) -> None:
    api, n8n = rig_api
    owner = await make_user()
    case_id = await new_case(api, owner, concern="x")
    r = await start(api, owner, case_id, "text-only-key-2")
    assert r.status_code == 409 and "document" in r.json()["error"]["message"].lower()
    assert n8n.started == []


async def test_when_the_orchestrator_is_down_the_run_fails_safely_and_a_retry_works(
    rig_api: tuple[Api, RecordingN8n], make_user: MakeUser, admin: Admin
) -> None:
    api, n8n = rig_api
    owner = await make_user()
    case_id = await new_case(api, owner)
    n8n.down = True
    failed = await start(api, owner, case_id, "text-only-key-3")
    assert failed.status_code == 503 and "not available" in failed.json()["error"]["message"]
    rows = await admin(
        "select status, failure->>'code' as code from public.workflow_runs where case_id = :c",
        {"c": uuid.UUID(case_id)},
    )
    assert [(r["status"], r["code"]) for r in rows] == [("failed", "orchestrator_unavailable")]
    n8n.down = False
    ok = await start(api, owner, case_id, "text-only-key-4")  # a new request after the failure
    assert ok.status_code == 202 and ok.json()["created"] is True and len(n8n.started) == 1


async def test_the_finished_text_only_report_is_stored_served_and_invents_nothing(
    rig_api: tuple[Api, RecordingN8n],
    make_user: MakeUser,
    app_database_url: SecretStr,
    system_database_url: SecretStr,
) -> None:
    api, _ = rig_api
    owner, other = await make_user(), await make_user()
    case_id = await new_case(api, owner)
    db = Database(create_engine(app_database_url), create_engine(system_database_url))
    _DB[id(api)] = db

    # The finished offline run (no document in it) is stored through the production store and read back by the API.
    rig, _results = await run_case(case1_fatigue_headache())
    await persist(api, owner, case_id, rig, "case_analysis", "text-only-key-5")
    got = await api.client.get(f"{PREFIX}/cases/{case_id}/results/report", headers=api.h(owner))
    assert got.status_code == 200, got.text
    report = PatientReport.model_validate(got.json())
    body = "\n".join(i.text for s in report.sections for i in s.items)
    assert [s.number for s in report.sections] == list(range(1, 13))
    assert "rests only on what you wrote" in body
    assert "tired most days" in body
    assert "IMG-" not in body and "HbA1c" not in body  # no image, lab or document is made up
    # another person never sees it
    hidden = await api.client.get(f"{PREFIX}/cases/{case_id}/results/report", headers=api.h(other))
    assert hidden.status_code == 404
    await db.dispose()
