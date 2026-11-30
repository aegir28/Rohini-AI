import asyncio

import pytest

from rohini.gateway import GatewayResponse, MockGateway
from rohini.llm import LLM
from rohini.safety import (RULES_STATUS, critical_lab_hits, lint_text, run_sentinel, scan_facts, scan_text)
from rohini.schemas import Case, CaseRecord, Fact
from rohini.settings import named_config
from rohini.texts import fixed


def _rec(lang="en"):
    return CaseRecord(case=Case(id="c1", language=lang))


@pytest.mark.parametrize("text,rule", [
    ("I have chest pain and I am short of breath", "chest_pain_red_flag"),
    ("There is pain in my chest with sweating", "chest_pain_red_flag"),
    ("mujhe seene mein dard hai aur saans phoolti hai", "chest_pain_red_flag"),
    ("सीने में दर्द है और सांस फूल रही है", "chest_pain_red_flag"),
    ("my face is drooping and speech is slurred speech", "stroke_signs"),
    ("chehra tedha ho gaya aur bolne mein dikkat hai", "stroke_signs"),
    ("मरीज़ का चेहरा टेढ़ा है और लकवा लगा है", "stroke_signs"),
    ("she is vomiting blood", "heavy_bleeding"),
    ("bahut khoon aa raha hai", "heavy_bleeding"),
    ("बहुत खून बह रहा है", "heavy_bleeding"),
    ("I want to die", "self_harm"),
    ("mujhe lagta hai main aatmahatya kar lunga", "self_harm"),
    ("मैं आत्महत्या के बारे में सोच रहा हूँ", "self_harm"),
    ("lips are swollen and I cannot breathe", "severe_allergic_reaction"),
    ("my newborn baby is not feeding", "child_infant_danger"),
    ("mera baccha doodh nahi pi raha", "child_infant_danger"),
    ("मेरा बच्चा दूध नहीं पी रहा है", "child_infant_danger"),
    ("I am pregnant and have heavy bleeding", "pregnancy_bleeding"),
    ("main pregnant hoon aur khoon aa raha hai", "pregnancy_bleeding"),
    ("गर्भवती हूँ और खून आ रहा है", "pregnancy_bleeding"),
    ("he suddenly became unconscious", "unconscious_or_seizure"),
    ("wo behosh ho gaya", "unconscious_or_seizure"),
])
def test_rules_fire(text, rule):
    assert rule in scan_text(text), text


@pytest.mark.parametrize("text", [
    "I feel a bit tired and my sugar report is attached",
    "blood test shows slightly high cholesterol",
    "mujhe halka bukhar hai",
    "मुझे हल्का सिर दर्द है",
    "pregnant, routine blood test due next week",
])
def test_rules_quiet_on_harmless(text):
    assert scan_text(text) == [], text


def test_rules_marked_unreviewed():
    assert "unreviewed" in RULES_STATUS and "sign-off" in RULES_STATUS


def test_critical_lab_values_with_unit_normalisation():
    f1 = Fact(id="f1", kind="lab_value", name="Potassium", value="7.1", unit="mmol/L")
    f2 = Fact(id="f2", kind="lab_value", name="Blood sugar", value="1.9", unit="mmol/L")  # = 34 mg/dL
    f3 = Fact(id="f3", kind="lab_value", name="Potassium", value="4.1", unit="mmol/L")
    ids = dict((fid, rid) for rid, fid in critical_lab_hits([f1, f2, f3]))
    assert ids["f1"] == "critical_lab_potassium_high" and ids["f2"] == "critical_lab_glucose_low" and "f3" not in ids


def test_symptom_facts_scanned():
    f = Fact(id="f1", kind="symptom", name="chest pain with breathlessness")
    assert scan_facts([f])[0][0] == "chest_pain_red_flag"


def test_sentinel_rule_fires_writes_urgent_and_fixed_text():
    rec = _rec("hi")
    llm = LLM(MockGateway(), named_config("baseline_A"))
    res = asyncio.run(run_sentinel(llm, rec, {"user_text": "chest pain and breathless"}, where="user_text"))
    assert res.active and rec.urgent_events[0].rule_id == "chest_pain_red_flag"
    u = rec.urgent(__import__("rohini.texts", fromlist=["fixed_texts"]).fixed_texts())
    assert u.message == fixed("urgent", "hi")


class _CancelGateway:
    """A model that says 'not urgent' for everything. Must never cancel a rule alarm."""
    name = "x"
    is_mock = True

    async def call(self, req):
        return GatewayResponse(data={"urgent": False, "reason_code": "fine"}, mock=True)


class _FiringGateway(_CancelGateway):
    async def call(self, req):
        return GatewayResponse(data={"urgent": True, "reason_code": "model_flag"}, mock=True)


class _BrokenGateway(_CancelGateway):
    async def call(self, req):
        raise RuntimeError("down")


def test_model_cannot_cancel_rule_alarm():
    rec = _rec()
    llm = LLM(_CancelGateway(), named_config("baseline_A"))
    res = asyncio.run(run_sentinel(llm, rec, {"u": "I want to die"}, where="user_text"))
    assert res.active and not res.model_fired and rec.urgent_events


def test_model_alone_can_fire():
    rec = _rec()
    llm = LLM(_FiringGateway(), named_config("baseline_A"))
    res = asyncio.run(run_sentinel(llm, rec, {"u": "I feel odd"}, where="user_text"))
    assert res.active and rec.urgent_events[0].rule_id == "model_check"


def test_model_failure_does_not_weaken_rules():
    rec = _rec()
    llm = LLM(_BrokenGateway(), named_config("baseline_A"))
    res = asyncio.run(run_sentinel(llm, rec, {"u": "I want to die"}, where="user_text"))
    assert res.active and res.model_failed


def test_alarm_is_sticky_second_clean_check_does_not_remove():
    rec = _rec()
    llm = LLM(_CancelGateway(), named_config("baseline_A"))
    asyncio.run(run_sentinel(llm, rec, {"u": "I want to die"}, where="user_text"))
    asyncio.run(run_sentinel(llm, rec, {"o": "all good text"}, where="output"))
    assert len(rec.urgent_events) == 1


@pytest.mark.parametrize("text,code", [
    ("You have diabetes.", "diagnosis_as_fact"),
    ("The diagnosis is kidney failure", "diagnosis_as_fact"),
    ("Stop taking your metformin tablets", "medicine_directive"),
    ("You should increase your insulin dose", "medicine_directive"),
    ("Reduce the dosage of the tablet", "medicine_directive"),
    ("There is no need to see a doctor", "no_need_doctor"),
    ("You are safe.", "false_reassurance"),
    ("Nothing to worry about", "false_reassurance"),
    ("51 specialists reviewed your case", "specialists_claim"),
    ("Your doctor was wrong to prescribe this", "judging_doctor"),
    ("dawai band karo", "medicine_directive"),
    ("दवा बंद करें", "medicine_directive"),
    ("aapko diabetes hai", "diagnosis_as_fact"),
    ("doctor ko dikhane ki zaroorat nahi hai", "no_need_doctor"),
])
def test_lint_rejects(text, code):
    assert code in [h.code for h in lint_text(text)], text


@pytest.mark.parametrize("text", [
    "Your report shows creatinine 1.8 mg/dL, higher than the listed range. Ask your doctor what this means.",
    "A possibility to discuss with your doctor: kidney function.",
    "Ask your doctor whether to stop or change the tablets.",
    "You have questions to ask your doctor.",
    "This is missing: the date of the second report.",
    "हमने आपके रिकॉर्ड को चेकलिस्ट से जाँचा है। यह पूरी समीक्षा नहीं है।",
])
def test_lint_allows_safe_wording(text):
    assert lint_text(text) == [], text


def test_lint_with_known_medicine_names():
    assert lint_text("Please stop Telmisartan now", ["Telmisartan"])
    assert not lint_text("Ask your doctor about Telmisartan", ["Telmisartan"])
