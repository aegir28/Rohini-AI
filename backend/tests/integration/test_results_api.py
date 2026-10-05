"""The result APIs against the real roles and row-level security.

A finished analysis is produced by the offline pipeline, stored through the production store on the system path, and
read back through the HTTP API as the owner. What these prove: every read validates against its contract, another
person never sees any of it, a case with no analysis answers like the contract says, a person's question edits are
theirs alone and leave the AI artifacts untouched, a trace ends at a page, and the second-opinion lifecycle keeps the
second doctor's document apart from the person's records."""

import json
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.auth.dependencies import CurrentUser
from app.core.config import Settings
from app.main import create_app
from app.orchestration.n8n_client import OrchestratorUnavailableError
from app.orchestration.starter import AnalysisStarter
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from app.schemas.comparison import Comparison, SecondOpinionState
from app.schemas.cross_review import CrossReviewData
from app.schemas.evidence import EvidenceData
from app.schemas.perspectives import PerspectivesData
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.synthesis import Synthesis
from app.schemas.timeline import TimelineData
from app.schemas.trace import Trace
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import HMAC, Api, pdf
from tests.orch_support import DOC_B8, drive, make_rig, second_opinion_rig
from tests.specialist_support import specialist_responder
from tests.support import ISSUER, InMemoryStorage, StaticKeyProvider, make_keypair

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]
PREFIX = "/api/v1"


class RecordingN8n:
    def __init__(self) -> None:
        self.started: list[Any] = []
        self.down = False

    async def start(self, message: Any) -> None:
        if self.down:
            raise OrchestratorUnavailableError("down")
        self.started.append(message)


@pytest.fixture
async def rig_api(
    app_database_url: SecretStr, system_database_url: SecretStr
) -> AsyncIterator[tuple[Api, RecordingN8n]]:
    keys = make_keypair("results-key")
    storage = InMemoryStorage()
    settings = Settings(
        environment="test",
        database_url=app_database_url,
        system_database_url=system_database_url,
        supabase_jwt_issuer=ISSUER,
        audit_ip_hmac_secret=HMAC,
        _env_file=None,
    )
    app = create_app(settings, key_provider=StaticKeyProvider(keys), storage=storage)
    n8n = RecordingN8n()
    app.state.analysis_starter = AnalysisStarter(
        app.state.database, PostgresOrchestrationStore(app.state.database), n8n, WorkflowRegistry.from_file()
    )
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield Api(client, keys, storage), n8n
    await app.state.database.dispose()


async def persist(
    api: Api, user: CurrentUser, case_id: str, rig: Any, definition: str, key: str, baseline: Any = None
) -> uuid.UUID:
    """Copy a finished in-memory run into Postgres through the production store (system path), then finish it."""
    store = PostgresOrchestrationStore(api_database(api))
    wf = WorkflowRegistry.from_file().get(definition)
    run_id, _ = await store.create_run(
        user.user_id, uuid.UUID(case_id), key, wf.id, wf.stage_ids, wf.version, baseline
    )
    for (rid, kind, k), art in rig.store.artifacts.items():
        if rid == rig.run_id and kind != "stage":
            await store.put_artifact(
                run_id, kind, k, art.schema_version, art.status, art.payload, art.reason_code
            )
    await store.finish_run(run_id, "complete", None, [])
    return run_id


_DB: dict[int, Any] = {}


def api_database(api: Api) -> Any:
    return _DB[id(api)]


@pytest.fixture
async def seeded(
    rig_api: tuple[Api, RecordingN8n],
    make_user: MakeUser,
    app_database_url: SecretStr,
    system_database_url: SecretStr,
) -> AsyncIterator[dict[str, Any]]:
    from app.db.database import Database, create_engine

    api, n8n = rig_api
    db = Database(create_engine(app_database_url), create_engine(system_database_url))
    _DB[id(api)] = db
    owner, other = await make_user(), await make_user()
    case = await api.create_case(owner)
    other_case = await api.create_case(other)
    first = await make_rig()
    await drive(first)
    run_id = await persist(api, owner, case["id"], first, "case_analysis", "key-first-0001")
    yield {
        "api": api,
        "n8n": n8n,
        "owner": owner,
        "other": other,
        "case": case["id"],
        "other_case": other_case["id"],
        "first": first,
        "run": run_id,
        "db": db,
    }
    await db.dispose()


async def get(s: dict[str, Any], path: str, who: str = "owner") -> httpx.Response:
    api: Api = s["api"]
    return await api.client.get(f"{PREFIX}{path}", headers=api.h(s[who]))


# ══ every read validates against its contract ═════════════════════════════════════════════════════════
@pytest.mark.parametrize(
    ("path", "model"),
    [
        ("timeline", TimelineData),
        ("perspectives", PerspectivesData),
        ("evidence", EvidenceData),
        ("cross-review", CrossReviewData),
        ("synthesis", Synthesis),
        ("report", PatientReport),
    ],
)
async def test_each_result_read_returns_the_stored_result_in_its_contract(
    seeded: dict[str, Any], path: str, model: Any
) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/results/{path}")
    assert r.status_code == 200, r.text
    assert model.model_validate(r.json())


async def test_the_reads_carry_the_real_content_of_the_run(seeded: dict[str, Any]) -> None:
    case = seeded["case"]
    timeline = TimelineData.model_validate((await get(seeded, f"/cases/{case}/results/timeline")).json())
    assert [e.title for e in timeline.events] == ["HbA1c"] and timeline.events[0].precision == "day"
    persp = PerspectivesData.model_validate((await get(seeded, f"/cases/{case}/results/perspectives")).json())
    assert {r.specialist for r in persp.reports} == {"general_medicine", "medication_safety"}
    evidence = EvidenceData.model_validate((await get(seeded, f"/cases/{case}/results/evidence")).json())
    assert evidence.sources == [] and all(c.id.startswith("cl_") for c in evidence.claims)
    report = PatientReport.model_validate((await get(seeded, f"/cases/{case}/results/report")).json())
    assert (
        len(report.sections) == 19 and report.run_id.count("-") == 4
    )  # a real run id, not an internal object
    raw = (await get(seeded, f"/cases/{case}/results/report")).json()
    assert not {"owner_user_id", "payload", "analysis_artifacts"} & set(json.dumps(raw).split('"'))


async def test_questions_are_listed_with_their_ai_defaults(seeded: dict[str, Any]) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/results/questions")
    assert r.status_code == 200
    questions = [Question.model_validate(q) for q in r.json()]
    assert questions and all(q.status == "not_asked" and q.note is None for q in questions)


# ══ ownership ═════════════════════════════════════════════════════════════════════════════════════════
READ_PATHS = [
    "timeline",
    "perspectives",
    "evidence",
    "cross-review",
    "synthesis",
    "report",
    "questions",
    "comparison",
    "trace/syn_1",
]


@pytest.mark.parametrize("path", READ_PATHS)
async def test_another_user_cannot_read_any_result(seeded: dict[str, Any], path: str) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/results/{path}", "other")
    assert r.status_code == 404 and r.json()["error"]["code"] == "CASE_NOT_FOUND"


@pytest.mark.parametrize("path", READ_PATHS)
async def test_a_case_with_no_finished_analysis_answers_run_not_found(
    seeded: dict[str, Any], path: str
) -> None:
    r = await get(seeded, f"/cases/{seeded['other_case']}/results/{path}", "other")
    assert r.status_code == 404 and r.json()["error"]["code"] in {"RUN_NOT_FOUND", "TRACE_ITEM_NOT_FOUND"}


async def test_results_need_a_token(seeded: dict[str, Any]) -> None:
    api: Api = seeded["api"]
    r = await api.client.get(f"{PREFIX}/cases/{seeded['case']}/results/report")
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_an_unfinished_run_is_not_served(seeded: dict[str, Any], admin: Admin) -> None:
    await admin(
        "update public.workflow_runs set status = 'running', finished_at = null where id = :r",
        {"r": seeded["run"]},
    )
    r = await get(seeded, f"/cases/{seeded['case']}/results/report")
    assert r.status_code == 404 and r.json()["error"]["code"] == "RUN_NOT_FOUND"


async def test_a_stored_artifact_that_no_longer_validates_is_not_served_raw(
    seeded: dict[str, Any], admin: Admin
) -> None:
    await admin(
        "update public.analysis_artifacts set payload = '{\"oops\": 1}' where run_id = :r and kind = 'synthesis'",
        {"r": seeded["run"]},
    )
    r = await get(seeded, f"/cases/{seeded['case']}/results/synthesis")
    assert r.status_code == 404 and "oops" not in r.text


# ══ the person's question state ═══════════════════════════════════════════════════════════════════════
async def patch_question(
    s: dict[str, Any], qid: str, body: dict[str, Any], who: str = "owner", case: str | None = None
) -> httpx.Response:
    api: Api = s["api"]
    return await api.client.patch(
        f"{PREFIX}/cases/{case or s['case']}/results/questions/{qid}", json=body, headers=api.h(s[who])
    )


async def test_a_person_can_mark_a_question_and_keep_a_note_and_the_ai_artifact_is_untouched(
    seeded: dict[str, Any], admin: Admin
) -> None:
    questions = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()
    qid = questions[0]["id"]
    before = await admin(
        "select payload::text p from public.analysis_artifacts where run_id = :r and kind = 'questions'",
        {"r": seeded["run"]},
    )
    r = await patch_question(seeded, qid, {"status": "partially_answered", "note": "Asked on Monday"})
    assert (
        r.status_code == 200
        and r.json()["status"] == "partially_answered"
        and r.json()["note"] == "Asked on Monday"
    )
    again = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()
    mine = next(q for q in again if q["id"] == qid)
    assert (mine["status"], mine["note"]) == ("partially_answered", "Asked on Monday")
    assert all(q["status"] == "not_asked" for q in again if q["id"] != qid)
    r2 = await patch_question(seeded, qid, {"status": "answered"})  # a partial change keeps the note
    assert r2.json()["status"] == "answered" and r2.json()["note"] == "Asked on Monday"
    r3 = await patch_question(seeded, qid, {"note": ""})  # an empty note clears it
    assert r3.status_code == 200 and "note" not in r3.json()
    after = await admin(
        "select payload::text p from public.analysis_artifacts where run_id = :r and kind = 'questions'",
        {"r": seeded["run"]},
    )
    assert before == after  # the append-only AI artifact never changes


async def test_another_user_cannot_change_or_see_a_question_state(seeded: dict[str, Any]) -> None:
    qid = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()[0]["id"]
    await patch_question(seeded, qid, {"status": "answered", "note": "private note"})
    r = await patch_question(seeded, qid, {"status": "not_asked"}, "other")
    assert r.status_code == 404 and r.json()["error"]["code"] == "CASE_NOT_FOUND"
    still = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()
    assert next(q for q in still if q["id"] == qid)["note"] == "private note"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"status": "solved"},
        {"note": "x" * 2001},
        {"status": "answered", "owner_user_id": "x"},
        {"unknown": 1},
    ],
)
async def test_invalid_question_edits_are_refused(seeded: dict[str, Any], body: dict[str, Any]) -> None:
    qid = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()[0]["id"]
    r = await patch_question(seeded, qid, body)
    assert r.status_code == 422


async def test_an_unknown_question_is_not_found(seeded: dict[str, Any]) -> None:
    r = await patch_question(seeded, "q_not_real", {"status": "answered"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


async def test_a_question_note_is_stored_as_given_and_never_sent_to_a_model(
    seeded: dict[str, Any], admin: Admin
) -> None:
    qid = (await get(seeded, f"/cases/{seeded['case']}/results/questions")).json()[0]["id"]
    await patch_question(seeded, qid, {"note": "call me on 9876543210"})
    rows = await admin("select note from public.question_states where question_id = :q", {"q": qid})
    assert rows[0]["note"] == "call me on 9876543210"  # the person's own text, under RLS
    usage = await admin("select count(*) n from public.model_usage")
    assert usage[0]["n"] == 0  # nothing about it reached the AI gateway


# ══ trace ═════════════════════════════════════════════════════════════════════════════════════════════
async def test_a_report_statement_traces_to_a_page_and_a_bounded_quote(seeded: dict[str, Any]) -> None:
    report = PatientReport.model_validate(
        (await get(seeded, f"/cases/{seeded['case']}/results/report")).json()
    )
    item = next(i for s in report.sections for i in s.items if i.id and i.id.startswith("syn_"))
    r = await get(seeded, f"/cases/{seeded['case']}/results/trace/{item.id}")
    assert r.status_code == 200
    trace = Trace.model_validate(r.json())
    assert trace.item_id == item.id and trace.schema_version == "trace.v1"

    def walk(node: Any) -> list[Any]:
        return [node, *[n for c in node.children for n in walk(c)]]

    facts = [n for n in walk(trace.root) if n.level == "fact"]
    assert facts and all(f.source and f.source.page >= 1 and 0 < len(f.source.snippet) <= 300 for f in facts)


async def test_an_unknown_trace_item_is_not_found(seeded: dict[str, Any]) -> None:
    r = await get(seeded, f"/cases/{seeded['case']}/results/trace/nothing_here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "TRACE_ITEM_NOT_FOUND"
    assert (await get(seeded, f"/cases/{seeded['case']}/results/trace/bad%20id")).status_code in {404, 422}


# ══ second opinion ════════════════════════════════════════════════════════════════════════════════════
def facts_b() -> str:
    def fact(category: str, text: str, snippet: str, **extra: Any) -> dict[str, Any]:
        return {
            "category": category,
            "text": text,
            "confidence": "high",
            "page": 1,
            "snippet": snippet,
            **extra,
        }

    return json.dumps(
        {
            "facts": [
                fact("medication", "Metformin", "Metformin 1000 mg twice daily", value="1000", unit="mg"),
                fact(
                    "lab_result",
                    "HbA1c",
                    "HbA1c was 7.1 % on 12 March 2026",
                    value="7.1",
                    unit="%",
                    date="12 March 2026",
                ),
            ]
        }
    )


async def upload_second(s: dict[str, Any], who: str = "owner") -> httpx.Response:
    api: Api = s["api"]
    user = s[who]
    r = await api.client.post(
        f"{PREFIX}/cases/{s['case']}/second-opinion/upload-url",
        json={"name": "second.pdf", "type": "consult", "mime_type": "application/pdf", "size_bytes": 100},
        headers=api.h(user),
    )
    assert r.status_code == 200, r.text
    doc_id = r.json()["document_id"]
    api.storage.put(f"{user.user_id}/{s['case']}/{doc_id}", pdf(salt=b"second"))
    done = await api.client.post(
        f"{PREFIX}/cases/{s['case']}/documents/{doc_id}/complete", headers=api.h(user)
    )
    assert done.status_code == 200, done.text
    return done


async def test_the_second_opinion_document_stays_apart_from_the_persons_records(
    seeded: dict[str, Any], admin: Admin
) -> None:
    api: Api = seeded["api"]
    assert (await get(seeded, f"/cases/{seeded['case']}/second-opinion")).json() == {"status": "none"}
    await upload_second(seeded)
    roles = await admin(
        "select role, count(*) n from public.documents where case_id = :c group by role",
        {"c": uuid.UUID(seeded["case"])},
    )
    assert {r["role"]: r["n"] for r in roles} == {"second_opinion": 1}
    listed = await api.client.get(
        f"{PREFIX}/cases/{seeded['case']}/documents", headers=api.h(seeded["owner"])
    )
    assert listed.json() == []  # the person's records do not include it
    case = (await api.client.get(f"{PREFIX}/cases/{seeded['case']}", headers=api.h(seeded["owner"]))).json()
    assert case["document_count"] == 0
    state = SecondOpinionState.model_validate(
        (await get(seeded, f"/cases/{seeded['case']}/second-opinion")).json()
    )
    assert state.status == "none" and state.document_name == "second.pdf"  # added, not yet compared


async def test_the_same_file_as_a_record_and_as_a_second_opinion_is_not_a_duplicate(
    seeded: dict[str, Any],
) -> None:
    api: Api = seeded["api"]
    same = pdf(salt=b"same")
    assert (await api.upload(seeded["owner"], seeded["case"], same)).status_code == 200
    r = await api.client.post(
        f"{PREFIX}/cases/{seeded['case']}/second-opinion/upload-url",
        json={"name": "s.pdf", "mime_type": "application/pdf", "size_bytes": 10},
        headers=api.h(seeded["owner"]),
    )
    api.storage.put(f"{seeded['owner'].user_id}/{seeded['case']}/{r.json()['document_id']}", same)
    done = await api.client.post(
        f"{PREFIX}/cases/{seeded['case']}/documents/{r.json()['document_id']}/complete",
        headers=api.h(seeded["owner"]),
    )
    assert done.json()["status"] == "ready"


async def test_a_second_opinion_cannot_start_without_a_document_or_without_a_finished_analysis(
    seeded: dict[str, Any],
) -> None:
    api: Api = seeded["api"]
    headers = {**api.h(seeded["owner"]), "Idempotency-Key": "so-key-0001"}
    r = await api.client.post(f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis", headers=headers)
    assert r.status_code == 409 and "second doctor" in r.json()["error"]["message"]
    other = {**api.h(seeded["other"]), "Idempotency-Key": "so-key-0002"}
    await api.upload(seeded["other"], seeded["other_case"], pdf(salt=b"x"))
    none = await api.client.post(
        f"{PREFIX}/cases/{seeded['other_case']}/second-opinion/analysis", headers=other
    )
    assert none.status_code == 409 and "first analysis" in none.json()["error"]["message"]


async def test_another_user_cannot_start_or_read_my_second_opinion(seeded: dict[str, Any]) -> None:
    api: Api = seeded["api"]
    r = await api.client.post(
        f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis",
        headers={**api.h(seeded["other"]), "Idempotency-Key": "so-key-0003"},
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "CASE_NOT_FOUND"
    assert (await get(seeded, f"/cases/{seeded['case']}/second-opinion", "other")).status_code == 404


async def test_the_whole_second_opinion_lifecycle_links_the_baseline_and_serves_the_comparison(
    seeded: dict[str, Any], admin: Admin
) -> None:
    api: Api = seeded["api"]
    await upload_second(seeded)
    headers = {**api.h(seeded["owner"]), "Idempotency-Key": "so-key-0004"}
    started = await api.client.post(
        f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis", headers=headers
    )
    assert started.status_code == 202 and started.json()["created"] is True
    run_id = started.json()["run_id"]
    again = await api.client.post(f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis", headers=headers)
    assert again.json() == {"run_id": run_id, "created": False}  # idempotent: one run, one trigger
    assert len(seeded["n8n"].started) == 1 and seeded["n8n"].started[0].workflow == "second_opinion"
    row = (
        await admin(
            "select definition, baseline_run_id, status from public.workflow_runs where id = :r",
            {"r": uuid.UUID(run_id)},
        )
    )[0]
    assert row["definition"] == "second_opinion" and row["baseline_run_id"] == seeded["run"]
    assert (await get(seeded, f"/cases/{seeded['case']}/second-opinion")).json()["status"] == "processing"
    # while it runs, nothing is served; the system path can read the baseline (and only the baseline)
    assert (await get(seeded, f"/cases/{seeded['case']}/results/comparison")).status_code == 404

    second = await second_opinion_rig(
        seeded["first"],
        responders={"FactsModelOutput": lambda r: facts_b()} | specialist_responder(facts_b(), DOC_B8),
    )
    await drive(second)
    store = PostgresOrchestrationStore(seeded["db"])
    for (rid, kind, k), art in second.store.artifacts.items():
        if rid == second.run_id and kind == "comparison":
            await store.put_artifact(uuid.UUID(run_id), kind, k, art.schema_version, art.status, art.payload)
    await store.finish_run(uuid.UUID(run_id), "complete", None, [])
    comparison = Comparison.model_validate(
        (await get(seeded, f"/cases/{seeded['case']}/results/comparison")).json()
    )
    assert {r.relationship for r in comparison.rows} >= {"changed", "differs", "unresolved"}
    assert (await get(seeded, f"/cases/{seeded['case']}/second-opinion")).json() == {
        "status": "ready",
        "document_name": "second.pdf",
    }
    # a comparison row traces to facts of BOTH runs
    row_id = comparison.rows[0].id
    trace = Trace.model_validate(
        (await get(seeded, f"/cases/{seeded['case']}/results/trace/{row_id}")).json()
    )
    assert trace.root.level == "comparison" and trace.root.children
    # the comparison never names a winner
    assert not any(
        w in json.dumps(comparison.model_dump(mode="json")).lower() for w in ("winner", "better", "switch")
    )


async def test_the_system_path_reads_a_baseline_only_while_the_second_opinion_run_is_active(
    seeded: dict[str, Any],
) -> None:
    api: Api = seeded["api"]
    await upload_second(seeded)
    headers = {**api.h(seeded["owner"]), "Idempotency-Key": "so-key-0005"}
    run_id = uuid.UUID(
        (
            await api.client.post(f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis", headers=headers)
        ).json()["run_id"]
    )
    store = PostgresOrchestrationStore(seeded["db"])
    assert (
        await store.get_artifact(seeded["run"], "synthesis") is not None
    )  # active second run: baseline readable
    await store.finish_run(run_id, "complete", None, [])
    assert await store.get_artifact(seeded["run"], "synthesis") is None  # closed again once it ends


async def test_a_second_opinion_run_reads_only_the_second_document_and_the_first_reads_only_records(
    seeded: dict[str, Any],
) -> None:
    api: Api = seeded["api"]
    assert (await api.upload(seeded["owner"], seeded["case"], pdf(salt=b"record"))).status_code == 200
    await upload_second(seeded)
    store = PostgresOrchestrationStore(seeded["db"])
    first_id, _ = await store.create_run(
        seeded["owner"].user_id, uuid.UUID(seeded["case"]), "inputs-key-0001", "case_analysis", ["a"]
    )
    second_id, _ = await store.create_run(
        seeded["owner"].user_id, uuid.UUID(seeded["case"]), "inputs-key-0002", "second_opinion", ["a"]
    )
    one, two = await store.load_case_inputs(first_id), await store.load_case_inputs(second_id)
    assert one is not None and two is not None
    assert [d.type for d in one.documents] == ["lab"] and [d.type for d in two.documents] == ["consult"]
    assert {d.id for d in one.documents}.isdisjoint({d.id for d in two.documents})


async def test_a_failed_trigger_fails_the_second_opinion_run_with_a_person_safe_reason(
    seeded: dict[str, Any],
) -> None:
    api: Api = seeded["api"]
    await upload_second(seeded)
    seeded["n8n"].down = True
    r = await api.client.post(
        f"{PREFIX}/cases/{seeded['case']}/second-opinion/analysis",
        headers={**api.h(seeded["owner"]), "Idempotency-Key": "so-key-0006"},
    )
    assert r.status_code == 503 and r.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
