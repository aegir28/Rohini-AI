"""Live validation finding: the description said "no discharge" and the real model described "a small, pale,
yellowish circular feature". The strict cross-check needs the observation to NAME a sign, which an observation is
not allowed to do, so nothing was surfaced. The soft tier notes the possible difference by appearance only: it never
says the area IS discharge and never says the person is wrong. The strict tier is unchanged."""

import pytest

from app.orchestration.image_crosscheck import Observation, crosscheck, soft_absent_in, soft_appearance_in
from tests.image_support import analysis, spec
from tests.journey_support import Case, run_case, texts

pytestmark = pytest.mark.anyio

YELLOW = "A small, pale, yellowish circular feature is visible within the dark red area."


def _obs(text: str) -> list[Observation]:
    return [Observation("f1", "IMG-001", text)]


# ── the matching rules ─────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("own", "says"),
    [
        ("There is no discharge from it.", "there is no discharge"),
        ("I have not noticed any discharge.", "there is no discharge"),
        ("It isn't leaking.", "there is no discharge"),
        ("It doesn't ooze at all.", "there is no discharge"),
        ("The wound is dry.", "the area is dry"),
        ("The area looks dry and clean.", "the area is dry"),
    ],
)
def test_the_description_says_there_is_no_discharge(own: str, says: str) -> None:
    found = crosscheck(own, _obs(YELLOW))
    assert [(f.kind, f.sign, f.says) for f in found] == [("appearance", "discharge", says)]
    assert found[0].appearance == "yellowish"


@pytest.mark.parametrize(
    ("observation", "plain"),
    [
        ("A yellow patch is visible.", "yellowish"),
        ("A greenish area appears near the edge.", "greenish"),
        ("A cloudy area is visible.", "cloudy"),
        ("A pale granular material appears at the edge.", "pale, material-like"),
        ("The area looks moist.", "moist"),
        ("A wet area is visible.", "wet"),
        ("A fluid-like area appears beside it.", "fluid-like"),
        ("A crust-like layer is visible.", "crust-like"),
    ],
)
def test_each_soft_appearance_is_named_plainly(observation: str, plain: str) -> None:
    assert soft_appearance_in(observation) == plain
    found = crosscheck("There is no discharge.", _obs(observation))
    assert [f.appearance for f in found] == [plain]


@pytest.mark.parametrize(
    "observation",
    [
        "There is no visible yellow material.",
        "No yellowish area is visible.",
        "The skin does not appear wet.",
        "A red area is visible on the skin.",
    ],
)
def test_an_observation_that_does_not_show_it_gives_no_note(observation: str) -> None:
    assert crosscheck("There is no discharge.", _obs(observation)) == []


@pytest.mark.parametrize(
    "own",
    ["It is a rash.", "I have discharge from it.", "The wound looks worse."],
)
def test_without_the_person_saying_there_is_none_there_is_no_note(own: str) -> None:
    assert [f for f in crosscheck(own, _obs(YELLOW)) if f.kind == "appearance"] == []


def test_dry_needs_a_place_to_be_about() -> None:
    assert soft_absent_in("My mouth is dry.") is None
    assert soft_absent_in("It is dry.") is not None


def test_the_strict_tier_is_unchanged_and_takes_precedence_for_the_same_sign() -> None:
    found = crosscheck("There is no discharge.", _obs("Some pus appears visible and yellowish at the edge."))
    assert [(f.kind, f.sign) for f in found] == [("contradiction", "discharge")]
    assert crosscheck("There is no discharge.", _obs("Some discharge appears visible.")) != []


def test_text_only_and_no_observation_cases_return_nothing() -> None:
    assert crosscheck("There is no discharge.", []) == []
    assert crosscheck("", _obs(YELLOW)) == []


# ── in the report ──────────────────────────────────────────────────────────────────────────────────────
def _case(own: str) -> Case:
    answer = analysis(
        "wound",
        observations=((YELLOW, "high"), ("An area of reddish discoloration is visible on the skin.", "high")),
        limitations=("The depth of the area cannot be judged from a photograph.",),
    )
    return Case(name="soft", pages=[], doc_facts=[], own_text=own, images=[spec(1, "jpeg", answer)])


async def test_the_report_carries_the_note_in_careful_words() -> None:
    _, results = await run_case(_case("I had a procedure on my leg. There is no discharge from it."))
    records = " ".join(texts(results, 2))
    assert (
        "Your description says there is no discharge, while IMG-001 appears to show a yellowish area."
        in records
    )
    assert "worth showing to a doctor" in records
    lowered = " ".join(t.lower() for n in (2, 5, 8, 9, 10) for t in texts(results, n))
    for forbidden in ("you are wrong", "is wrong", "is discharge", "is pus", "infected", "you said wrongly"):
        assert forbidden not in lowered
    # a note, not a high-priority disagreement
    assert results.journey is not None
    node = next(n for n in results.journey.nodes if n.id == "imgx_appearance_discharge")
    assert node.flag == "uncertain" and node.priority == "medium"
    assert not any(n.id.startswith("imgx_contradiction") for n in results.journey.nodes)


async def test_the_question_for_the_doctor_asks_to_look_in_person() -> None:
    _, results = await run_case(_case("I had a procedure on my leg. There is no discharge from it."))
    questions = " ".join(q.text for q in results.questions)
    assert "I wrote that there is no discharge, while IMG-001 appears to show a yellowish area." in questions
    assert "in person" in questions


async def test_the_dry_wording() -> None:
    _, results = await run_case(_case("I had a procedure on my leg. The wound is dry."))
    assert "Your description says the area is dry, while IMG-001" in " ".join(texts(results, 2))


async def test_no_note_when_the_description_does_not_say_there_is_none() -> None:
    _, results = await run_case(_case("I had a procedure on my leg and it hurts."))
    assert results.journey is not None
    assert not any(n.id.startswith("imgx_appearance") for n in results.journey.nodes)
