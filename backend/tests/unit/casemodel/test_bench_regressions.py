"""Regressions found by Rohini Bench (ROHINI_BENCH/10_RELEASES/ROHINI_IMPROVEMENT_PLAN.md): emergency banner and lab reader.
Synthetic text only."""

import pytest

from app.casemodel.entities import CaseModel, Condition, Observation, Symptom
from app.casemodel.guard import find_red_flags, red_flag_text, team_emergency_evidence
from app.casemodel.labparse import parse_lab_text

HEAD = "Test                                        Result  Unit          Ref. range\n"
SRC = "explicit"


def _read(line: str):
    r = parse_lab_text(HEAD + line)
    return r.results, r.notes


# ── lab reader ──────────────────────────────────────────────────────────────────────────────────────────
def test_number_inside_the_test_name_is_not_the_result():
    res, _ = _read("eGFR (CKD-EPI 2021)                           29 L  mL/min/1.73m2 60-200")
    assert [(p.label, p.value, p.unit, p.ref_text) for p in res] == [("eGFR (CKD-EPI 2021)", "29", "mL/min/1.73m2", "60-200")]


def test_dipstick_grade_keeps_its_plus():
    res, _ = _read("Urine ketones                                1+ *                Negative")
    assert res[0].value == "1+" and res[0].qualitative and res[0].interpretation == "positive"


def test_label_starting_with_digits_is_read():
    res, _ = _read("25-OH vitamin D                               14 L  ng/mL         30-100")
    assert res[0].label == "25-OH vitamin D" and res[0].value == "14"


@pytest.mark.parametrize(
    "line,label,interp",
    [
        ("HIV 1/2 antibody                    Non-reactive                Non-reactive", "HIV 1/2 antibody", "negative"),
        ("Dengue NS1 antigen                       Positive *                Negative", "Dengue NS1 antigen", "positive"),
        ("Urine pregnancy test                     Positive *                Negative", "Urine pregnancy test", "positive"),
    ],
)
def test_qualitative_results_in_columns(line, label, interp):
    res, _ = _read(line)
    assert res[0].label == label and res[0].interpretation == interp and res[0].qualitative


def test_garbled_digit_is_not_silently_read():
    res, notes = _read("NT-proBNP                                  145O H  pg/mL         0-125")
    assert res == [] and any("145O" in n for n in notes)


@pytest.mark.parametrize(
    "line,value",
    [("Hb 13.2 g/dL (13.0-17.0)", "13.2"), ("CRP 18.4 mg/L  Ref: <6", "18.4"), ("Platelet Count   1.42   L   lakh/cumm   1.5-4.0", "1.42"),
     ("Haemoglobin                                 11.6 L  g/dL          13.0-17.0", "11.6")],
)
def test_existing_layouts_unchanged(line, value):
    res, _ = _read(line)
    assert res[0].value == value


# ── emergency banner ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "text",
    [
        "I have had heavy pressure in the middle of my chest",
        "sudden tearing pain going to my back",
        "Mujhe chest mein bhaari pan aur pressure hai",
        "मुझे छाती में भारीपन और दबाव है",
        "saans phool rahi hai aur honth neele",
        "my father could not lift his right arm",
    ],
)
def test_warning_signs_in_three_languages(text):
    assert red_flag_text(text)


@pytest.mark.parametrize("text", ["I keep fit", "no urine infection", "mild cough for two days", "itchy rash on arm", "knee pain when climbing stairs"])
def test_no_false_alarm_on_routine_words(text):
    assert not red_flag_text(text)


def _ent(cls, **kw):
    return cls.model_construct(source=SRC, confidence=1.0, **kw)


def test_critical_result_and_time_critical_condition_raise_the_banner():
    case = CaseModel(
        observations=[_ent(Observation, id="obs_k", name="Potassium", value="7.1", value_num=7.1, status="high", critical=True, unreadable=False, category="lab"),
                      _ent(Observation, id="obs_spo2", name="SpO2", value="84", value_num=84.0, status="no_range", critical=False, unreadable=False, category="vital")],
        conditions=[_ent(Condition, id="cond_1", name="Aortic dissection", certainty="suspected"),
                    _ent(Condition, id="cond_2", name="Lead poisoning", certainty="documented")],
        symptoms=[_ent(Symptom, id="sym_1", name="Knee pain", quote="knee pain")],
    )
    flags = find_red_flags(case)
    assert {"obs_k", "obs_spo2", "cond_1"} <= set(flags) and "cond_2" not in flags and "sym_1" not in flags


def test_team_named_emergency_condition_counts():
    report = {"conditions": [{"text": {"en": "A tear in the aorta"}, "evidence": ["sym_02"]}, {"text": {"en": "Acid reflux"}, "evidence": ["sym_03"]}]}
    assert team_emergency_evidence(report) == ["sym_02"]
