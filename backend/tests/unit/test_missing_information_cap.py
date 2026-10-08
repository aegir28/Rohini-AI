"""Live validation finding: 51 real perspectives each listed what they wished they had seen, and section 5 grew to
17-24 items (plus as many questions) that buried the few gaps that matter and pushed the report past its reading
target. Section 5 now shows at most MAX_MISSING_ITEMS ranked items and one closing line for the rest.
The readability limits are NOT changed by any of this."""

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration.journey import (
    MAX_MISSING_ITEMS,
    is_plural_noun_phrase,
    near_duplicate,
)
from app.orchestration.journey_models import JourneyNode
from app.orchestration.results import RunResults
from tests.image_support import analysis, spec
from tests.journey_support import Case, quiet, run_case

pytestmark = pytest.mark.anyio

NOUNS = [
    "alpha", "bravo", "cobalt", "delta", "ember", "falcon", "garnet", "harbor", "indigo", "juniper", "kestrel",
    "lagoon", "meadow", "nectar", "onyx", "pebble", "quartz", "raven", "saffron", "thistle", "umber", "velvet",
]  # fmt: skip


# The closing line is not an item; "no readable records" is the one-off notice for a case with no facts at all
# (these scripted cases have none, which is what lets the specialists' gaps stand alone).
_NOT_COUNTED = {"gap_more", "gap_records"}


def _missing(item: str, n: int) -> dict[str, object]:
    return {"id": f"mi{n}", "item": item, "why_it_matters": "It could change how the case is read."}


def _specialist(items: list[str]) -> dict[str, object]:
    body = quiet()
    body["missing_info"] = [_missing(x, i) for i, x in enumerate(items, 1)]
    return body


def _many(with_image: bool = False) -> Case:
    ids = [i for i in SpecialtyRegistry.from_file().enabled_ids() if i != "medication_safety"]
    specialists: dict[str, dict[str, object]] = {}
    for n, sid in enumerate(ids[:20]):
        specialists[sid] = _specialist([f"{NOUNS[n]} assessment letter"])
    # one topic that THREE perspectives raise (it must rank above the one-offs), and one asked in two wordings
    for sid in ids[20:23]:
        specialists[sid] = _specialist(["Sleep history log"])
    specialists[ids[23]] = _specialist(["Wound care instructions given"])
    specialists[ids[24]] = _specialist(["Instructions given for wound care"])
    images = []
    if with_image:
        images = [spec(1, "jpeg", analysis("wound", quality="insufficient", observations=()))]
    return Case(
        name="many",
        pages=[],
        doc_facts=[],
        own_text="My leg wound has been slow to heal for two weeks and I want a second opinion.",
        specialists=specialists,
        images=images,
    )


def _section5(results: RunResults) -> list[JourneyNode]:
    assert results.journey is not None
    return [n for n in results.journey.nodes if n.section == 5]


async def test_section_five_is_capped_and_the_rest_is_one_line() -> None:
    _, results = await run_case(_many())
    nodes = _section5(results)
    meaningful = [n for n in nodes if n.id not in _NOT_COUNTED and not n.id.startswith("syn_")]
    assert len(meaningful) <= MAX_MISSING_ITEMS
    more = [n for n in nodes if n.id == "gap_more"]
    assert len(more) == 1
    assert "more details are also missing from your records" in more[0].text
    assert more[0].text.count(".") <= 1  # one short line
    # 22 distinct topics were raised (20 one-offs, the sleep log, one wound-care gap): the rest are counted, not lost
    dropped = int(more[0].text.split(" ")[0])
    assert len(meaningful) + dropped >= 22


async def test_the_topic_several_perspectives_raised_ranks_above_the_one_offs() -> None:
    _, results = await run_case(_many())
    texts = [n.text for n in _section5(results)]
    assert any(t.startswith("Sleep history log") for t in texts)
    sleep = next(n for n in _section5(results) if n.text.startswith("Sleep history log"))
    assert sleep.priority == "medium"  # raised by three perspectives


async def test_the_same_thing_asked_in_two_wordings_is_one_gap() -> None:
    _, results = await run_case(_many())
    wound_care = [n for n in _section5(results) if "wound care" in n.text.lower()]
    assert len(wound_care) <= 1


async def test_the_order_is_the_same_every_time() -> None:
    _, a = await run_case(_many())
    _, b = await run_case(_many())
    assert [n.id for n in _section5(a)] == [n.id for n in _section5(b)]


async def test_an_image_quality_gap_is_always_kept() -> None:
    _, results = await run_case(_many(with_image=True))
    ids = [n.id for n in _section5(results)]
    assert "gap_image_IMG-001" in ids
    meaningful = [i for i in ids if i not in _NOT_COUNTED and not i.startswith("syn_")]
    assert len(meaningful) <= MAX_MISSING_ITEMS


async def test_the_questions_for_free_text_gaps_read_correctly() -> None:
    _, results = await run_case(_many())
    asked = [q.text for q in results.questions]
    assert not any(
        q.startswith("Has my ") and " letter " in q for q in asked
    )  # no "Has my alpha assessment letter"
    assert any("I could not find" in q and q.endswith("?") for q in asked)
    assert all(q.rstrip().endswith("?") for q in asked)


async def test_a_case_with_few_gaps_is_not_summarised() -> None:
    case = _many()
    case.specialists = {k: v for k, v in list(case.specialists.items())[:3]}
    _, results = await run_case(case)
    assert not any(n.id == "gap_more" for n in _section5(results))


@pytest.mark.parametrize(
    ("phrase", "plural"),
    [
        ("details regarding the type of procedure performed", True),
        ("pain scores or a description of pain intensity over time", True),
        ("systemic symptoms such as fever or chills", True),
        ("clinical assessment of the wound", False),
        ("procedure report", False),
        ("detailed surgical or procedural notes", True),
        ("medical and surgical history", False),
        ("a clearer image for IMG-001", False),
    ],
)
def test_plural_phrases(phrase: str, plural: bool) -> None:
    assert is_plural_noun_phrase(phrase) is plural


@pytest.mark.parametrize(
    ("a", "b", "same"),
    [
        ("Wound care instructions given", "Instructions given for wound care", True),
        ("Clinical assessment or medical evaluation of the wound", "Clinical assessment of the wound", True),
        ("Pain scores", "Pain location", False),
        ("Previous anaesthesia history", "Medical and surgical history", False),
        ("Allergy history", "Medication list", False),
    ],
)
def test_near_duplicates(a: str, b: str, same: bool) -> None:
    assert near_duplicate(a, b) is same
