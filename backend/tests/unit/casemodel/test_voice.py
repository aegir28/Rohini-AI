from typing import Any

import pytest

from app.casemodel.voice import subject_for, to_patient_voice

OPENER = "I have all my records from my current treatment."


@pytest.mark.parametrize("rel", [None, "self"])
def test_own_case_is_untouched(rel: Any) -> None:
    t = "Which medicines should I take now, and for how long?"
    assert to_patient_voice(t, rel) == t
    assert subject_for(rel) is None


@pytest.mark.parametrize(
    ("text", "want"),
    [
        (
            "Which medicines should I take now, and for how long?",
            "Which medicines should my parent take now, and for how long?",
        ),
        (
            "I have had no follow-up X-ray since my fracture on 3 May. Do I need one?",
            "My parent has had no follow-up X-ray since my parent's fracture on 3 May. Does my parent need one?",
        ),
        (
            "I was advised a CT scan. When will I get the result, and what do I do meanwhile?",
            "My parent was advised a CT scan. When will my parent get the result, and what does my parent do meanwhile?",
        ),
        ("Please tell me what my results mean.", "Please tell my parent what my parent's results mean."),
        ("I also take aspirin. Is that safe?", "My parent also takes aspirin. Is that safe?"),
        ("I'm worried and I've had a fever.", "My parent is worried and my parent has had a fever."),
    ],
)
def test_parent(text: Any, want: Any) -> None:
    assert to_patient_voice(text, "parent") == want


def test_unknown_relation_uses_the_patient() -> None:
    got = to_patient_voice("Should I take the tablet with my meals?", "other")
    assert got == "Should the patient take the tablet with the patient's meals?"


def test_second_opinion_opener_stays_the_callers_voice() -> None:
    got = to_patient_voice(OPENER, "spouse")
    assert got == "I have all the records from my spouse's current treatment."


def test_no_first_person_left() -> None:
    import re

    out = to_patient_voice("I have fever and my sugar is high. Can I eat rice? Tell me.", "child")
    assert not re.search(r"\b(I|me|my|mine|myself)\b", out.replace("my child", ""))


def test_second_person_lines_become_about_the_patient() -> None:
    from app.casemodel.voice import second_to_third

    assert second_to_third("Your main problems are fever, for 5 days.", "child") == (
        "Their main problems are fever, for 5 days."
    )
    assert second_to_third("2 of your 9 results need attention.", "parent") == (
        "2 of their 9 results need attention."
    )
    assert second_to_third("Your main problems are fever.", "self") == "Your main problems are fever."


def test_own_description_says_who_the_patient_is() -> None:
    import uuid

    from app.orchestration.own_description import build_text
    from app.orchestration.store import CaseInputs

    inputs = CaseInputs(
        uuid.uuid4(),
        uuid.uuid4(),
        "He has had fever for three days and is very weak.",
        "Antibiotics",
        None,
        70,
        "M",
        [],
        person_relation="parent",
    )
    built = build_text(inputs)
    assert built is not None
    text = built.pages[0].text
    assert "describing my parent" in text and "suggested for my parent" in text
    assert "suggested to me" not in text
    own = CaseInputs(
        uuid.uuid4(),
        uuid.uuid4(),
        "I have had fever for three days and feel weak.",
        "Antibiotics",
        None,
        30,
        "F",
        [],
    )
    own_text = build_text(own)
    assert own_text is not None
    assert "suggested to me" in own_text.pages[0].text


def test_chat_is_told_who_the_patient_is() -> None:
    from app.chat.service import _about

    assert "Speak to them as" in _about(None) and "you" in _about("self")
    about = _about("other")
    assert "the patient" in about and "not the patient" in about
    # the relation never reaches the prompt, whatever it is
    assert "parent" not in _about("parent") and "spouse" not in _about("spouse")


def test_hindi_and_hinglish_short_lines_speak_about_the_patient() -> None:
    from app.casemodel.voice import second_to_third_hi

    assert second_to_third_hi("आपकी मुख्य परेशानियाँ: बुखार, 5 दिन से।", "parent", "hi") == (
        "उनकी मुख्य परेशानियाँ: बुखार, 5 दिन से।"
    )
    assert second_to_third_hi("आपके 9 में से 2 नतीजों पर ध्यान चाहिए", "child", "hi") == (
        "उनके 9 में से 2 नतीजों पर ध्यान चाहिए"
    )
    assert second_to_third_hi("Aapki parchi mein 3 dawaiyan hain.", "spouse", "hinglish") == (
        "Unki parchi mein 3 dawaiyan hain."
    )
    assert second_to_third_hi("Sabse pehle apne doctor se milein.", "parent", "hinglish") == (
        "Sabse pehle unke doctor se milein."
    )
    assert second_to_third_hi("आपकी पर्ची", "self", "hi") == "आपकी पर्ची"
    # a longer word that merely starts with the pronoun is not touched
    assert second_to_third_hi("आपातकाल", "parent", "hi") == "आपातकाल"


def test_translator_is_told_who_the_patient_is() -> None:
    from app.casemodel.voice import translation_hint

    assert translation_hint("self") is None and translation_hint(None) is None
    hint = translation_hint("other")
    assert hint is not None
    assert "the patient" in hint and "not the patient" in hint and "parent" not in hint


import re as _re  # noqa: E402

_REG = __import__("pathlib").Path(__file__).resolve().parents[4] / "evals" / "regressions"


def _shown_texts(report: dict[str, Any]) -> list[tuple[str, bool]]:
    """(text, addressed_to_the_doctor): short lines speak about the patient; questions speak to a doctor."""
    out = []
    for key in ("in_short", "next_steps_short"):
        for item in report.get(key) or []:
            t = item["text"]
            # a Hindi/Hinglish slot flagged translated=False still holds English: the translator fills it later
            # from the (already converted) English line
            keep = ("en", "simple") if t.get("translated") is False else ("en", "simple", "hi", "hinglish")
            out += [(v, False) for k, v in t.items() if k in keep]
    q = report["questions"]
    out += [(x["text"], True) for k in ("current", "second") for x in q[k]] + [(q["second_opener"], True)]
    return out


def test_every_regression_case_for_a_family_member_has_no_you_or_i_left() -> None:
    from datetime import date

    from app.casemodel import regress
    from app.casemodel.fixture import case_from_input, read_input
    from app.casemodel.report import build_report

    checked = 0
    for d in sorted(_REG.iterdir()):
        if not (d / "regression.yaml").is_file():
            continue
        spec = regress.load(d)
        case, src = case_from_input(read_input((d / spec.get("input", "input.json")).resolve()))
        report = build_report(case, source_text=src, lang="en", today=date(2026, 10, 13), relation="parent")
        for text, to_doctor in _shown_texts(report):
            if text.startswith("I have all the records from my parent"):
                continue  # the caregiver's own sentence
            bare = text.replace("my parent's", "").replace("my parent", "")
            banned = r"\b(I|me|my|mine)\b" if to_doctor else r"\b(you|your|yours|I|me|my|mine)\b"
            assert not _re.search(banned, bare), (d.name, text)
            assert not _re.search(r"आप|\baap|\bapne|\bapni", text, _re.I), (d.name, text)
        checked += 1
    assert checked >= 3
