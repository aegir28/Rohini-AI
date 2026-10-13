"""Medicine checks: duplicates, doses, interactions, cautions. Findings are questions, never advice."""

import pytest

from app.casemodel import medcheck, registries
from app.casemodel.entities import CaseModel, Condition, MedicationStatement


def _m(i: str, name: str, dose: str | None = None, freq: str | None = None) -> MedicationStatement:
    return MedicationStatement(id=i, name=name, dose=dose, frequency=freq, source="explicit", confidence=0.9)


def _kinds(case: CaseModel) -> set[str]:
    return {q.kind for q in medcheck.check(case)}


def test_registry_loads_and_every_source_is_known() -> None:
    assert len(registries.interactions()) >= 30
    assert registries.brand_contains()["combiflam"] == ["ibuprofen", "paracetamol"]
    for e in registries.medicines().values():
        for s in (e.get("clinical") or {}).get("src", []):
            assert s in registries.sources()


def test_brand_holding_paracetamol_plus_paracetamol_is_a_duplicate() -> None:
    qs = medcheck.check(CaseModel(medications=[_m("a", "Combiflam"), _m("b", "Dolo 650", "650 mg", "BD")]))
    assert any(q.kind == "duplicate" and "Paracetamol" in q.text for q in qs)


def test_two_nsaids_are_a_duplicate() -> None:
    assert "duplicate" in _kinds(CaseModel(medications=[_m("a", "Brufen"), _m("b", "Voveran")]))


def test_dose_above_the_usual_daily_limit_is_a_question() -> None:
    qs = medcheck.check(
        CaseModel(
            medications=[
                _m("a", "Paracetamol", "1000 mg", "QID"),
            ]
        )
    )
    assert not [q for q in qs if q.kind == "dose"]
    qs = medcheck.check(CaseModel(medications=[_m("a", "Ibuprofen", "800 mg", "QID")]))
    assert any(q.kind == "dose" for q in qs)


def test_interaction_between_two_lines() -> None:
    qs = medcheck.check(CaseModel(medications=[_m("a", "Ecosprin 75"), _m("b", "Brufen")]))
    assert any(q.kind == "interaction" and q.key.startswith("inter:") for q in qs)


def test_findings_are_questions_not_advice() -> None:
    qs = medcheck.check(
        CaseModel(
            medications=[_m("a", "Ecosprin 75"), _m("b", "Brufen"), _m("c", "Combiflam")],
            conditions=[Condition(id="c1", name="viral fever", source="explicit", confidence=0.9)],
        )
    )
    assert qs
    for q in qs:
        assert q.text.rstrip().endswith("?") or q.text.rstrip().endswith(".)")
        assert not any(w in q.text.lower() for w in ("stop taking", "you should", "do not take"))


def test_antibiotic_for_a_viral_illness_is_asked() -> None:
    case = CaseModel(
        medications=[_m("a", "Azithromycin", "500 mg", "OD")],
        conditions=[Condition(id="c1", name="viral fever", source="explicit", confidence=0.9)],
    )
    assert "antibiotic" in _kinds(case)


@pytest.mark.parametrize("name", ["Paracetamol", "Dolo 650", "Pantoprazole"])
def test_one_ordinary_medicine_raises_nothing(name: str) -> None:
    assert medcheck.check(CaseModel(medications=[_m("a", name, "40 mg", "OD")])) == []
