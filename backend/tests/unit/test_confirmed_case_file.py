"""Confirmed Case File v0: the fact derivation (pure), and the routes, with the flag off (default) and on."""

import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.database import SystemOperation
from app.main import create_app
from app.services.case_facts import MAX_FACTS, derive_facts, fact_key
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint
from tests.unit.test_case_share_api import CASE, LINK, RUN, USER, Rows

TOKEN = "aValidLookingToken1234567890"


def t4(en: str) -> dict[str, Any]:
    return {"en": en, "simple": en, "hi": en, "hinglish": en}


REPORT: dict[str, Any] = {
    "prescription_cards": [
        {"name": "Metformin", "dose": "500 mg", "form": "tablet"},
        {"name": "Metformin", "dose": "500 mg", "form": "tablet"},  # a duplicate line is offered once
        {"name": "Amlodipine", "dose": None, "form": None},
    ],
    "findings_by_area": [
        {
            "area": "general",
            "items": [
                {"kind": "condition", "certainty": "documented", "text": t4("Type 2 diabetes")},
                {"kind": "condition", "certainty": "suspected", "text": t4("Anaemia")},
                {"kind": "condition", "certainty": "reported", "text": t4("Penicillin allergy")},
                {"kind": "symptom", "text": t4("Tiredness")},
            ],
        }
    ],
    "conditions": [{"text": t4("A ranked possibility that must never be offered")}],
    "test_cards": [
        {
            "tests": [
                {
                    "name": "HbA1c",
                    "value": "7.9 %",
                    "range": "4-5.6",
                    "date": "12 Mar 2026",
                    "colour": "amber",
                },
                {"name": "Sodium", "value": "140 mmol/L", "range": None, "date": None, "colour": "green"},
            ]
        }
    ],
    "prescription": {"date": "12 Mar 2026", "follow_up": {"date": "12 Apr 2026"}},
}


# ── the derivation ──────────────────────────────────────────────────────────────────────────────
def test_facts_are_the_records_own_words_and_never_a_possibility() -> None:
    facts = derive_facts(REPORT)
    labels = {(f["kind"], f["label"]) for f in facts}
    assert ("medicine", "Metformin 500 mg tablet") in labels
    assert ("medicine", "Amlodipine") in labels
    assert ("condition", "Type 2 diabetes") in labels
    assert ("allergy", "Penicillin allergy") in labels
    assert ("result", "HbA1c 7.9 % (4-5.6), 12 Mar 2026") in labels
    assert ("date", "12 Apr 2026") in labels
    text = " ".join(f["label"] for f in facts)
    assert "Anaemia" not in text and "ranked possibility" not in text  # suspected / possible: never offered
    assert "Sodium" not in text  # a normal result is not listed while one needs attention
    assert sum(1 for f in facts if f["label"].startswith("Metformin")) == 1


def test_keys_are_stable_and_distinct_by_kind() -> None:
    assert derive_facts(REPORT) == derive_facts(REPORT)
    assert fact_key("medicine", "Metformin") != fact_key("condition", "Metformin")
    assert fact_key("medicine", "Metformin  500") == fact_key("medicine", "metformin 500")


def test_an_empty_or_odd_report_gives_no_facts_and_no_crash() -> None:
    assert derive_facts({}) == []
    assert (
        derive_facts({"prescription_cards": [None, "x"], "test_cards": [{"tests": [{"value": "1"}]}]}) == []
    )


def test_normal_results_show_a_few_when_nothing_needs_attention() -> None:
    report = {
        "test_cards": [{"tests": [{"name": f"T{i}", "value": "1", "colour": "green"} for i in range(9)]}]
    }
    assert len(derive_facts(report)) == 4


def test_the_list_is_capped() -> None:
    report = {"prescription_cards": [{"name": f"Med{i}", "dose": None, "form": None} for i in range(100)]}
    assert len(derive_facts(report)) == MAX_FACTS


# ── the routes ──────────────────────────────────────────────────────────────────────────────────
@dataclass
class Db:
    """Answers by SQL fragment; remembers each call's parameters."""

    answers: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def run(self, statement: Any, params: dict[str, Any] | None) -> Rows:
        sql = str(statement)
        for name, rows in self.answers.items():
            if name in sql:
                self.calls.append((name, params or {}))
                return Rows(rows)
        raise AssertionError(f"no fake answer configured for: {sql}")

    @asynccontextmanager
    async def user_session(self, user: Any) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                return db.run(statement, params)

        yield Conn()

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        assert operation is SystemOperation.CASE_SHARE
        async with self.user_session(None) as conn:
            yield conn


class Audit:
    def __init__(self) -> None:
        self.rows: list[tuple[str, dict[str, Any]]] = []

    async def record_completed(self, action: Any, **kw: Any) -> None:
        self.rows.append((str(action), kw))


@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def make_client(db: Db, keys: KeyPair, *, enabled: bool, admin: bool = False) -> Iterator[TestClient]:
    extra: dict[str, Any] = {"admin_user_ids": [USER], "admin_roles": {USER: "reviewer"}} if admin else {}
    settings = Settings(
        environment="test",
        supabase_jwt_issuer=ISSUER,
        confirmed_case_file_enabled=enabled,
        _env_file=None,
        **extra,
    )
    app = create_app(settings, database=db, key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    audit = Audit()
    app.state.case_share._audit = audit
    app.state.test_audit = audit
    with TestClient(app) as c:
        yield c


def auth(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def peek_row() -> list[dict[str, Any]]:
    return [{"link_id": LINK, "owner_user_id": USER, "case_id": CASE, "run_id": RUN, "case_report": REPORT}]


def test_the_flag_is_off_by_default() -> None:
    assert Settings(environment="test", _env_file=None).confirmed_case_file_enabled is False


def test_every_route_is_404_and_touches_nothing_while_the_flag_is_off(keys: KeyPair) -> None:
    db = Db()  # no answers: any database call fails the test
    for c in make_client(db, keys, enabled=False, admin=True):
        some_key = fact_key("medicine", "x")
        assert c.get(f"/api/v1/shared/{TOKEN}/facts").status_code == 404
        r = c.put(f"/api/v1/shared/{TOKEN}/facts/{some_key}", json={"state": "confirmed"})
        assert r.status_code == 404
        assert c.post(f"/api/v1/shared/{TOKEN}/facts/overall").status_code == 404
        assert c.get(f"/api/v1/cases/{CASE}/share-links/fact-review", headers=auth(keys)).status_code == 404
        assert c.get("/api/v1/admin/fact-corrections", headers=auth(keys)).status_code == 404
    assert db.calls == []


def test_the_doctor_sees_the_facts_with_their_answers_so_far(keys: KeyPair) -> None:
    metformin = fact_key("medicine", "Metformin 500 mg tablet")
    db = Db(
        {
            "case_share_peek": peek_row(),
            "case_share_fact_list": [
                {"fact_key": metformin, "state": "corrected", "correction": "850 mg", "overall_at": None}
            ],
        }
    )
    for c in make_client(db, keys, enabled=True):
        r = c.get(f"/api/v1/shared/{TOKEN}/facts")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["overall"] is False
        by_key = {f["key"]: f for f in body["facts"]}
        assert by_key[metformin]["state"] == "corrected" and by_key[metformin]["correction"] == "850 mg"
        assert all("state" not in f for k, f in by_key.items() if k != metformin)
        assert "owner" not in r.text and str(CASE) not in r.text  # no identity of the patient or the case
        assert r.headers["cache-control"] == "no-store"


def test_a_tap_is_stored_with_the_label_from_the_report_not_the_client(keys: KeyPair) -> None:
    key = fact_key("medicine", "Metformin 500 mg tablet")
    db = Db({"case_share_peek": peek_row(), "case_share_fact_set": [{"_scalar": True}]})
    for c in make_client(db, keys, enabled=True):
        r = c.put(
            f"/api/v1/shared/{TOKEN}/facts/{key}",
            json={"state": "corrected", "correction": " Metformin 850 mg "},
        )
        assert r.status_code == 204, r.text
        sent = dict(db.calls)["case_share_fact_set"]
        assert sent["l"] == "Metformin 500 mg tablet" and sent["f"] == "medicine"
        assert sent["c"] == "Metformin 850 mg" and sent["s"] == "corrected"
        audit = c.app.state.test_audit.rows  # type: ignore[attr-defined]
        assert len(audit) == 1 and audit[0][0] == "share.fact_check"
        # the audit row is content-free: the state only, never the label or the correction
        assert audit[0][1]["metadata"] == {"status": "corrected"}
        assert audit[0][1]["target_id"] == str(LINK)


def test_corrected_needs_a_correction_and_only_then(keys: KeyPair) -> None:
    key = fact_key("medicine", "Metformin 500 mg tablet")
    db = Db()
    for c in make_client(db, keys, enabled=True):
        assert c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "corrected"}).status_code == 400
        r = c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "confirmed", "correction": "x"})
        assert r.status_code == 400
        r = c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "corrected", "correction": "   "})
        assert r.status_code == 400
        r = c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "corrected", "correction": "x" * 201})
        assert r.status_code == 422
        assert c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "maybe"}).status_code == 422
    assert db.calls == []


def test_a_key_the_report_did_not_produce_is_refused(keys: KeyPair) -> None:
    db = Db({"case_share_peek": peek_row()})
    for c in make_client(db, keys, enabled=True):
        r = c.put(f"/api/v1/shared/{TOKEN}/facts/medicine_ffffffffff", json={"state": "confirmed"})
        assert r.status_code == 404
        assert c.put(f"/api/v1/shared/{TOKEN}/facts/BAD", json={"state": "confirmed"}).status_code == 422


def test_a_dead_link_is_404_for_every_doctor_route(keys: KeyPair) -> None:
    key = fact_key("medicine", "Metformin 500 mg tablet")
    db = Db({"case_share_peek": []})
    for c in make_client(db, keys, enabled=True):
        assert c.get(f"/api/v1/shared/{TOKEN}/facts").status_code == 404
        assert c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "confirmed"}).status_code == 404
        assert c.post(f"/api/v1/shared/{TOKEN}/facts/overall").status_code == 404


def test_a_link_that_dies_between_read_and_write_is_404_and_not_audited(keys: KeyPair) -> None:
    key = fact_key("medicine", "Metformin 500 mg tablet")
    db = Db({"case_share_peek": peek_row(), "case_share_fact_set": [{"_scalar": False}]})
    for c in make_client(db, keys, enabled=True):
        assert c.put(f"/api/v1/shared/{TOKEN}/facts/{key}", json={"state": "confirmed"}).status_code == 404
        assert c.app.state.test_audit.rows == []  # type: ignore[attr-defined]


def test_looks_right_overall_sends_the_facts_the_server_derived(keys: KeyPair) -> None:
    db = Db({"case_share_peek": peek_row(), "case_share_fact_overall": [{"_scalar": 5}]})
    for c in make_client(db, keys, enabled=True):
        r = c.post(f"/api/v1/shared/{TOKEN}/facts/overall")
        assert r.status_code == 204, r.text
        sent = dict(db.calls)["case_share_fact_overall"]["f"]
        assert '"Metformin 500 mg tablet"' in sent and "Anaemia" not in sent
        audit = c.app.state.test_audit.rows  # type: ignore[attr-defined]
        assert audit[0][0] == "share.fact_overall" and audit[0][1]["metadata"] == {"count": 5}


def test_overall_on_a_dead_link_is_404(keys: KeyPair) -> None:
    db = Db({"case_share_peek": peek_row(), "case_share_fact_overall": [{"_scalar": -1}]})
    for c in make_client(db, keys, enabled=True):
        assert c.post(f"/api/v1/shared/{TOKEN}/facts/overall").status_code == 404


def test_the_patient_sees_counts_and_the_corrected_values(keys: KeyPair) -> None:
    t1, t2 = datetime(2026, 11, 20, tzinfo=UTC), datetime(2026, 11, 21, tzinfo=UTC)
    rows: list[dict[str, Any]] = [
        {"fact_key": "medicine_aaaaaaaaaa", "fact_kind": "medicine", "label": "Metformin 500 mg",
         "state": "corrected", "correction": "Metformin 850 mg", "updated_at": t2},
        {"fact_key": "result_bbbbbbbbbb", "fact_kind": "result", "label": "HbA1c 7.9 %",
         "state": "confirmed", "correction": None, "updated_at": t1},
        {"fact_key": "date_cccccccccc", "fact_kind": "date", "label": "12 Mar 2026",
         "state": "not_sure", "correction": None, "updated_at": t1},
    ]  # fmt: skip
    db = Db({"case_fact_review_for_case": rows})
    for c in make_client(db, keys, enabled=True):
        r = c.get(f"/api/v1/cases/{CASE}/share-links/fact-review", headers=auth(keys))
        assert r.status_code == 200, r.text
        body = r.json()
        assert (body["confirmed"], body["corrected"], body["not_sure"]) == (1, 1, 1)
        assert body["reviewed_at"].startswith("2026-11-21")
        assert body["corrected_facts"] == [
            {"key": "medicine_aaaaaaaaaa", "kind": "medicine", "label": "Metformin 500 mg",
             "correction": "Metformin 850 mg"}
        ]  # fmt: skip


def test_the_patient_with_no_review_gets_404_and_needs_sign_in(keys: KeyPair) -> None:
    db = Db({"case_fact_review_for_case": []})
    for c in make_client(db, keys, enabled=True):
        assert c.get(f"/api/v1/cases/{CASE}/share-links/fact-review", headers=auth(keys)).status_code == 404
        assert c.get(f"/api/v1/cases/{CASE}/share-links/fact-review").status_code == 401


def test_the_corrections_list_is_for_administrators_only(keys: KeyPair) -> None:
    listing = [
        {"fact_kind": "medicine", "label": "Metformin 500 mg", "correction": "850 mg", "updated_at": "x"}
    ]
    db = Db({"admin_list_fact_corrections": [{"_scalar": listing}]})
    for c in make_client(db, keys, enabled=True, admin=False):
        assert c.get("/api/v1/admin/fact-corrections", headers=auth(keys)).status_code == 404
    for c in make_client(db, keys, enabled=True, admin=True):
        r = c.get("/api/v1/admin/fact-corrections", headers=auth(keys))
        assert r.status_code == 200 and r.json() == listing


def test_ids_in_this_module_are_real_uuids() -> None:
    assert uuid.UUID(str(LINK)) and uuid.UUID(str(CASE))
