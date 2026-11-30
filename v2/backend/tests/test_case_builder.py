import pytest

from rohini.case_builder import build_case
from rohini.schemas import Case, CaseRecord, Fact, SingleWriterViolation, SourceRef


def mk(i, kind, name, value=None, unit=None, date=None, doc="d1", ref=None, **extra):
    return Fact(id=f"f{i}", kind=kind, name=name, value=value, unit=unit, date=date, ref_range=ref, extra=extra,
                source_refs=[SourceRef(document_id=doc, page=1, exact_text=f"{name} {value}")])


def rec_with(*facts):
    r = CaseRecord(case=Case(id="c1"))
    r.write("facts", list(facts), "reader")
    return r


def test_trend_unit_normalisation_and_direction():
    r = rec_with(mk(1, "lab_value", "Creatinine", "1.0", "mg/dL", "2024-01-01"),
                 mk(2, "lab_value", "S. Creatinine", "159.1", "umol/L", "2024-06-01", doc="d2"))
    build_case(r)
    tr = [t for t in r.trends if t.measure == "creatinine"][0]
    assert tr.unit_normalised and tr.direction == "up"
    assert [p.unit for p in tr.points] == ["mg/dL", "mg/dL"] and tr.points[1].value == pytest.approx(1.8, abs=0.01)


def test_unknown_unit_not_normalised_never_guessed():
    r = rec_with(mk(1, "lab_value", "Glucose", "100", "mg/dL", "2024-01-01"),
                 mk(2, "lab_value", "Glucose", "7", "weird/unit", "2024-02-01", doc="d2"))
    rep = build_case(r)
    tr = r.trends[0]
    assert not tr.unit_normalised and tr.direction == "single" and rep.unit_conversion_failures == ["f2"]


def test_duplicates_merged_in_timeline_but_both_sources_kept():
    r = rec_with(mk(1, "lab_value", "Hemoglobin", "9.8", "g/dL", "2024-03-12", doc="d1"),
                 mk(2, "lab_value", "Hb", "98", "g/L", "2024-03-12", doc="d2"))
    rep = build_case(r)
    assert rep.duplicate_groups == [["f1", "f2"]]
    assert len(r.timeline) == 1 and r.timeline[0].fact_ids == ["f1"] and len(r.facts) == 2
    assert not [c for c in r.conflicts if c.type == "value"]


def test_value_conflict_same_day_different_values():
    r = rec_with(mk(1, "lab_value", "Potassium", "4.1", "mmol/L", "2024-03-12", doc="d1"),
                 mk(2, "lab_value", "Potassium", "6.1", "mmol/L", "2024-03-12", doc="d2"))
    build_case(r)
    assert [c.type for c in r.conflicts] == ["value"] and set(r.conflicts[0].fact_ids) == {"f1", "f2"}


def test_medicine_merge_and_dose_conflict_same_date():
    r = rec_with(mk(1, "medicine", "Metformin", "500 mg", date="2024-03-12", dose="500 mg", frequency="BD"),
                 mk(2, "medicine", "metformin", "1000 mg", date="2024-03-12", doc="d2", dose="1000 mg", frequency="BD"),
                 mk(3, "medicine", "Telmisartan", "40mg", date="2024-03-12", dose="40mg"))
    build_case(r)
    assert len(r.medicines) == 2
    m = next(x for x in r.medicines if x.normalised_name == "metformin")
    assert m.conflicts and any(c.type == "medicine" for c in r.conflicts)


def test_medicine_dose_change_over_time_is_not_a_conflict():
    r = rec_with(mk(1, "medicine", "Metformin", "500 mg", date="2024-01-12", dose="500 mg"),
                 mk(2, "medicine", "Metformin", "1000 mg", date="2024-06-12", doc="d2", dose="1000 mg"))
    build_case(r)
    assert r.conflicts == [] and r.medicines[0].dose == "1000 mg" and r.medicines[0].start_date == "2024-01-12"


def test_allergy_vs_medicine_conflict():
    r = rec_with(mk(1, "allergy", "Penicillin"), mk(2, "medicine", "Penicillin V", "250 mg", dose="250 mg"))
    build_case(r)
    assert any("allergy" in c.description for c in r.conflicts)


def test_diagnosis_conflicts():
    r = rec_with(mk(1, "diagnosis", "Type 2 diabetes mellitus"), mk(2, "diagnosis", "Type 1 diabetes mellitus", doc="d2"),
                 mk(3, "diagnosis", "Anemia"), mk(4, "diagnosis", "No anemia", doc="d2"))
    build_case(r)
    assert len([c for c in r.conflicts if c.type == "diagnosis"]) == 2


def test_date_conflict_same_result_different_dates_in_two_docs():
    r = rec_with(mk(1, "lab_value", "Creatinine", "1.8", "mg/dL", "2024-03-12", doc="d1"),
                 mk(2, "lab_value", "Creatinine", "1.8", "mg/dL", "2024-04-12", doc="d2"))
    build_case(r)
    assert any(c.type == "date" for c in r.conflicts)


def test_single_writer_rule_enforced():
    r = rec_with(mk(1, "lab_value", "Creatinine", "1.8", "mg/dL"))
    with pytest.raises(SingleWriterViolation):
        r.write("timeline", [], "reader")                 # reader cannot write case-builder sections
    with pytest.raises(SingleWriterViolation):
        r.write("facts", [mk(9, "finding", "x")], "case_builder")
    with pytest.raises(SingleWriterViolation):
        r.write("results", [], "verifier")
    with pytest.raises(SingleWriterViolation):
        r.revise("claims", "x", "composer")                # composer writes claims but only verifier revises


def test_nothing_overwritten_revision_keeps_old_version():
    r = rec_with(mk(1, "lab_value", "Creatinine", "1.8", "mg/dL"))
    new = r.revise("facts", "f1", "user", value="1.6", status="user_reported")
    assert new.version == 2 and new.supersedes_id == "f1@v1"
    assert [f.id for f in r.facts] == ["f1@v1", "f1"] and r.facts[0].value == "1.8"
    assert r.fact_by_id("f1").value == "1.6"
    with pytest.raises(ValueError):
        r.write("facts", [mk(1, "finding", "dup")], "reader")
