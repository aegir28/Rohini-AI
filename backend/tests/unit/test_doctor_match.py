"""Which nearby doctor suits a report (doctor_match.py): plain word matching, best match first, a paid listing
never above a better clinical match."""

from dataclasses import dataclass

from app.services.doctor_match import classify, fields_of, rank, wanted_from_report


@dataclass
class Row:
    label: str
    specialty: str | None
    kind: str
    featured: bool
    distance_km: float


def test_fields() -> None:
    assert fields_of("Cardiologist") == {"cardiology"}
    assert fields_of("Interventional cardiology") == {"cardiology"}
    assert "ent" not in fields_of("Heart specialist"), "'ear' inside 'heart' is not ENT"
    assert fields_of("ENT surgeon") >= {"ent"}
    assert fields_of("Paediatric cardiology") == {"pediatrics", "cardiology"}
    assert fields_of("Obstetrics & Gynaecology") == {"gynecology"}
    assert fields_of("") == set()


def test_what_the_report_asks_for() -> None:
    report = {
        "specialist": {
            "who": [
                {"who": "Cardiologist", "why": "x"},
                {"who": "A specialist in the main condition named in your records", "why": "y"},
            ]
        },
        "profile": {"types": ["heart", "long_term"]},
    }
    names, fields = wanted_from_report(report)
    assert names == ["Cardiologist"] and fields == {"cardiology"}
    assert wanted_from_report({"profile": {"types": ["pregnancy"]}}) == ([], {"gynecology"})
    assert wanted_from_report(None) == ([], set())


def test_classify() -> None:
    assert classify("Cardiology", "hospital", {"cardiology"}) == "best"
    assert classify("General Physician", "clinic", {"cardiology"}) == "general"
    assert classify(None, "doctor", {"cardiology"}) == "general"
    assert classify(None, "lab", {"cardiology"}) == "other"
    assert classify("Dermatology", "clinic", {"cardiology"}) == "other"
    assert classify("Cardiology", "clinic", set()) == "other", "nothing asked for, nothing is a best match"


def test_best_match_first_and_a_paid_listing_never_jumps_it() -> None:
    rows = [
        Row("Featured skin", "Dermatology", "hospital", True, 1.0),
        Row("GP", "General Physician", "clinic", False, 0.5),
        Row("Far heart", "Cardiology", "hospital", False, 9.0),
        Row("Near heart", "Cardiologist", "clinic", False, 3.0),
        Row("Featured heart", "Cardiology", "hospital", True, 8.0),
    ]
    ranked = [(r.label, m) for r, m in rank(rows, {"cardiology"})]
    assert ranked == [
        ("Featured heart", "best"),
        ("Near heart", "best"),
        ("Far heart", "best"),
        ("GP", "general"),
        ("Featured skin", "other"),
    ]
