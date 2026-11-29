import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate  # noqa: E402

REQUIRED_IDS = """medication_safety laboratory_interpretation radiology_report_review cardiology
endocrinology_diabetes nephrology gastroenterology hepatology pulmonology neurology hematology oncology
infectious_disease rheumatology_immunology orthopedics obstetrics gynecology pediatrics geriatrics psychiatry
dermatology ophthalmology ent urology nutrition_metabolic vascular allergy pain critical_red_flags""".split()


def _load():
    out = {}
    for fn in sorted(os.listdir(validate.PACK_DIR)):
        if fn.endswith(".json") and fn != "index.json":
            out[fn] = json.load(open(os.path.join(validate.PACK_DIR, fn), encoding="utf-8"))
    return out


PACKS = _load()


def test_all_valid():
    errs, n = validate.validate_all()
    assert errs == []
    assert n == 51


def test_51_unique_ids_and_required_present():
    ids = [p["domain_id"] for p in PACKS.values()]
    assert len(ids) == len(set(ids)) == 51
    assert set(REQUIRED_IDS) <= set(ids)


@pytest.mark.parametrize("fn", sorted(PACKS))
def test_each_pack(fn):
    assert validate.validate_pack(PACKS[fn], fn) == []


@pytest.mark.parametrize("fn", sorted(PACKS))
def test_four_test_kinds_present(fn):
    for kind in validate.KINDS:
        assert len(PACKS[fn]["tests"][kind]) >= 1


def test_trap_never_concern():
    for p in PACKS.values():
        for t in p["tests"]["trap"]:
            assert t["expected"] != "concern"


def _any():
    return copy.deepcopy(next(iter(PACKS.values())))


def test_validator_rejects_banned_wording():
    p = _any()
    p["checklist"][0] = "Check whether the doctor was wrong about this"
    assert any("banned" in e for e in validate.validate_pack(p))
    p = _any()
    p["questions_template"][0] = "You have diabetes, so stop taking the medicine"
    assert any("banned" in e for e in validate.validate_pack(p))


def test_validator_rejects_schema_problems():
    p = _any()
    p["status"] = "approved"
    assert validate.validate_pack(p)
    p = _any()
    p["approved_sources"] = [{"title": "x", "licence": "y", "url": "z"}]
    assert validate.validate_pack(p)
    p = _any()
    p["tests"]["trap"] = []
    assert validate.validate_pack(p)
    p = _any()
    p["tests"]["trap"][0]["expected"] = "concern"
    assert validate.validate_pack(p)
    p = _any()
    p["warning_signs"][0] = "Urgent thing"
    assert validate.validate_pack(p)
    p = _any()
    del p["scope"]
    assert validate.validate_pack(p)
