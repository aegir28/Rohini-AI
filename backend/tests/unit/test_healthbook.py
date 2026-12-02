"""The Health Book: one person's reports put together. Results only, each thing once, newest first, never advice."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import people as people_api
from app.casemodel.healthbook import ReportIn, build, history, medicines, pending_tests, to_ask, to_collect
from app.core.config import Settings
from app.main import create_app
from tests.support import ISSUER, FakeDatabase, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("11111111-1111-4111-8111-111111111111")
PERSON = uuid.UUID("44444444-4444-4444-8444-444444444444")


def t4(en: str, hi: str | None = None) -> dict[str, Any]:
    return {"en": en, "simple": en, "hi": hi or en, "hinglish": en, "translated": hi is not None}


def timeline(*items: tuple[str, str, str]) -> dict[str, Any]:
    return {
        "type": "swimlane_timeline",
        "data": {"items": [{"date": d, "label": lb, "lane": ln} for d, lb, ln in items]},
    }


def board(date: str, name: str, value: float) -> dict[str, Any]:
    row = {"name": name, "value": value, "unit": "g/dL", "low": 12, "high": 15, "status": "low"}
    return {"type": "range_bullets", "data": {"date": date, "rows": [row]}}


NEW = ReportIn(
    case_id="c-new",
    title="Tiredness",
    updated="2026-05-14",
    report={
        "visuals": [
            board("2026-05-12", "Haemoglobin", 10.4),
            timeline(
                ("2026-05-12", "Blood test", "Tests and notes"),
                ("2026-01-10", "Blood test", "Tests and notes"),
            ),
        ],
        "medicines": [{"text": t4("Iron tablet 100 mg", "आयरन की गोली 100 mg"), "frequency": "once daily"}],
        "tests": [
            {"text": t4("Vitamin B12 test"), "status": "not_done"},
            {"text": t4("X-ray report present"), "status": "done"},
        ],
        "record_requests": [
            {"text": t4("The result of the Vitamin B12 test"), "kind": "result", "evidence": ["g1"]}
        ],
    },
    questions=[("Which test is next?", "not_asked"), ("Is the dose right?", "answered")],
)
OLD = ReportIn(
    case_id="c-old",
    title="Check-up",
    updated="2026-01-12",
    report={
        "visuals": [
            board("2026-01-10", "Haemoglobin", 9.1),
            timeline(
                ("2026-01-10", "Blood test", "Tests and notes"), ("2025-12-01", "Chest X-ray", "Imaging")
            ),
        ],
        "medicines": [{"text": t4("Iron tablet 100 mg")}, {"text": t4("Vitamin D 60000 IU")}],
        "tests": [{"text": t4("Vitamin B12 test"), "status": "not_done"}],
    },
    questions=[("Old question?", "asked")],
)
REPORTS = [NEW, OLD]  # newest first, as the endpoint passes them


def test_history_is_every_dated_item_once_newest_first() -> None:
    items = history(REPORTS)
    assert [(i["date"], i["label"]) for i in items] == [
        ("2026-05-12", "Blood test"),
        ("2026-01-10", "Blood test"),
        ("2025-12-01", "Chest X-ray"),
    ]
    assert items[2]["kind"] == "imaging" and items[0]["kind"] == "test"
    assert items[1]["case_id"] == "c-new", "a repeated item is kept from the newest report"


def test_medicines_are_listed_once_from_the_newest_report_in_the_asked_language() -> None:
    en = medicines(REPORTS, "en")
    assert [m["name"] for m in en] == ["Iron tablet 100 mg", "Vitamin D 60000 IU"]
    assert en[0] == {
        "name": "Iron tablet 100 mg",
        "case_id": "c-new",
        "seen_on": "2026-05-14",
        "frequency": "once daily",
    }
    assert medicines(REPORTS, "hi")[0]["name"] == "आयरन की गोली 100 mg"


def test_only_tests_not_done_are_pending_and_each_once() -> None:
    assert pending_tests(REPORTS, "en") == [{"text": "Vitamin B12 test", "case_id": "c-new"}]


def test_questions_not_yet_asked_are_counted_per_case() -> None:
    assert to_ask(REPORTS) == [{"case_id": "c-new", "title": "Tiredness", "open": 1, "total": 2}]


def test_record_requests_are_carried_into_the_book_once_each() -> None:
    assert to_collect(REPORTS, "en") == [
        {"text": "The result of the Vitamin B12 test", "kind": "result", "case_id": "c-new"}
    ]


def test_the_whole_book() -> None:
    book = build(REPORTS, "en")
    assert book["reports_used"] == 2 and book["since"] == "2026-01-12"
    assert len(book["trends"]) == 1 and len(book["trends"][0]["points"]) == 2
    assert set(book) == {
        "reports_used",
        "since",
        "trends",
        "history",
        "medicines",
        "pending_tests",
        "to_ask",
        "to_collect",
    }
    assert book["to_collect"] == [
        {"text": "The result of the Vitamin B12 test", "kind": "result", "case_id": "c-new"}
    ]


def test_an_empty_or_odd_book_is_empty_not_an_error() -> None:
    assert build([], "en") == {
        "reports_used": 0,
        "since": None,
        "trends": [],
        "history": [],
        "medicines": [],
        "pending_tests": [],
        "to_ask": [],
        "to_collect": [],
    }
    junk = ReportIn(
        "c",
        "t",
        "not-a-date",
        {
            "visuals": [{"type": "swimlane_timeline", "data": {"items": [{"date": 5}]}}, {}],
            "medicines": [{}],
            "tests": [{"status": "not_done"}],
        },
    )
    book = build([junk], "xx")
    assert (
        book["history"] == []
        and book["medicines"] == []
        and book["pending_tests"] == []
        and book["since"] is None
    )


def test_the_book_shows_no_internals_and_gives_no_advice() -> None:
    import json

    text = json.dumps(build(REPORTS, "en")).lower()
    for banned in (
        "evidence",
        "source",
        "specialist",
        "confidence",
        "you should",
        "stop taking",
        "better",
        "worse",
        "diagnos",
    ):
        assert banned not in text, banned


# ── the endpoint ─────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


@pytest.fixture
def client(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    settings = Settings(environment="test", supabase_jwt_issuer=ISSUER, _env_file=None)
    app = create_app(settings, database=FakeDatabase(), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    case = SimpleNamespace(
        id=uuid.uuid4(), title="Tiredness", code="AC-1", updated_at=datetime(2026, 5, 14, tzinfo=UTC)
    )
    empty = SimpleNamespace(
        id=uuid.uuid4(), title=None, code="AC-2", updated_at=datetime(2026, 5, 1, tzinfo=UTC)
    )

    async def get_person(conn: Any, owner: uuid.UUID, person_id: uuid.UUID) -> dict[str, Any] | None:
        return {"id": person_id} if person_id == PERSON else None

    async def list_cases(conn: Any, owner: uuid.UUID, person_id: uuid.UUID) -> list[Any]:
        return [case, empty]

    class Reader:
        def __init__(self, database: Any) -> None: ...

        async def latest_run(self, user: Any, case_id: uuid.UUID, definition: str) -> Any:
            return (
                (uuid.uuid4(), None) if case_id == case.id else None
            )  # the second case has no finished review

        async def load(self, user: Any, run_id: Any, case_id: Any, definition: str, kinds: Any) -> Any:
            assert set(kinds) == {"case_report", "questions"}
            q = SimpleNamespace(id="q1", text="Which test is next?", status="not_asked")
            return SimpleNamespace(case_report=NEW.report, questions=[q], states={})

    monkeypatch.setattr(people_api, "get_person", get_person)
    monkeypatch.setattr(people_api.case_repo, "list_cases", list_cases)  # type: ignore[attr-defined]
    monkeypatch.setattr(people_api, "ResultReader", Reader)
    monkeypatch.setattr(people_api, "with_states", lambda qs, states: qs)
    with TestClient(app) as c:
        yield c


def auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def test_the_endpoint_returns_the_book_and_nothing_cacheable(client: TestClient, keys: KeyPair) -> None:
    r = client.get(f"/api/v1/people/{PERSON}/health-book?lang=hi", headers=auth(keys))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reports_used"] == 1 and body["medicines"][0]["name"] == "आयरन की गोली 100 mg"
    assert body["to_ask"][0]["open"] == 1 and body["to_ask"][0]["title"] == "Tiredness"
    assert (
        body["to_collect"][0]["text"] == "The result of the Vitamin B12 test"
        and body["to_collect"][0]["kind"] == "result"
    )
    assert "since" in body and r.headers["cache-control"] == "no-store"


def test_someone_elses_person_is_not_found_and_sign_in_is_needed(client: TestClient, keys: KeyPair) -> None:
    other = uuid.uuid4()
    assert client.get(f"/api/v1/people/{other}/health-book", headers=auth(keys)).status_code == 404
    assert client.get(f"/api/v1/people/{PERSON}/health-book").status_code == 401
    assert client.get(f"/api/v1/people/{PERSON}/health-book?lang=fr", headers=auth(keys)).status_code == 422
