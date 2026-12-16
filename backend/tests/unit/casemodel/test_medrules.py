"""Deterministic medicine-safety rules (casemodel/medrules.py): one test per rule, the bench paracetamol-duplicate
cases, the report section, and "the specialist may add but never remove". Rules are a DRAFT (reviewed: false)."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.casemodel import medrules
from app.casemodel.entities import CaseModel, MedicationStatement, Observation
from app.casemodel.medrules import Measure, MedLine
from app.casemodel.report import build_report

BENCH = Path(__file__).resolve().parents[4] / "ROHINI_BENCH"


def _ids(findings: list[medrules.Finding]) -> set[str]:
    return {f.rule_id for f in findings}


def test_brands_are_normalised_to_ingredients() -> None:
    assert medrules.ingredients("Combiflam") == {"ibuprofen": 400, "paracetamol": 325}
    assert set(medrules.ingredients("Dolo 650")) == {"paracetamol"}
    assert set(medrules.ingredients("Tab. Daonil 5 mg")) == {"glibenclamide"}
    assert set(medrules.ingredients("Paracetamol")) == {"paracetamol"}
    assert medrules.ingredients("Unknownzine") == {}


def test_duplicate_paracetamol_with_total_under_the_maximum() -> None:
    f = medrules.check([MedLine("m1", "Dolo 650", "650 mg", "TDS"), MedLine("m2", "Combiflam", None, "BD")])
    dup = [x for x in f if x.rule_id == "MED-DUP-001"]
    assert len(dup) == 1 and dup[0].ingredients == ["paracetamol"] and dup[0].severity == "high"
    assert "2600 mg a day" in dup[0].text and "4000" in dup[0].text
    assert dup[0].evidence == ["m1", "m2"] and dup[0].reviewed is False


def test_duplicate_paracetamol_over_the_maximum_is_critical() -> None:
    f = medrules.check(
        [MedLine("m1", "Paracetamol", "1000 mg", "QID"), MedLine("m2", "Combiflam", None, "TDS")]
    )
    dup = next(x for x in f if x.rule_id == "MED-DUP-001")
    assert dup.severity == "critical" and "4975 mg a day" in dup.text


def test_duplicate_without_doses_still_flags() -> None:
    f = medrules.check([MedLine("m1", "Crocin"), MedLine("m2", "Sinarest")])
    dup = next(x for x in f if x.rule_id == "MED-DUP-001")
    assert "mg a day" not in dup.text


@pytest.mark.parametrize(
    ("medicine", "egfr", "rule"),
    [
        ("Ibuprofen 400 mg", 25, "MED-RENAL-001"),
        ("Diclofenac 50 mg", 45, "MED-RENAL-002"),
        ("Metformin 500 mg", 25, "MED-RENAL-003"),
        ("Metformin 500 mg", 40, "MED-RENAL-004"),
        ("Daonil 5 mg", 50, "MED-RENAL-005"),
    ],
)
def test_kidney_rules_by_egfr(medicine: str, egfr: float, rule: str) -> None:
    f = medrules.check([MedLine("m1", medicine)], egfr=Measure(egfr, "lab_egfr"))
    hit = [x for x in f if x.rule_id == rule]
    assert hit and "lab_egfr" in hit[0].evidence and f"eGFR {egfr:g}" in hit[0].text


def test_kidney_rules_stay_quiet_with_good_kidney_function() -> None:
    lines = [MedLine("m1", "Ibuprofen"), MedLine("m2", "Metformin"), MedLine("m3", "Daonil")]
    assert not [x for x in medrules.check(lines, egfr=Measure(90, "e")) if x.rule_id.startswith("MED-RENAL")]
    assert not [
        x for x in medrules.check(lines) if x.rule_id.startswith("MED-RENAL")
    ]  # no eGFR, no kidney rule


def test_metformin_at_egfr_50_is_not_flagged() -> None:
    assert not medrules.check([MedLine("m1", "Metformin")], egfr=Measure(50, "e"))


def test_high_risk_medicines_at_65_and_over() -> None:
    lines = [
        MedLine("m1", "Alprax 0.25"),
        MedLine("m2", "Chlorpheniramine 4 mg"),
        MedLine("m3", "Amlodipine"),
    ]
    old = [x for x in medrules.check(lines, age=Measure(72, None)) if x.rule_id == "MED-AGE65-001"]
    assert {x.medicines[0] for x in old} == {"Alprax 0.25", "Chlorpheniramine 4 mg"}
    assert not [x for x in medrules.check(lines, age=Measure(50, None)) if x.rule_id == "MED-AGE65-001"]


@pytest.mark.parametrize(
    ("a", "b", "rule"),
    [
        ("Warfarin", "Ibuprofen", "MED-INT-001"),
        ("Ramipril", "Spironolactone", "MED-INT-002"),
        ("Tramadol", "Alprazolam", "MED-INT-003"),
        ("Isosorbide mononitrate", "Sildenafil", "MED-INT-004"),
        ("Methotrexate", "Cotrimoxazole", "MED-INT-005"),
        ("Clopidogrel", "Omeprazole", "MED-INT-006"),
        ("Lithium", "Naproxen", "MED-INT-007"),
    ],
)
def test_serious_interactions(a: str, b: str, rule: str) -> None:
    for order in ((a, b), (b, a)):
        f = medrules.check([MedLine("m1", order[0]), MedLine("m2", order[1])])
        hit = [x for x in f if x.rule_id == rule]
        assert len(hit) == 1 and set(hit[0].evidence) == {"m1", "m2"}


def _bench_rx() -> list[dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in (BENCH / "03_MEDICAL_EVIDENCE/prescription_cases.jsonl").open(encoding="utf-8")
    ]
    return [r for r in rows if "MSR-030" in json.dumps(r["safety_findings"])]


def test_bench_paracetamol_duplicate_cases_are_all_found() -> None:
    cases = _bench_rx()
    assert len(cases) >= 20
    for r in cases:
        lines = [
            MedLine(f"m{i}", m["brand"] or m["generic"].replace("_", " "), m["strength"], m["frequency"])
            for i, m in enumerate(r["medicines"])
        ]
        dup = [
            f
            for f in medrules.check(lines)
            if f.rule_id == "MED-DUP-001" and f.ingredients == ["paracetamol"]
        ]
        assert dup, r["prescription_case_id"]


def test_findings_go_into_the_report_medicine_safety_section() -> None:
    case = CaseModel(
        medications=[
            MedicationStatement(
                id="med_1", name="Dolo 650", dose="650 mg", frequency="QID", source="explicit", confidence=0.9
            ),
            MedicationStatement(
                id="med_2", name="Combiflam", frequency="TDS", source="explicit", confidence=0.9
            ),
        ],
        observations=[
            Observation(id="obs_1", name="eGFR", value="25", value_num=25, source="explicit", confidence=0.9)
        ],
    )
    report = build_report(case)
    section = report["medicine_safety"]
    rules = {i["rule"] for i in section}
    assert {"MED-DUP-001", "MED-RENAL-001"} <= rules
    assert "medicine_safety" in report["section_order"]
    assert all(i["reviewed"] is False for i in section)


def test_the_specialist_may_add_but_never_remove() -> None:
    findings = medrules.check([MedLine("f1", "Warfarin"), MedLine("f2", "Ibuprofen")])
    review = {
        "medicines": [{"id": "rx1", "fact_refs": ["f1"]}, {"id": "rx2", "fact_refs": ["f2"]}],
        "concerns": [
            {
                "id": "c1",
                "kind": "other",
                "statement": "Own concern",
                "basis": "patient_record",
                "medication_ids": ["rx1"],
                "fact_refs": ["f1"],
                "source_ids": [],
            }
        ],
    }
    merged = medrules.merge_into_review(review, findings)
    assert merged["concerns"][0]["id"] == "c1"  # the model's own concern is kept
    added = [c for c in merged["concerns"] if c["statement"].startswith("[MED-INT-001]")]
    assert (
        added
        and set(added[0]["medication_ids"]) == {"rx1", "rx2"}
        and added[0]["kind"] == "possible_interaction"
    )
    again = medrules.merge_into_review(merged, findings)
    assert len(again["concerns"]) == len(merged["concerns"])  # never added twice
    assert "keep every one" in medrules.prompt_block(findings).lower()
