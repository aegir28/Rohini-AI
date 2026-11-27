"""Doctor brief: the pure builder (facts only, never a possibility), and the read-only owner route behind its flag."""

import json
import uuid
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.cases import case_not_found
from app.services.doctor_brief import DoctorBrief, build_doctor_brief
from tests.support import ISSUER, KeyPair, StaticKeyProvider, claims, make_keypair, mint

USER = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
CASE = uuid.UUID("00000000-0000-0000-0000-0000000000c1")


def t4(en: str) -> dict[str, Any]:
    return {"en": en, "simple": en, "hi": en, "hinglish": en}


REPORT: dict[str, Any] = {
    "symptoms": [
        {"text": t4("Fever for 3 days"), "label": t4("Fever"), "from": "you"},
        {"text": t4("Cough, dry"), "label": t4("Cough"), "from": "both"},
        {"text": t4("Mild anaemia pattern"), "label": t4("Low blood count"), "from": "records"},
    ],
    "prescription_cards": [
        {"name": "Metformin", "dose": "500 mg", "form": "tablet"},
        {"name": "Metformin", "dose": "500 mg", "form": "tablet"},
        {"name": "Amlodipine", "dose": "5 mg", "form": None},
    ],
    "findings_by_area": [
        {
            "area": "general",
            "items": [
                {"kind": "condition", "certainty": "documented", "text": t4("Type 2 diabetes")},
                {"kind": "condition", "certainty": "suspected", "text": t4("Dengue")},
                {"kind": "condition", "certainty": "reported", "text": t4("Penicillin allergy")},
            ],
        }
    ],
    # Things that must NEVER reach the brief:
    "conditions": [{"text": t4("Possible viral pneumonia"), "short": t4("Pneumonia"), "rank": 1}],
    "red_flags": [{"text": t4("Chest pain with sweating"), "action": t4("Go now")}],
    "team_findings": {"default": [{"text": t4("The specialist thinks this is lupus")}], "details": []},
    "evidence_map": {"e1": {"source": "https://example.test/record.pdf"}},
    "prescription": {
        "date": "12 Mar 2026",
        "doctor_wrote": {"text": t4("The doctor under-treated this"), "fits": False},
        "follow_up": {"date": "12 Apr 2026", "text": t4("Come back"), "passed": False},
    },
    "test_cards": [
        {
            "tests": [
                {
                    "name": "HbA1c",
                    "value": "7.9 %",
                    "range": "4-5.6 %",
                    "date": "12 Mar 2026",
                    "colour": "amber",
                },
                {
                    "name": "Sodium",
                    "value": "140 mmol/L",
                    "range": "135-145",
                    "date": "12 Mar 2026",
                    "colour": "green",
                },
                {"name": "CRP", "value": "48 mg/L", "range": "0-5", "date": None, "colour": "red"},
            ]
        }
    ],
    "record_requests": [
        {"text": t4("Ask the lab for the chest X-ray images"), "kind": "images", "evidence": []}
    ],
    "questions": {
        "current": [
            {"id": "q1", "text": "Is my sugar control enough?", "score": 3},
            {"id": "q2", "text": "Do I need a chest X-ray?", "score": 9},
        ],
        "second": [],
    },
}


def test_the_brief_holds_the_facts_as_written() -> None:
    b = build_doctor_brief(REPORT)
    assert b.reason == ["Fever", "Cough"]  # the patient's own symptoms, not the one found only in records
    assert b.medicines == ["Metformin 500 mg tablet", "Amlodipine 5 mg"]  # doses as written, no duplicate
    assert b.conditions == ["Type 2 diabetes"]
    assert b.allergies == ["Penicillin allergy"] and b.allergies_none_known is False
    assert [(r.name, r.value, r.range, r.date) for r in b.results] == [
        ("HbA1c", "7.9 %", "4-5.6 %", "12 Mar 2026"),  # unit and printed range kept
        ("CRP", "48 mg/L", "0-5", None),
    ]
    assert "HbA1c (12 Mar 2026)" in b.done and "Prescription dated 12 Mar 2026" in b.done
    assert b.pending == ["Follow-up date written: 12 Apr 2026", "Ask the lab for the chest X-ray images"]
    assert b.questions == ["Do I need a chest X-ray?", "Is my sugar control enough?"]  # top question first


def test_a_normal_result_is_not_a_key_abnormal_result() -> None:
    assert "Sodium" not in [r.name for r in build_doctor_brief(REPORT).results]


def test_no_possibility_no_verdict_no_link_ever() -> None:
    blob = json.dumps(build_doctor_brief(REPORT).model_dump()).lower()
    for banned in (
        "pneumonia",
        "dengue",
        "lupus",
        "under-treated",
        "chest pain",
        "http",
        "example.test",
        "anaemia",
    ):
        assert banned not in blob, banned


def test_allergies_say_none_known_when_the_records_state_none() -> None:
    b = build_doctor_brief({"prescription_cards": [{"name": "Paracetamol", "dose": "650 mg", "form": None}]})
    assert b.allergies == [] and b.allergies_none_known is True


def test_an_empty_or_odd_report_still_gives_a_brief_and_never_fails() -> None:
    assert build_doctor_brief({}) == DoctorBrief(allergies_none_known=True)
    odd = {
        "symptoms": [None, "x"],
        "test_cards": [{"tests": [{"value": "1"}]}],
        "questions": "no",
        "record_requests": 5,
    }
    assert build_doctor_brief(odd).results == []


def test_the_patients_own_words_win_when_given() -> None:
    assert build_doctor_brief(REPORT, reason="  My knee hurts   on stairs ").reason == [
        "My knee hurts on stairs"
    ]


def test_it_is_deterministic_and_fits_one_page() -> None:
    assert build_doctor_brief(REPORT) == build_doctor_brief(REPORT)
    big = {
        "prescription_cards": [{"name": f"Med{i}", "dose": "1 mg" * 80, "form": None} for i in range(100)],
        "test_cards": [{"tests": [{"name": f"T{i}", "value": "9", "colour": "red"} for i in range(100)]}],
        "questions": {"current": [{"text": f"Q{i}" * 100, "score": i} for i in range(100)]},
        "record_requests": [{"text": t4("r" * 1000)} for _ in range(100)],
    }
    b = build_doctor_brief(big)
    assert len(b.medicines) <= 12 and len(b.results) <= 8 and len(b.questions) <= 5 and len(b.pending) <= 5
    assert len(json.dumps(b.model_dump())) < 4500


# ── the route ───────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def keys() -> KeyPair:
    return make_keypair()


def client(
    keys: KeyPair, *, enabled: bool, monkeypatch: pytest.MonkeyPatch, owner: bool = True
) -> Iterator[TestClient]:
    async def fake_results(request: Any, user: Any, database: Any, case_id: uuid.UUID, view: str) -> Any:
        assert view == "case-report"
        if not owner:
            raise case_not_found()
        return SimpleNamespace(case_report=REPORT)

    monkeypatch.setattr("app.api.doctor_brief._results", fake_results)
    settings = Settings(
        environment="test", supabase_jwt_issuer=ISSUER, doctor_brief_enabled=enabled, _env_file=None
    )
    app = create_app(settings, database=SimpleNamespace(), key_provider=StaticKeyProvider(keys))  # type: ignore[arg-type]
    with TestClient(app) as c:
        yield c


def headers(keys: KeyPair) -> dict[str, str]:
    return {"Authorization": f"Bearer {mint(keys, claims(USER))}"}


def test_the_flag_is_off_by_default() -> None:
    assert Settings(environment="test", _env_file=None).doctor_brief_enabled is False


def test_404_while_the_flag_is_off(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> None:
    for c in client(keys, enabled=False, monkeypatch=monkeypatch):
        assert c.get(f"/api/v1/cases/{CASE}/doctor-brief", headers=headers(keys)).status_code == 404


def test_the_owner_gets_the_brief_when_on(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> None:
    for c in client(keys, enabled=True, monkeypatch=monkeypatch):
        r = c.get(f"/api/v1/cases/{CASE}/doctor-brief", headers=headers(keys))
        assert r.status_code == 200, r.text
        assert r.json()["medicines"] == ["Metformin 500 mg tablet", "Amlodipine 5 mg"]
        assert r.json()["allergies_none_known"] is False


def test_someone_elses_case_is_not_found(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> None:
    for c in client(keys, enabled=True, monkeypatch=monkeypatch, owner=False):
        assert c.get(f"/api/v1/cases/{CASE}/doctor-brief", headers=headers(keys)).status_code == 404


def test_it_needs_a_signed_in_user(keys: KeyPair, monkeypatch: pytest.MonkeyPatch) -> None:
    for c in client(keys, enabled=True, monkeypatch=monkeypatch):
        assert c.get(f"/api/v1/cases/{CASE}/doctor-brief").status_code == 401
