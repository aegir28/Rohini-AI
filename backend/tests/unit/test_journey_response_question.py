"""The journey's "I took these and I am still not better, why?" question: only when the medicines are named and the
person's symptom states how long it has lasted."""

from app.orchestration.journey_questions import Brief, _response_question
from app.orchestration.journey_support import MedCard


def card(name: str, n: int = 1) -> MedCard:
    return MedCard(
        id=f"med_{n}",
        name=name,
        phrase=name,
        source="records",
        evidence=[f"e{n}"],
        missing=[],
        absent_tests=[],
        reason=None,
        dose=None,
        freq=None,
        fact="",
        conflict=False,
    )


def brief(**over: object) -> Brief:
    base: dict[str, object] = {
        "cards": [card("Amlodipine"), card("Aspirin", 2)],
        "symptoms": ["chest tightness on climbing stairs"],
        "symptom_when": "Since January",
        "not_improving": True,
        "links": {"symptoms": ["sym_1"]},
    }
    return Brief(**(base | over))  # type: ignore[arg-type]


def test_asks_why_it_is_not_improving_for_each_doctor_with_the_case_own_words() -> None:
    got = _response_question(brief())
    assert got is not None
    treating, second, links = got
    assert treating == (
        "Since January, I have had chest tightness on climbing stairs, and I have taken Amlodipine and Aspirin. "
        "Why is it still not improving, and what should change?"
    )
    assert (
        second.startswith("Since January, the patient has had chest tightness")
        and "despite Amlodipine and Aspirin" in second
    )
    assert "I " not in second.replace("In ", "")  # the second doctor reads about the patient, not "I"
    assert links == ["sym_1", "med_1", "med_2"]


def test_a_stated_duration_is_required() -> None:
    assert _response_question(brief(symptom_when=None)) is None
    assert _response_question(brief(symptom_when="about two weeks ago")) is None  # not a duration phrase
    assert _response_question(brief(symptom_when="for the past 3 months")) is not None


def test_named_medicines_and_a_symptom_are_required() -> None:
    assert _response_question(brief(cards=[])) is None
    assert _response_question(brief(symptoms=[])) is None


def test_not_improving_is_asked_only_when_the_person_said_so() -> None:
    assert _response_question(brief(not_improving=False)) is None
