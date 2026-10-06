# ruff: noqa: F811
"""The product-API paths (run-scoped reads, case timeline/comparison, per-case safety check, second-opinions) against
the real roles and row-level security: each serves the same stored result as its `/cases/{id}/results/*` twin, and
another person gets the same 404 as for something that does not exist."""

import uuid
from typing import Any

import httpx
import pytest

from app.schemas.perspectives import PerspectivesData
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.timeline import TimelineData
from app.schemas.trace import Trace
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import MakeUser, get, rig_api, seeded  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


def strip(response: httpx.Response) -> dict[str, Any]:
    return {k: v for k, v in response.json()["error"].items() if k != "request_id"}


async def test_run_scoped_reads_serve_the_same_results_as_the_case_scoped_ones(
    seeded: dict[str, Any],
) -> None:
    run, case = seeded["run"], seeded["case"]
    perspectives = await get(seeded, f"/runs/{run}/perspectives")
    assert perspectives.status_code == 200, perspectives.text
    twin = await get(seeded, f"/cases/{case}/results/perspectives")
    assert PerspectivesData.model_validate(perspectives.json()) == PerspectivesData.model_validate(
        twin.json()
    )
    report = await get(seeded, f"/runs/{run}/report")
    assert PatientReport.model_validate(report.json()).sections
    questions = await get(seeded, f"/runs/{run}/questions")
    parsed = [Question.model_validate(q) for q in questions.json()]
    assert parsed and all(q.text.rstrip().endswith("?") for q in parsed)
    first_item = report_item_id(PatientReport.model_validate(report.json()))
    trace = await get(seeded, f"/runs/{run}/trace/{first_item}")
    assert trace.status_code == 200 and Trace.model_validate(trace.json())


def report_item_id(report: PatientReport) -> str:
    return next(i.id for s in report.sections for i in s.items if i.id and i.kind != "template")


async def test_the_case_timeline_alias_matches_the_results_read(seeded: dict[str, Any]) -> None:
    case = seeded["case"]
    a = await get(seeded, f"/cases/{case}/timeline")
    b = await get(seeded, f"/cases/{case}/results/timeline")
    assert a.status_code == 200 and TimelineData.model_validate(a.json()) == TimelineData.model_validate(
        b.json()
    )


@pytest.mark.parametrize("view", ["perspectives", "report", "questions", "trace/syn_1"])
async def test_another_person_gets_the_same_404_for_someone_elses_run_as_for_a_missing_one(
    seeded: dict[str, Any], view: str
) -> None:
    other = await get(seeded, f"/runs/{seeded['run']}/{view}", "other")
    missing = await get(seeded, f"/runs/{uuid.uuid4()}/{view}", "other")
    assert other.status_code == missing.status_code == 404
    assert strip(other) == strip(missing)


@pytest.mark.parametrize("path", ["timeline", "comparison"])
async def test_another_person_cannot_read_a_case_alias(seeded: dict[str, Any], path: str) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/{path}", "other")
    assert r.status_code == 404 and r.json()["error"]["code"] == "CASE_NOT_FOUND"


async def test_the_comparison_alias_says_there_is_none_yet(seeded: dict[str, Any]) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/comparison")
    assert r.status_code == 404 and r.json()["error"]["code"] == "RUN_NOT_FOUND"


async def test_the_per_case_safety_check_screens_text_and_is_owner_scoped(seeded: dict[str, Any]) -> None:
    api: Api = seeded["api"]
    url = f"/api/v1/cases/{seeded['case']}/safety-check"
    calm = await api.client.post(
        url, json={"text": "I would like a second opinion."}, headers=api.h(seeded["owner"])
    )
    assert calm.status_code == 200 and calm.json()["red_flag"] is False
    urgent = await api.client.post(
        url, json={"text": "I have severe chest pain and cannot breathe"}, headers=api.h(seeded["owner"])
    )
    assert urgent.status_code == 200 and urgent.json()["red_flag"] is True
    denied = await api.client.post(url, json={"text": "hello"}, headers=api.h(seeded["other"]))
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "CASE_NOT_FOUND"


async def test_second_opinions_alias_is_owner_scoped_and_needs_a_document(seeded: dict[str, Any]) -> None:
    api: Api = seeded["api"]
    url = f"/api/v1/cases/{seeded['case']}/second-opinions"
    headers = {"Idempotency-Key": "alias-key-0001"}
    denied = await api.client.post(url, headers=headers | api.h(seeded["other"]))
    assert denied.status_code == 404
    no_doc = await api.client.post(url, headers=headers | api.h(seeded["owner"]))
    assert no_doc.status_code == 409  # a finished analysis exists, but no second-opinion document yet
