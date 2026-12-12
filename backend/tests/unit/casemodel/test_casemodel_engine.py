"""Case-model engine: rules R01-R12 on the synthetic cases, the builder's honesty rules, charts and questions."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.casemodel.entities import UNREADABLE, CaseModel
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.i18n import LANGS, T, say
from app.casemodel.questions import SECOND_OPINION_OPENER, build_questions
from app.casemodel.report import build_report
from app.casemodel.viz import MAX_VISUALS, select_visuals

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"
CASES = sorted(p for p in ROOT.glob("SEVO-*") if (p / "expected.json").exists())


def _load(path: Path) -> tuple[CaseModel, str, dict[str, Any]]:
    case, src = case_from_input(read_input(path / "input.json"))
    return case, src, json.loads((path / "expected.json").read_text(encoding="utf-8"))


def test_twenty_cases_exist() -> None:
    assert len(CASES) == 20
    assert any(p.name == "SEVO-SYN-ACC-001" for p in CASES)


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.name)
def test_every_planted_error_is_caught_and_nothing_else_fires(path: Path) -> None:
    case, _src, exp = _load(path)
    fired = {d.rule_id for d in case.discrepancies} | {g.rule_id for g in case.gaps}
    assert {m["rule"] for m in exp["must_fire"]} <= fired
    assert fired <= set(exp["may_fire"])


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.name)
def test_every_entity_has_provenance(path: Path) -> None:
    case, _src, _exp = _load(path)
    for e in case.entities():
        assert e.source in ("explicit", "derived", "ai_observed", "user_reported")
        assert 0 <= e.confidence <= 1
        if e.source in ("explicit", "user_reported") and e.kind != "Document":
            assert e.doc_id and e.quote, e.id


def test_fixture_rules_and_unclassifiable_glucose() -> None:
    case, _src, _ = _load(ROOT / "SEVO-SYN-ACC-001")
    fired = {d.rule_id for d in case.discrepancies}
    assert {"R01", "R02", "R03"} <= fired
    glucose = next(o for o in case.observations if o.name == "Glucose")
    # 98 mg/dL with no fasting/random label is normal either way (below the fasting limit); only values between
    # 100 and 199 mg/dL stay unjudged without that label
    assert glucose.status == "normal"
    dia, _src, _ = _load(ROOT / "SEVO-SYN-DIA-005")
    assert any(
        o.name == "Glucose" and o.value == "142" and o.status == "not_classifiable" for o in dia.observations
    )
    assert all(o.status == "normal" for o in case.observations if o.name != "Glucose")


def test_ai_observation_is_never_a_fact() -> None:
    case, _src, _ = _load(ROOT / "SEVO-SYN-ACC-001")
    images = [i for i in case.imaging if i.is_image]
    assert images and all(i.source == "ai_observed" and not i.is_fact for i in images)
    assert all(c.answer for i in images for c in i.checklist)  # every item answered or "cannot determine"


def test_unreadable_medicine_name_is_kept_as_is() -> None:
    from app.casemodel.build import FactIn, SourceDoc, build_case

    doc = SourceDoc("rx", "prescription", ["Prescription\nxxxxx 1 tab daily"])
    fact = FactIn("m1", "rx", 1, "xxxxx 1 tab daily", "medication", "UNREADABLE", confidence=0.2)
    case = build_case("c", [doc], [fact])
    assert case.medications[0].name == UNREADABLE
    assert case.medications[0].read_confidence == 0.0


def test_trend_needs_three_points_and_at_most_six_visuals() -> None:
    two, _s, _ = _load(ROOT / "SEVO-SYN-CAR-003")
    assert not [v for v in select_visuals(two) if v.type == "trend_line"]
    three, _s, _ = _load(ROOT / "SEVO-SYN-KID-013")
    trends = [v for v in select_visuals(three) if v.type == "trend_line"]
    assert trends and all(len(v.series[0].entity_ids) >= 3 for v in trends)
    for p in CASES:
        specs = select_visuals(_load(p)[0])
        assert len(specs) <= MAX_VISUALS
        assert all(v.alt_text and "pie" not in v.type for v in specs)


def test_questions_are_scored_capped_and_not_accusatory() -> None:
    case, _src, _ = _load(ROOT / "SEVO-SYN-ACC-001")
    qs = build_questions(case)
    for aud in ("current_doctor", "second_opinion_doctor"):
        mine = [q for q in qs if q.audience == aud]
        assert 1 <= len(mine) <= 5
        assert [q.score for q in mine] == sorted((q.score for q in mine), reverse=True)
    low = " ".join(q.text.lower() for q in qs)
    assert "you made a mistake" not in low and "wrong" not in low
    assert SECOND_OPINION_OPENER.startswith("I have all my records from my current treatment")


def test_report_second_opinion_opener_and_sections() -> None:
    case, src, _ = _load(ROOT / "SEVO-SYN-ACC-001")
    report = build_report(case, source_text=src)
    assert report["schema_version"] == "case_report.v3"
    assert report["questions"]["second_opener"].startswith("I have all my records from my current treatment")
    assert report["section_order"][0] == "understanding"
    assert report["section_order"][-1] == "disclaimer"
    assert report["banner"].startswith("Prepared with Rohini AI")
    assert "pack_note" in report and report["guard"]["status"] in ("passed", "passed_with_removals")


def test_i18n_has_four_registers_and_matching_placeholders() -> None:
    import re

    for key, tpl in T.items():
        assert set(tpl) == set(LANGS), key
        names = {
            k: {x.lower() for x in re.findall(r"{(\w+)}", str(v))} for k, v in tpl.items()
        }  # {Doc} is {doc} capitalised
        assert len({frozenset(v) for v in names.values()}) == 1, key
    out = say("R03", "x", a="3", b="2")
    assert "3" in out["hi"] and "2" in out["hinglish"]
