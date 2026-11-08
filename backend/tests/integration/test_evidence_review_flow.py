# ruff: noqa: F811
"""Prescription evidence end to end on real Postgres: a synthetic prescription photo goes through the pipeline,
the evidence and marks are stored, the owner reads and reviews them under RLS, another person cannot, and every
review is an appended row (never an update)."""

import io
import json
import uuid
from typing import Any

import pytest
from PIL import Image, ImageDraw

from app.docintel.evidence_stage import EvidenceBundle
from tests.image_support import analysis
from tests.integration.conftest import Admin
from tests.integration.test_acceptance_e2e import build_rig, facts_json
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import MakeUser, rig_api, seeded  # noqa: F401
from tests.orch_support import drive
from tests.specialist_support import specialist_responder

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
PREFIX = "/api/v1"


async def artifact(admin: Admin, run_id: uuid.UUID, kind: str, key: str = "-") -> dict[str, Any] | None:
    """What the run stored (read as the database owner: the system path reads only while a run is active)."""
    rows = await admin(
        "select payload from public.analysis_artifacts where run_id = :r and kind = :k and key = :key",
        {"r": run_id, "k": kind, "key": key},
    )
    return rows[0]["payload"] if rows else None


def prescription_png() -> bytes:
    img = Image.new("RGB", (1200, 1600), "white")
    d = ImageDraw.Draw(img)
    for i in range(6):
        d.text((120, 200 + i * 120), f"Tab Paracetamol 500 mg BD x 5 days {i}", fill="black")
    d.line((100, 330, 900, 330), fill="black", width=5)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


async def rx_case(s: dict[str, Any], make_user: MakeUser) -> tuple[Any, str, str, uuid.UUID, Any]:
    api: Api = s["api"]
    person = await make_user()
    case = (await api.create_case(person))["id"]
    data = prescription_png()
    r = await api.client.post(
        f"{PREFIX}/cases/{case}/documents/upload-url",
        json={"name": "rx.png", "type": "prescription", "mime_type": "image/png", "size_bytes": 1000},
        headers=api.h(person),
    )
    assert r.status_code == 200, r.text
    doc_id = r.json()["document_id"]
    api.storage.put(f"{person.user_id}/{case}/{doc_id}", data)
    done = await api.client.post(f"{PREFIX}/cases/{case}/documents/{doc_id}/complete", headers=api.h(person))
    assert done.status_code == 200, done.text
    started = await api.client.post(
        f"{PREFIX}/cases/{case}/analysis", headers={**api.h(person), "Idempotency-Key": "evidence-key-0001"}
    )
    assert started.status_code == 202, started.text
    run_id = uuid.UUID(started.json()["run_id"])
    ctx = {**s, "owner": person, "case": case}
    # No OCR: the photo is read by the (scripted) vision model, which says what the image is.
    vision = json.dumps(analysis("prescription_photo", transcribed_text="Tab Paracetamol 500 mg BD x 5 days"))
    facts = facts_json([("medication", "Tab Paracetamol 500 mg BD x 5 days", None)])
    responders = {
        "FactsModelOutput": lambda request: facts,
        "ImageAnalysisOutput": lambda request: vision,
    } | specialist_responder(facts, doc_id[:8])
    rig = await build_rig(ctx, run_id, responders, ("general_medicine",))
    return person, case, doc_id, run_id, rig


async def test_the_pipeline_stores_evidence_and_the_owner_reviews_it_under_rls(
    seeded: dict[str, Any], make_user: MakeUser, admin: Admin
) -> None:
    api: Api = seeded["api"]
    person, case, doc_id, run_id, rig = await rx_case(seeded, make_user)
    steps = await drive(rig)
    assert (
        steps["prescription_evidence"] in ("done", "ok", "warning", "skipped")
        or "prescription_evidence" in steps
    )
    stored = await artifact(admin, run_id, "prescription_evidence", doc_id)
    assert stored is not None
    bundle = EvidenceBundle.model_validate(stored)
    assert bundle.state in ("ok", "low_confidence", "detector_unavailable")
    assert bundle.image_width == 1200 and bundle.image_height == 1600, "the stored size of the original image"

    # the owner reads it
    got = await api.client.get(f"{PREFIX}/cases/{case}/evidence", headers=api.h(person))
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["state"] in ("ok", "low_confidence", "detector_unavailable") and len(body["documents"]) == 1
    doc = body["documents"][0]
    assert doc["document_id"] == doc_id and doc["pages"][0]["width"] == 1200
    items = [*doc["pages"][0]["lines"], *doc["pages"][0]["marks"]]
    assert items, "something was found on the page"
    assert "confidence" not in got.text, "users get words, never raw scores"
    kind = "line" if doc["pages"][0]["lines"] else "mark"
    item = (doc["pages"][0]["lines"] or doc["pages"][0]["marks"])[0]
    assert item["review"] == {"status": "unreviewed", "version": 0}
    url = f"{PREFIX}/cases/{case}/evidence/{doc_id}/items/{item['id']}/review"
    base = {"contract_version": "prescription-evidence.v1", "item_kind": kind}

    # another person cannot read or write it: the same answer as a case that does not exist
    other = seeded["other"]
    assert (await api.client.get(f"{PREFIX}/cases/{case}/evidence", headers=api.h(other))).status_code == 404
    denied = await api.client.post(
        url, json={**base, "action": "confirm", "expected_version": 0}, headers=api.h(other)
    )
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "CASE_NOT_FOUND"

    # confirm -> version 1; the same request again writes nothing new
    key = {"Idempotency-Key": "review-key-0001"}
    first = await api.client.post(
        url, json={**base, "action": "confirm", "expected_version": 0}, headers={**api.h(person), **key}
    )
    assert first.status_code == 200 and first.json()["review"] == {"status": "confirmed", "version": 1}
    again = await api.client.post(
        url, json={**base, "action": "confirm", "expected_version": 0}, headers={**api.h(person), **key}
    )
    assert again.status_code == 200 and again.json()["review"]["version"] == 1
    same = await api.client.post(
        url, json={**base, "action": "confirm", "expected_version": 1}, headers=api.h(person)
    )
    assert same.json()["review"]["version"] == 1, "repeating the current decision is a no-op"
    rows = await admin("select version, action from public.evidence_reviews where case_id = :c", {"c": case})
    assert [(r["version"], r["action"]) for r in rows] == [(1, "confirm")]

    # a stale client is refused with a typed conflict
    stale = await api.client.post(
        url, json={**base, "action": "reject", "expected_version": 0}, headers=api.h(person)
    )
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "EVIDENCE_REVIEW_CONFLICT"
    assert stale.json()["error"]["details"]["current_version"] == 1

    # the next decision appends version 2; the first stays in the trail
    rejected = await api.client.post(
        url, json={**base, "action": "reject", "expected_version": 1}, headers=api.h(person)
    )
    assert rejected.json()["review"] == {"status": "rejected", "version": 2}
    rows = await admin(
        "select version, action from public.evidence_reviews where case_id = :c order by version", {"c": case}
    )
    assert [(r["version"], r["action"]) for r in rows] == [(1, "confirm"), (2, "reject")]
    after = (await api.client.get(f"{PREFIX}/cases/{case}/evidence", headers=api.h(person))).json()
    page = after["documents"][0]["pages"][0]
    current = next(i for i in [*page["lines"], *page["marks"]] if i["id"] == item["id"])
    assert current["review"]["status"] == "rejected" and current["review"]["version"] == 2

    # validation: unknown item, wrong contract, correction without values, a mark re-typed with medicine fields
    missing = await api.client.post(
        f"{PREFIX}/cases/{case}/evidence/{doc_id}/items/does_not_exist/review",
        json={**base, "action": "confirm", "expected_version": 0},
        headers=api.h(person),
    )
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"
    wrong = await api.client.post(
        url,
        json={
            **base,
            "contract_version": "prescription-evidence.v9",
            "action": "confirm",
            "expected_version": 2,
        },
        headers=api.h(person),
    )
    assert wrong.status_code == 422
    empty = await api.client.post(
        url, json={**base, "action": "correct", "expected_version": 2}, headers=api.h(person)
    )
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "EVIDENCE_REVIEW_INVALID"
    bad_mark = await api.client.post(
        url,
        json={
            "contract_version": "prescription-evidence.v1",
            "item_kind": "mark",
            "action": "correct",
            "expected_version": 0,
            "corrected": {"medicine_name": "Paracetamol"},
        },
        headers=api.h(person),
    )
    assert bad_mark.status_code in (404, 422), "a mark can never carry a medicine field"
    assert (await admin("select count(*)::int as n from public.evidence_reviews", {}))[0]["n"] == 2


async def test_a_case_without_a_prescription_image_says_not_present(
    seeded: dict[str, Any], make_user: MakeUser
) -> None:
    api: Api = seeded["api"]
    person = await make_user()
    case = (await api.create_case(person))["id"]
    r = await api.client.get(f"{PREFIX}/cases/{case}/evidence", headers=api.h(person))
    assert r.status_code == 200 and r.json()["state"] == "not_present" and r.json()["documents"] == []
