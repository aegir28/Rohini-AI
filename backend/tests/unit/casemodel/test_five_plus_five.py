"""SEVO-REG-Q55: every case, even a sparse one, gets exactly five questions for each doctor (a global rule)."""

from pathlib import Path

import pytest

from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"
CASES = sorted(p.parent.name for p in ROOT.glob("*/input.json"))


@pytest.mark.parametrize("case_id", CASES)
def test_five_questions_for_each_doctor(case_id: str) -> None:
    case, src = case_from_input(read_input(ROOT / case_id / "input.json"))
    q = build_report(case, source_text=src)["questions"]
    assert len(q["current"]) == 5 and len(q["second"]) == 5
    texts = [x["text"] for x in q["current"] + q["second"]]
    assert len(set(texts)) == 10, "no question is repeated across the two lists"
