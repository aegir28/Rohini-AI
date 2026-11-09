import pytest

from app.casemodel.voice import subject_for, to_patient_voice

OPENER = "I have all my records from my current treatment."


@pytest.mark.parametrize("rel", [None, "self"])
def test_own_case_is_untouched(rel):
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
def test_parent(text, want):
    assert to_patient_voice(text, "parent") == want


def test_unknown_relation_uses_the_patient():
    got = to_patient_voice("Should I take the tablet with my meals?", "other")
    assert got == "Should the patient take the tablet with the patient's meals?"


def test_second_opinion_opener_stays_the_callers_voice():
    got = to_patient_voice(OPENER, "spouse")
    assert got == "I have all the records from my spouse's current treatment."


def test_no_first_person_left():
    import re

    out = to_patient_voice("I have fever and my sugar is high. Can I eat rice? Tell me.", "child")
    assert not re.search(r"\b(I|me|my|mine|myself)\b", out.replace("my child", ""))


def test_second_person_lines_become_about_the_patient():
    from app.casemodel.voice import second_to_third

    assert second_to_third("Your main problems are fever, for 5 days.", "child") == (
        "Their main problems are fever, for 5 days."
    )
    assert second_to_third("2 of your 9 results need attention.", "parent") == (
        "2 of their 9 results need attention."
    )
    assert second_to_third("Your main problems are fever.", "self") == "Your main problems are fever."


def test_own_description_says_who_the_patient_is():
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
    text = build_text(inputs).pages[0].text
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
    assert "suggested to me" in build_text(own).pages[0].text


def test_chat_is_told_who_the_patient_is():
    from app.chat.service import _about

    assert "Speak to them as" in _about(None) and "you" in _about("self")
    about = _about("parent")
    assert "their parent" in about and "not the patient" in about
