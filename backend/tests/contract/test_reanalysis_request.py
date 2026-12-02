"""The re-analysis request the frontend sends must match the backend schema, for all three modes and for an empty or
filled note. The same fixture (tests/fixtures/reanalysis-requests.json) is replayed by the frontend test
`src/__tests__/contracts/reanalysis-request.test.ts`, which builds the real request and compares it with it."""

import json
from pathlib import Path

import pytest

from app.api.orchestration import ReanalysisIn, normalise_mode
from app.core.config import Settings
from app.main import create_app

FIXTURE = json.loads((Path(__file__).parent.parent / "fixtures" / "reanalysis-requests.json").read_text())
SENT = FIXTURE["requests"]


@pytest.mark.parametrize(
    "req", SENT, ids=[f"{r['ui']['mode']}-{'note' if r['ui']['note'] else 'empty'}" for r in SENT]
)
def test_what_the_frontend_sends_is_accepted(req: dict[str, dict[str, str]]) -> None:
    parsed = ReanalysisIn.model_validate(req["body"])
    assert parsed.mode == req["ui"]["mode"]
    assert parsed.note == (req["ui"]["note"] or None)


@pytest.mark.parametrize("body", FIXTURE["tolerated"])
def test_every_reasonable_spelling_is_accepted(body: dict[str, str | None]) -> None:
    parsed = ReanalysisIn.model_validate(body)
    assert parsed.mode in ("auto", "quick", "full") and (parsed.note is None or parsed.note.strip())


def test_the_three_modes_and_their_spellings() -> None:
    assert {normalise_mode(x) for x in ("auto", "Automatic", "default", "", None)} == {"auto"}
    assert {normalise_mode(x) for x in ("quick", "QUICK", "fast")} == {"quick"}
    assert {normalise_mode(x) for x in ("full", "Complete")} == {"full"}


def test_a_nonsense_mode_or_an_unknown_field_is_still_refused() -> None:
    with pytest.raises(ValueError):
        ReanalysisIn.model_validate({"mode": "sideways"})
    with pytest.raises(ValueError):
        ReanalysisIn.model_validate({"mode": "auto", "noteText": "x"})
    with pytest.raises(ValueError):
        ReanalysisIn.model_validate({"mode": "auto", "note": "x" * 1001})


def test_the_endpoint_takes_the_case_id_in_the_path_and_the_idempotency_key_header() -> None:
    spec = create_app(Settings(environment="test", _env_file=None)).openapi()
    op = spec["paths"]["/api/v1/cases/{case_id}/reanalysis"]["post"]
    names = {p["name"]: p["in"] for p in op["parameters"]}
    assert names == {"case_id": "path", "Idempotency-Key": "header", "X-Profile-Id": "header"}
    props = spec["components"]["schemas"]["ReanalysisIn"]["properties"]
    assert set(props) == {"note", "mode"}
