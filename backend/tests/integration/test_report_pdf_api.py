# ruff: noqa: F811
"""POST /runs/{run_id}/pdf against the real roles and row-level security.

A finished run is produced by the offline pipeline and stored through the production store. What these prove: the owner
gets a valid PDF built from the stored results, another person gets the same 404 as for a run that does not exist,
a run with no finished report has no PDF, the second-opinion comparison is included when there is one and the PDF
names no winner, and no model is involved."""

import io
import uuid
from typing import Any

import httpx
import pytest
from pypdf import PdfReader

from app.reports.patient_pdf import PRODUCT_STATEMENT
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import MakeUser, facts_b, persist, rig_api, seeded  # noqa: F401
from tests.orch_support import DOC_B8, drive, second_opinion_rig
from tests.specialist_support import specialist_responder

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
PREFIX = "/api/v1"


async def pdf_of(s: dict[str, Any], run: Any, who: str = "owner") -> httpx.Response:
    api: Api = s["api"]
    return await api.client.post(f"{PREFIX}/runs/{run}/pdf", headers=api.h(s[who]))


def text_of(response: httpx.Response) -> str:
    reader = PdfReader(io.BytesIO(response.content))
    return " ".join(" ".join((p.extract_text() or "").split()) for p in reader.pages)


async def test_the_owner_gets_a_valid_pdf_built_from_the_stored_report(seeded: dict[str, Any]) -> None:
    response = await pdf_of(seeded, seeded["run"])
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "no-store"
    assert (
        "attachment" in response.headers["content-disposition"]
        and ".pdf" in response.headers["content-disposition"]
    )
    assert response.content.startswith(b"%PDF-")
    text = text_of(response)
    assert " ".join(PRODUCT_STATEMENT.split()) in text and "Your case, simplified" in text
    assert "Sources:" in text  # statements carry the documents and pages they came from


async def test_another_person_gets_the_same_404_as_for_a_run_that_does_not_exist(
    seeded: dict[str, Any],
) -> None:
    other = await pdf_of(seeded, seeded["run"], who="other")
    nothing = await pdf_of(seeded, uuid.uuid4())
    assert other.status_code == nothing.status_code == 404
    strip = {k: v for k, v in other.json()["error"].items() if k != "request_id"}
    assert strip == {k: v for k, v in nothing.json()["error"].items() if k != "request_id"}


async def test_the_pdf_needs_authentication(seeded: dict[str, Any]) -> None:
    api: Api = seeded["api"]
    response = await api.client.post(f"{PREFIX}/runs/{seeded['run']}/pdf")
    assert response.status_code == 401


async def test_a_second_opinion_run_has_no_pdf_of_its_own(seeded: dict[str, Any]) -> None:
    second = await second_opinion_rig(
        seeded["first"],
        responders={"FactsModelOutput": lambda r: facts_b()} | specialist_responder(facts_b(), DOC_B8),
    )
    await drive(second)
    run_b = await persist(
        seeded["api"],
        seeded["owner"],
        seeded["case"],
        second,
        "second_opinion",
        "key-second-0001",
        seeded["run"],
    )
    assert (await pdf_of(seeded, run_b)).status_code == 404


async def test_the_comparison_is_included_when_a_second_opinion_exists_and_names_no_winner(
    seeded: dict[str, Any],
) -> None:
    second = await second_opinion_rig(
        seeded["first"],
        responders={"FactsModelOutput": lambda r: facts_b()} | specialist_responder(facts_b(), DOC_B8),
    )
    await drive(second)
    await persist(
        seeded["api"],
        seeded["owner"],
        seeded["case"],
        second,
        "second_opinion",
        "key-second-0002",
        seeded["run"],
    )
    text = text_of(await pdf_of(seeded, seeded["run"]))
    assert "Comparing the two opinions" in text
    assert "does not say which opinion is better" in text
    for word in ("winner", "better doctor", "switch doctors"):
        assert word not in text.lower()
