"""Dashboard data: summary cards, the seven short points, chart choice, and the language the person chose."""

from pathlib import Path

import pytest

from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report
from app.casemodel.translate import collect, faithful, translate_report
from app.casemodel.viz import select_visuals

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"
pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def build(case_id: str = "SEVO-SYN-ACC-001", lang: str = "en") -> dict:  # type: ignore[type-arg]
    case, src = case_from_input(read_input(ROOT / case_id / "input.json"))
    return build_report(case, source_text=src, lang=lang)


def test_the_fixture_shows_every_required_finding_in_at_most_seven_short_points() -> None:
    bullets = [b["text"]["simple"] for b in build()["bullets"]]
    assert 5 <= len(bullets) <= 7
    joined = " ".join(bullets).lower()
    for needle in (
        "dated before the injury",  # X-ray dated before the accident
        "same person",  # name mismatch
        "3 views",  # 3 vs 2 views
        "2",
        "no prescription",  # missing prescription
        "no second x-ray",  # no follow-up X-ray
        "10 of 10 are in the normal range",  # normal blood values (glucose 98 is normal fasting or not)
        "displaced, angulated fracture",  # the X-ray report's main finding leads
    ):
        assert needle in joined, needle
    assert all(len(b.split()) <= 18 for b in bullets), "one short line each"
    assert "glucose cannot be judged" not in joined


def test_the_top_cards_are_main_problem_status_items_and_tests() -> None:
    cards = {c["id"]: c for c in build()["cards"]}
    assert set(cards) == {"problem", "status", "discuss", "tests"}
    assert "fracture" in cards["problem"]["value"]
    assert cards["status"]["tone"] == "attention"
    assert int(cards["discuss"]["value"]) >= 5  # suggestions are things to ask about
    assert int(cards["tests"]["value"]) == 0  # no test in the records was ordered and is missing
    assert all(c["entity_ids"] for c in cards.values() if c["id"] != "tests")


def test_every_chart_point_carries_entity_ids_for_cross_filtering() -> None:
    for v in build()["visuals"]:
        data = v["data"]
        if v["type"] == "range_bullets":
            assert all(r["id"] for r in data["rows"])
        if v["type"] in ("bar_compare", "donut"):
            for part in data.get("bars", []) + data.get("parts", []):
                assert part["entity_ids"]


def test_charts_are_chosen_from_the_shape_of_the_data() -> None:
    types = {v["type"] for v in build()["visuals"]}
    assert "bar_compare" in types  # the 3 vs 2 views are compared as two bars
    kidney, _ = case_from_input(read_input(ROOT / "SEVO-SYN-KID-013" / "input.json"))
    assert "trend_line" in {v.type for v in select_visuals(kidney)}  # three dated creatinine results
    two, _ = case_from_input(read_input(ROOT / "SEVO-SYN-CAR-003" / "input.json"))
    assert "trend_line" not in {v.type for v in select_visuals(two)}  # two points are not a trend


def test_a_donut_is_only_used_for_parts_of_a_whole_with_more_than_one_part() -> None:
    for p in sorted(ROOT.glob("SEVO-*")):
        case, _ = case_from_input(read_input(p / "input.json"))
        for v in select_visuals(case):
            if v.type == "donut":
                assert len(v.data["parts"]) >= 2 and v.data["total"] >= 4
                assert abs(sum(x["pct"] for x in v.data["parts"]) - 100) < 0.5
        assert len(select_visuals(case)) <= 6


def test_the_chosen_language_is_carried_and_defaults_to_english() -> None:
    assert build(lang="hi")["lang"] == "hi"
    assert build(lang="hinglish")["lang"] == "hinglish"
    assert build(lang="fr")["lang"] == "en"
    r = build(lang="hi")
    assert r["bullets"][0]["text"]["hi"] != r["bullets"][0]["text"]["simple"]


def test_translation_keeps_numbers_and_rejects_changes() -> None:
    assert faithful("The report lists 3 views.", "रिपोर्ट में 3 व्यू हैं।")
    assert not faithful("The report lists 3 views.", "रिपोर्ट में 4 व्यू हैं।")
    assert not faithful("Take a look.", "")
    assert not faithful("A short line.", "x" * 500)


async def test_translation_fills_only_what_is_english_and_falls_back_when_it_fails() -> None:
    report = build(lang="hi")
    slots = collect(report, "hi")
    assert slots, "questions and pack text are still English"

    async def good(batch: dict[str, str], lang: str) -> dict[str, str]:
        return {i: f"[{lang}] {t}" for i, t in batch.items()}

    counts = await translate_report(report, "hi", good)
    assert counts["kept"] == counts["items"] > 0
    assert report["questions"]["current"][0]["i18n"]["hi"].startswith("[hi]")
    assert report["visuals"][0]["i18n"]["hi"]["title"].startswith("[hi]")

    other = build(lang="hi")

    async def bad_numbers(batch: dict[str, str], lang: str) -> dict[str, str]:
        return {i: t + " 999" for i, t in batch.items()}

    counts = await translate_report(other, "hi", bad_numbers)
    assert counts["kept"] == 0 and counts["rejected"] == counts["items"]
    assert other["questions"]["current"][0]["i18n"] == {}  # English stays

    third = build(lang="hi")

    async def boom(batch: dict[str, str], lang: str) -> dict[str, str]:
        raise RuntimeError("provider down")

    counts = await translate_report(third, "hi", boom)
    assert counts["failed_batches"] >= 1 and counts["kept"] == 0


async def test_english_reports_make_no_translation_call() -> None:
    async def never(batch: dict[str, str], lang: str) -> dict[str, str]:
        raise AssertionError("must not be called")

    assert (await translate_report(build(), "en", never))["items"] == 0
