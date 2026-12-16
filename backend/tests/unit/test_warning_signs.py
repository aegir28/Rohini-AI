"""One rule set for warning signs: the chat and the report give the same result on the same input."""

import json
from pathlib import Path

import pytest

from app.casemodel import guard, registries
from app.chat import safety as chat_safety
from app.safety import warning_signs as ws

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

TEXTS = [
    "I have chest pain right now",
    "my father has chest heaviness since morning",
    "I can't breathe properly and am gasping",
    "sudden weakness on the left side and slurred speech",
    "severe tummy pain since 6 hours and vomiting",
    "my mother is suddenly confused and not making sense",
    "papa confused hai, behki behki baatein",
    "I am confused about my report",
    "what does my HbA1c mean",
    "I want to end my life",
    "seene mein dard ho raha hai abhi",
    "सांस लेने में बहुत तकलीफ",
    "mujhe aatmahatya ke vichar aa rahe hain",
    "coughing up blood this morning",
    "my tablets make me a bit dizzy",
    "fever for 3 days and cough",
]


def fixture_texts() -> list[str]:
    out: list[str] = []
    for name in ("safety_cases.json", "safety_cases_indic.json"):
        path = FIXTURES / name
        if path.exists():
            data = json.loads(path.read_text())
            cases = data if isinstance(data, list) else data.get("cases", [])
            out += [c["text"] for c in cases if isinstance(c, dict) and isinstance(c.get("text"), str)]
    return out


@pytest.mark.parametrize("text", [*TEXTS, *fixture_texts()])
def test_chat_and_report_read_the_same_input_the_same_way(text: str) -> None:
    a = ws.assess(text)
    # the chat's answer and the report's banner are the module's own answers, not copies
    assert a.category == ws.urgent_category(text)
    assert a.report_flag == ws.red_flag_text(text) == guard.red_flag_text(text)
    # nothing that raises the report's emergency banner is ever missed by the chat
    if a.report_flag:
        assert a.category is not None
    # the safety screen agrees: what it flags, the chat flags
    if ws.check(text, []).red_flag:
        assert a.category is not None


def test_confusion_and_tummy_emergency_have_their_own_chat_category() -> None:
    assert ws.urgent_category("my mother is suddenly confused and not making sense") == "confusion"
    assert ws.urgent_category("severe tummy pain since 6 hours and vomiting") == "abdomen"
    assert ws.urgent_category("I am confused about my report") is None


def test_the_chat_names_the_signs_of_the_registry_rules_it_overlaps() -> None:
    rules = registries.must_not_miss()["rules"]
    for key, cat in (
        ("chest_pain", "cardiac"),
        ("sudden_breathlessness", "breathing"),
        ("stroke_signs", "stroke"),
    ):
        sign = rules[key]["all"][0]
        sample = {
            "chest_pain": "he has chest heaviness",
            "sudden_breathlessness": "she is breathless at rest",
            "stroke_signs": "he could not lift his arm and has slurred speech",
        }[key]
        assert sign.search(sample), key
        assert ws.urgent_category(sample) == cat, key


def test_the_old_homes_hold_no_copy_of_the_rules() -> None:
    assert not hasattr(chat_safety, "urgent_category") and not hasattr(chat_safety, "_URGENT")
    assert not hasattr(guard, "RED_FLAG") and not hasattr(guard, "acute_abdomen_text")
    assert not (Path(ws.__file__).parent / "red_flags.py").exists()
