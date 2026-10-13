"""The fact ledger, the consistency check, the completeness map and the review team's verified findings."""

import copy
from pathlib import Path
from typing import Any

import pytest

from app.casemodel import completeness, consistency, ledger, team
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "regressions" / "SEVO-REG-ACC-003"


@pytest.fixture(scope="module")
def built() -> tuple[dict[str, Any], Any, str]:
    case, src = case_from_input(read_input(ROOT / "input.json"))
    return build_report(case, source_text=src, lang="en"), case, src


def test_every_fact_is_a_ledger_entry_with_a_source_and_a_status(
    built: tuple[dict[str, Any], Any, str],
) -> None:
    _report, case, src = built
    led = ledger.build_ledger(case, src)
    assert set(case.by_id()) == set(led.entries)
    crp = next(e for e in led.entries.values() if e.kind == "lab" and "reactive" in e.label.lower())
    assert crp.status == "verified" and crp.quote and crp.producer == "extraction" and crp.norm_value == 18.4
    lymph = next(e for e in led.entries.values() if e.label == "Absolute Lymphocyte Count")
    assert lymph.norm_unit == "per µL" and lymph.norm_value == 2071


def test_a_quote_that_is_not_in_the_document_is_not_verified(built: tuple[dict[str, Any], Any, str]) -> None:
    _report, case, src = built
    case = copy.deepcopy(case)
    case.observations[0].quote = "Haemoglobin 99.9 g/dL (made up)"
    led = ledger.build_ledger(case, src)
    assert led.entries[case.observations[0].id].status == "unverified"


def test_an_unreadable_or_conflicting_result_is_not_a_fact(built: tuple[dict[str, Any], Any, str]) -> None:
    _report, case, src = built
    case = copy.deepcopy(case)
    case.observations[1].unreadable = True
    assert ledger.build_ledger(case, src).entries[case.observations[1].id].status == "unreadable"


def test_the_report_keeps_only_statements_that_stand_on_verified_entries(
    built: tuple[dict[str, Any], Any, str],
) -> None:
    report, case, src = built
    report = copy.deepcopy(report)
    led = ledger.build_ledger(case, src)
    for e in led.entries.values():
        if e.kind == "medicine":
            e.status = "unverified"
    fixes = ledger.enforce(report, led)
    assert any(f.code == "unverified_fact_removed" for f in fixes)


def test_a_clean_report_has_no_contradictions(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = built
    assert consistency.contradictions(report, case, ledger.build_ledger(case, src)) == []


def test_wrong_counts_and_missing_names_are_fixed_from_the_data(
    built: tuple[dict[str, Any], Any, str],
) -> None:
    report, case, src = built
    report = copy.deepcopy(report)
    led = ledger.build_ledger(case, src)
    line = next(i for i in report["in_short"] if "attention" in i["text"]["en"])
    line["text"]["en"] = "8 of your 30 results need attention: ESR."
    assert consistency.check(report, case, led)
    fixes = consistency.repair(report, case, led)
    assert any(f.code == "summary_counts_fixed" for f in fixes)
    assert line["text"]["en"] == "2 of your 26 results need attention: ESR and CRP."
    assert consistency.contradictions(report, case, led) == []


def test_more_than_three_flagged_results_say_how_many_more() -> None:
    assert consistency._names_text(["A", "B", "C", "D", "E"]) == "A, B, C and 2 more"
    assert consistency._names_text(["A", "B"]) == "A and B"
    assert consistency._names_text(["A"]) == "A"


def test_every_verified_fact_has_a_place_in_the_report(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = built
    led = ledger.build_ledger(case, src)
    items = completeness.build_map(report, case, led)
    assert items and completeness.missing(items) == []
    assert {"lab", "medicine", "symptom"} <= {i.kind for i in items}


def test_a_missing_result_is_put_back_from_the_ledger(built: tuple[dict[str, Any], Any, str]) -> None:
    full, case, src = built
    led = ledger.build_ledger(case, src)
    # a report that carries only the sections that show results, with ALT taken out of them
    report = {
        k: copy.deepcopy(full[k])
        for k in (
            "test_cards",
            "tests_short",
            "in_short",
            "symptoms",
            "prescription_cards",
            "urgent",
            "notes",
        )
    }
    report["test_cards"] = [
        {**g, "tests": [t for t in g["tests"] if t["name"] != "ALT"]} for g in report["test_cards"]
    ]
    assert [i.label for i in completeness.missing(completeness.build_map(report, case, led))] == ["ALT"]
    fixes = completeness.repair(report, case, led)
    assert [f.code for f in fixes] == ["completeness_restored"]
    assert any("ALT" in n["text"]["en"] for n in report["notes"])
    assert completeness.missing(completeness.build_map(report, case, led)) == []


def test_only_verified_team_findings_are_shown(built: tuple[dict[str, Any], Any, str]) -> None:
    report, case, src = built
    report = copy.deepcopy(report)
    led = ledger.build_ledger(case, src)
    crp = next(e for e in led.entries.values() if "reactive" in e.label.lower())
    specialists = [
        {
            "report": {
                "name": "Infectious disease",
                "status": "complete",
                "findings": [
                    {
                        "id": "a",
                        "statement": "The CRP is clearly raised, which fits an ongoing infection.",
                        "importance": "high",
                        "fact_refs": [crp.fact_id or crp.id],
                    },
                    {
                        "id": "b",
                        "statement": "A finding that cites nothing.",
                        "importance": "high",
                        "fact_refs": [],
                    },
                    {
                        "id": "c",
                        "statement": "A finding that cites a fact that is not there.",
                        "importance": "high",
                        "fact_refs": ["f999"],
                    },
                    {
                        "id": "d",
                        "statement": "The platelet count is normal.",
                        "importance": "low",
                        "fact_refs": [
                            next(e for e in led.entries.values() if e.label == "Platelet Count").id
                        ],
                    },
                ],
            }
        }
    ]
    fixes = team.merge(report, led, specialists)
    shown = report["team_findings"]
    assert [i["text"]["en"] for i in shown["default"]] == [
        "The CRP is clearly raised, which fits an ongoing infection."
    ]
    assert [i["text"]["en"] for i in shown["details"]] == ["The platelet count is normal."]
    assert any(f.code == "specialist_finding_unverified" and f.detail.startswith("2 finding") for f in fixes)


def test_a_claim_with_no_verified_ledger_id_is_dropped(built: tuple[dict[str, Any], Any, str]) -> None:
    _report, case, src = built
    led = ledger.build_ledger(case, src)
    ok = next(iter(led.entries))
    kept, dropped = team.claims_without_ledger_ids(
        [{"fact_refs": [ok]}, {"fact_refs": []}, {"fact_refs": ["nope"]}], led
    )
    assert len(kept) == 1 and dropped == 2


def test_the_ledger_survives_being_stored_and_loaded(built: tuple[dict[str, Any], Any, str]) -> None:
    _report, case, src = built
    led = ledger.build_ledger(case, src)
    again = ledger.Ledger.load(led.dump())
    assert again.counts() == led.counts() and set(again.entries) == set(led.entries)
