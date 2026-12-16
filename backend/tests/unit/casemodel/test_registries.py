"""The reviewed fact registries: medicines, lab ranges, units, red flags and case types."""

import pytest

from app.casemodel import registries as r


def test_medicine_registry_has_the_common_medicines() -> None:
    meds = r.medicines()
    assert len(meds) >= 300
    for entry in meds.values():
        assert entry["purpose"]["en"].strip() and entry["watch"]["en"].strip()
        assert entry["status"] in ("draft", "approved")


@pytest.mark.parametrize(
    ("written", "generic"),
    [
        ("Tab Dolo 650", "Paracetamol"),
        ("Crocin", "Paracetamol"),
        ("Tab. Azee 500", "Azithromycin"),
        ("Syp Dextromethorphan", "Dextromethorphan"),
        ("Povidone Iodine gargle", "Povidone-iodine"),
        ("Betadine gargle", "Povidone-iodine"),
        ("Tab Cetzine", "Cetirizine"),
    ],
)
def test_medicine_lookup(written: str, generic: str) -> None:
    found = r.medicine(written)
    assert found is not None and found["generic"] == generic


def test_dextromethorphan_does_not_loosen_phlegm() -> None:
    purpose = r.medicine("Dextromethorphan")["purpose"]["en"].lower()  # type: ignore[index]
    assert "suppress" in purpose and "does not loosen" in purpose


def test_povidone_iodine_is_an_antiseptic() -> None:
    assert "antiseptic" in r.medicine("Povidone-iodine")["purpose"]["en"].lower()  # type: ignore[index]


def test_unknown_medicine_is_not_guessed() -> None:
    assert r.medicine("Tab Zzyxqor 5") is None


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("Total Leucocyte Count (TLC)", "wbc"),
        ("Hb", "hemoglobin"),
        ("Haemoglobin", "hemoglobin"),
        ("PCV", "hematocrit"),
        ("C-Reactive Protein (CRP)", "crp"),
        ("Platelet Count", "platelet"),
        ("SGPT (ALT)", "alt"),
    ],
)
def test_lab_synonyms(written: str, key: str) -> None:
    assert r.lab_analyte(written) == key


def test_usual_range_age_and_sex() -> None:
    assert r.usual_range("hemoglobin", 40, "male")[:2] == (13.0, 17.0)  # type: ignore[index]
    assert r.usual_range("hemoglobin", 40, "female")[:2] == (12.0, 15.5)  # type: ignore[index]
    assert r.usual_range("hemoglobin", 40, None)[:2] == (12.0, 17.0)  # type: ignore[index]  # widest, never the wrong sex
    assert r.usual_range("hemoglobin", 3, "male")[:2] == (11.0, 14.0)  # type: ignore[index]
    assert r.usual_range("glucose_fasting", 40, None) is not None
    assert r.usual_range("psa", 5, None) is None  # a child with no band: no adult range


def test_unit_conversion_by_code() -> None:
    assert r.convert("glucose_fasting", 5.5, "mmol/L") == pytest.approx(99.09, abs=0.1)
    assert r.convert("hemoglobin", 130, "g/L") == pytest.approx(13.0)
    assert r.convert("hemoglobin", 13, "gm/dl") == 13
    assert r.convert("hemoglobin", 13, "furlongs") is None


def test_urgent_signs_match_the_case_type() -> None:
    fever = " ".join(r.urgent_signs(["infection"])).lower()
    assert "fever" in fever and "chest pain" not in fever
    assert "chest pain" in " ".join(r.urgent_signs(["heart"])).lower()
    assert r.urgent_signs(["unknown_type"])


def test_an_ecg_is_not_a_gap_in_a_fever_case() -> None:
    assert not r.gap_is_relevant(["infection"], "An ECG was not done")
    assert r.gap_is_relevant(["heart"], "An ECG was not done")
    assert r.gap_is_relevant(["infection"], "A repeat blood count")


def test_the_review_area_lists_every_registry_item_with_its_status() -> None:
    items = r.review_items()
    assert set(items) == {
        "medicines",
        "lab_ranges",
        "red_flags",
        "case_types",
        "specialist_packs",
        "must_not_miss",
    }
    assert len(items["medicines"]) >= 300 and len(items["lab_ranges"]) >= 60
    for rows in items.values():
        for row in rows:
            assert row["status"] in ("draft", "approved") and row["key"] and row["name"]
