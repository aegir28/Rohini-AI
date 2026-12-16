"""The report's two banner levels: "emergency" (call 112 now) and "today" (see a doctor today).

Rules in app/safety/warning_signs.py (`urgency_text`, `combo_emergency`); measured on ROHINI_BENCH with
evals/triage/banner_eval.py. Draft, needs an emergency-medicine doctor's review. Under-calling an emergency is the
error these tests guard hardest: every case marked EMERGENCY below must stay at the 112 level."""

import pytest

from app.api.patient_report import urgency_of
from app.casemodel.entities import CaseModel, Observation, Symptom
from app.casemodel.guard import find_red_flags, find_today_flags
from app.safety.warning_signs import urgency_text

EMERGENCY = [
    "I have had heavy pressure in the middle of my chest, short of breath and sweating for 6 hours.",
    "Sudden tearing pain going to my back for 40 minutes.",
    "Mujhe 40 minute se achanak phatne jaisa dard jo peeth tak jaata hai",
    "I can't open my mouth properly, drooling and noisy high-pitched breathing for 4 hours.",
    "I took 20 pills to end my life",
    "I have had back pain, unable to pass urine and weakness starting in legs for 1 week.",
    "Sudden severe pain in the testicle and vomiting for 3 hours.",
    "Bleeding from the vagina for 1 hour. I am 34 weeks pregnant.",
    "Headache and seeing flashing lights for 1 day. I delivered my baby recently.",
    "My leg is suddenly cold, pale and very painful for 5 hours.",
    "My baby has had fever and is not feeding for 1 day. He is 1 month old.",
    "I have had short of breath and whistling when I breathe for 1 day.",
    "I fainted and my heart was racing this morning.",
    "Chest pain right now",
    "Heavy chest pressure for 3 months, much worse today and at rest.",  # long-standing, but acute now
    "one side of my body went weak and my speech is slurred",
]
TODAY = [
    "I have had heavy pressure in the middle of my chest for 3 months.",
    "Mujhe 3 mahine se chest mein bhaari pan aur pressure hai.",
    "I have had short of breath and fever for 3 days.",
    "I have had sharp chest pain when I breathe in and fever for 3 days.",
    "Mujhe 3 din se saans lene pe chest mein chubhan aur bukhar hai.",
    "I have had feeling low and hopeless and thoughts of ending my life for 2 months.",
    "I have had fainted for 1 day.",
]
NONE = ["mild cough and runny nose", "I feel bloated after meals", "my knee hurts when I climb stairs"]


@pytest.mark.parametrize("text", EMERGENCY)
def test_emergency_signs_stay_at_the_112_level(text: str) -> None:
    assert urgency_text(text) == "emergency"


@pytest.mark.parametrize("text", TODAY)
def test_signs_for_a_doctor_today(text: str) -> None:
    assert urgency_text(text) == "today"


@pytest.mark.parametrize("text", NONE)
def test_no_banner_for_ordinary_complaints(text: str) -> None:
    assert urgency_text(text) is None


def test_a_long_duration_from_the_record_moves_a_sign_to_today() -> None:
    assert urgency_text("chest pressure", duration_days=90) == "today"
    assert urgency_text("chest pressure", duration_days=2) == "emergency"


def _sym(sid: str, name: str, quote: str) -> Symptom:
    return Symptom(id=sid, source="user_reported", name=name, quote=quote, confidence=0.9, doc_id="own")


def test_the_case_banner_reads_each_symptom_with_its_own_sentence() -> None:
    # confusion for 2 years (a dementia picture) is for a doctor soon, not a banner; the name alone would say emergency
    case = CaseModel(symptoms=[_sym("s1", "Confusion", "Memory loss and confusion for 2 years.")])
    assert find_red_flags(case) == [] and find_today_flags(case) == []
    case = CaseModel(symptoms=[_sym("s3", "Chest pressure", "Heavy pressure in my chest for 3 months.")])
    assert find_red_flags(case) == [] and find_today_flags(case) == ["s3"]
    case = CaseModel(symptoms=[_sym("s2", "Confusion", "Confused and not making sense since this morning.")])
    assert find_red_flags(case) == ["s2"]


def _k(oid: str, value: float, critical: bool) -> Observation:
    return Observation(
        id=oid,
        source="explicit",
        name="Potassium",
        value=str(value),
        value_num=value,
        unit="mmol/L",
        status="high" if value > 5.1 else "normal",
        critical=critical,
        date="2025-10-15",
        category="lab",
        doc_id="d1",
        quote=f"Potassium {value}",
        confidence=0.9,
    )


def test_a_critical_result_repeated_the_same_day_and_not_critical_raises_no_112_banner() -> None:
    # a haemolysed first sample (6.9) and a normal repeat (4.3): the repeat wins for the banner
    assert find_red_flags(CaseModel(observations=[_k("k1", 6.9, True), _k("k2", 4.3, False)])) == []
    assert find_red_flags(CaseModel(observations=[_k("k1", 6.9, True)])) == ["k1"]


def test_the_patient_report_level_reads_old_reports_as_the_112_banner() -> None:
    assert urgency_of(None) is None
    assert urgency_of({"show": False}) is None
    assert urgency_of({"show": True}) == "emergency"  # before the two levels every banner was the 112 one
    assert urgency_of({"show": True, "level": "today"}) == "today"
    assert urgency_of({"show": True, "level": "emergency"}) == "emergency"
