"""Regression tests from five fictional cases run through the real pipeline with the real model: the patient-facing
summary (section 1) and the questions (sections 9 and 10) must carry the abnormal results with their printed ranges,
the proposed procedure, each medicine's OWN frequency, and never a broken or invented question.

Run offline with the scripted provider (tests/journey_support.py); the scripted extraction mirrors what the real model
found on the same documents."""

import re
from typing import Any

import pytest

from tests.journey_support import Case, fact, pdf_text, run_case, section, texts

pytestmark = pytest.mark.anyio

MEDS_LINE = "Medicines: Metformin 500 mg twice daily; Amlodipine 5 mg once daily; Aspirin 75 mg once daily."
LABS_LINE = "HbA1c 8.1 %. LDL cholesterol 162 mg/dL (reference below 100). Creatinine 1.0 mg/dL. Haemoglobin 13.4 g/dL."


def heart_case() -> Case:
    return Case(
        name="heart",
        pages=[
            "Cardiology clinic note 14 Oct 2026.\nPatient: 52 year old male, type 2 diabetes for 8 years, hypertension.\n"
            "Complaint: chest tightness on climbing stairs for 6 weeks, relieved by rest.\n"
            "Angiography 10 Oct 2026: 70 % narrowing of the LAD artery.\n"
            "Advice: angioplasty with stent recommended.\n" + MEDS_LINE,
            "Lab report 8 Oct 2026.\n" + LABS_LINE,
        ],
        doc_facts=[
            fact(
                "diagnosis",
                "type 2 diabetes",
                "Patient: 52 year old male, type 2 diabetes for 8 years, hypertension.",
            ),
            fact(
                "condition",
                "hypertension",
                "Patient: 52 year old male, type 2 diabetes for 8 years, hypertension.",
            ),
            fact(
                "symptom",
                "chest tightness on climbing stairs",
                "Complaint: chest tightness on climbing stairs for 6 weeks, relieved by rest.",
                date="for 6 weeks",
            ),
            fact(
                "imaging_finding",
                "70 % narrowing of the LAD artery",
                "Angiography 10 Oct 2026: 70 % narrowing of the LAD artery.",
                value="70",
                unit="%",
            ),
            fact(
                "recommendation",
                "angioplasty with stent recommended",
                "Advice: angioplasty with stent recommended.",
            ),
            fact("medication", "Metformin", MEDS_LINE, value="500", unit="mg"),
            fact("medication", "Amlodipine", MEDS_LINE, value="5", unit="mg"),
            fact("medication", "Aspirin", MEDS_LINE, value="75", unit="mg"),
            fact("lab_result", "HbA1c", LABS_LINE, page=2, value="8.1", unit="%"),
        ],
        own_text="I want a second opinion: my cardiologist says I need angioplasty now for chest tightness on stairs.",
        own_facts=[fact("symptom", "chest tightness on stairs", "chest tightness on stairs")],
    )


def thyroid_case() -> Case:
    line = "TSH 6.8 mIU/L (reference 0.4 - 4.0).\nFree T4 0.9 ng/dL (reference 0.8 - 1.8)."
    return Case(
        name="thyroid",
        pages=[
            "Thyroid panel 20 Nov 2026.\n"
            + line
            + "\nSymptoms noted: fatigue, weight gain 4 kg, cold intolerance.\nMedicines: none."
        ],
        doc_facts=[
            fact("symptom", "fatigue", "Symptoms noted: fatigue, weight gain 4 kg, cold intolerance."),
            fact(
                "symptom", "cold intolerance", "Symptoms noted: fatigue, weight gain 4 kg, cold intolerance."
            ),
        ],
        own_text="Tired for months and my thyroid report changed. Please help me understand it.",
        own_facts=[fact("symptom", "tired", "Tired for months", date="for months")],
    )


def knee_case() -> Case:
    xray = "X-ray of the right knee: moderate joint space narrowing, osteophytes. No fracture."
    return Case(
        name="knee",
        pages=[
            "Orthopaedic consultation 02 Nov 2026.\n67 year old female. Right knee pain for 2 years, worse on stairs and walking.\n"
            + xray
            + "\nAdvice: total knee replacement.\nMedicines: Paracetamol 650 mg as needed. Telmisartan 40 mg daily."
        ],
        doc_facts=[
            fact(
                "symptom",
                "right knee pain",
                "Right knee pain for 2 years, worse on stairs and walking.",
                date="for 2 years",
            ),
            fact("imaging_finding", "moderate joint space narrowing", xray),
            fact("imaging_finding", "osteophytes", xray),
            fact("imaging_finding", "no fracture", xray),
            fact("recommendation", "total knee replacement", "Advice: total knee replacement."),
            fact(
                "medication",
                "Paracetamol",
                "Medicines: Paracetamol 650 mg as needed. Telmisartan 40 mg daily.",
                value="650",
                unit="mg",
            ),
            fact(
                "medication",
                "Telmisartan",
                "Medicines: Paracetamol 650 mg as needed. Telmisartan 40 mg daily.",
                value="40",
                unit="mg",
            ),
        ],
        own_text="My knee hurts and the doctor advised knee replacement surgery. Is it needed now?",
        own_facts=[fact("symptom", "knee hurts", "My knee hurts")],
    )


def unreadable_case() -> Case:
    rx = "Prescription (partly illegible): Tab ____fol 5 mg daily. Iron ____ 100 mg daily. Duration not readable."
    return Case(
        name="unreadable",
        pages=[
            "Blood report 05 Dec 2026.\nHaemoglobin 9.8 g/dL (reference 12.0 - 15.5).\nFerritin 8 ng/mL (reference 15 - 150).\nMCV 72 fL.\n"
            + rx
        ],
        doc_facts=[
            fact("medication", "____fol", rx, value="5", unit="mg"),
            fact(
                "lab_result",
                "Haemoglobin",
                "Haemoglobin 9.8 g/dL (reference 12.0 - 15.5).",
                value="9.8",
                unit="g/dL",
            ),
        ],
        own_text="Hard to read prescription photo and a blood report. What should I ask my doctor?",
        own_facts=[],
    )


def child_case() -> Case:
    line = (
        "Medicines: Paracetamol 250 mg as needed; Amoxicillin 250 mg three times daily started 22 Nov 2026."
    )
    return Case(
        name="child",
        pages=[
            "Paediatric note 25 Nov 2026.\n7 year old boy. Fever 101.2 F on and off for 10 days, cough, no rash.\n"
            "CBC: WBC 14,500 /uL (reference 4,000 - 11,000).\nCRP 38 mg/L (reference below 5).\n" + line
        ],
        doc_facts=[
            fact(
                "symptom",
                "fever",
                "Fever 101.2 F on and off for 10 days, cough, no rash.",
                date="for 10 days",
            ),
            fact("medication", "Paracetamol", line, value="250", unit="mg"),
            fact("medication", "Amoxicillin", line, value="250", unit="mg"),
        ],
        own_text="My son has had fever on and off for ten days. Please explain his reports.",
        own_facts=[fact("symptom", "fever", "fever on and off for ten days", date="for ten days")],
    )


_CACHE: dict[str, Any] = {}


async def ran(builder: Any) -> Any:
    if builder.__name__ not in _CACHE:
        _CACHE[builder.__name__] = (await run_case(builder()))[1]
    return _CACHE[builder.__name__]


def questions(results: Any) -> list[str]:
    return [*texts(results, 9), *texts(results, 10)]


# ── every case: no broken or invented question ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("builder", [heart_case, thyroid_case, knee_case, unreadable_case, child_case])
async def test_no_broken_or_invented_question(builder: Any) -> None:
    results = await ran(builder)
    everything = "\n".join([pdf_text(results), *questions(results)])
    assert "Is this available" not in everything
    assert not re.search(r"what does it show: (no|the record)", everything, re.I)
    # nobody said it is not improving
    assert "still not improving" not in everything
    # the source quote is kept verbatim as evidence; no sentence of the report repeats the unreadable text
    sentences = [i.text for sec in results.report.sections for i in sec.items] + questions(results)
    assert not any("____" in t for t in sentences)


# ── 1: abnormal results with values and the printed range; the proposed procedure ──────────────────────
async def test_summary_carries_abnormal_results_with_the_printed_range() -> None:
    summary = " ".join(texts(await ran(thyroid_case), 1))
    assert "TSH" in summary and "6.8" in summary and "above the range printed on your report" in summary
    assert "0.4 - 4.0" in summary
    assert "Free T4" not in summary  # inside its own printed range: not an abnormal result


async def test_every_abnormal_result_is_in_the_summary_and_normal_ones_are_not() -> None:
    summary = " ".join(texts(await ran(heart_case), 1))
    assert "LDL" in summary and "162" in summary and "below 100" in summary
    assert "Creatinine" not in summary and "Haemoglobin" not in summary


async def test_summary_carries_the_proposed_procedure() -> None:
    heart = " ".join(texts(await ran(heart_case), 1))
    assert "angioplasty with stent" in heart.lower() and "narrowing" in heart.lower()
    knee = " ".join(texts(await ran(knee_case), 1))
    assert "total knee replacement" in knee.lower() and "osteophytes" in knee.lower()


async def test_child_and_anaemia_results_outside_their_printed_ranges() -> None:
    child = " ".join(texts(await ran(child_case), 1))
    assert "CRP" in child and "38" in child and "below 5" in child
    unread = " ".join(texts(await ran(unreadable_case), 1))
    assert "9.8" in unread and "12.0 - 15.5" in unread and "below the range printed on your report" in unread


# ── 2: each medicine carries its OWN frequency ─────────────────────────────────────────────────────────
async def test_each_medicine_has_its_own_frequency() -> None:
    meds = {
        i.meta["medicine"]: i.meta
        for i in section(await ran(heart_case), 3)
        if i.meta and "medicine" in i.meta
    }
    assert meds["Metformin"]["frequency"].lower() == "twice daily"
    assert meds["Amlodipine"]["frequency"].lower() == "once daily"
    assert meds["Aspirin"]["frequency"].lower() == "once daily"
    summary = " ".join(texts(await ran(heart_case), 1))
    assert "Amlodipine 5 mg once daily" in summary and "Aspirin 75 mg once daily" in summary
    assert "Amlodipine 5 mg twice daily" not in summary


# ── 3/5: wrong-topic questions ────────────────────────────────────────────────────────────────────────
async def test_no_fracture_case_asks_nothing_about_a_fracture() -> None:
    results = await ran(knee_case)
    asked = " ".join(questions(results)).lower()
    assert "fracture alignment" not in asked and "will heal" not in asked
    assert "knee replacement" in asked or "narrowing" in asked


async def test_second_opinion_presenting_problem_is_the_concern_not_a_background_condition() -> None:
    second = " ".join(texts(await ran(heart_case), 10))
    assert "Presenting problem: type 2 diabetes" not in second
    assert "chest tightness" in second and "angioplasty" in second.lower()


# ── 6: an unreadable medicine name ────────────────────────────────────────────────────────────────────
async def test_unreadable_medicine_name_is_flagged_and_asked_about() -> None:
    results = await ran(unreadable_case)
    meds = [i.meta["medicine"] for i in section(results, 3) if i.meta and "medicine" in i.meta]
    assert meds and all("____" not in m for m in meds)
    assert any("name could not be read" in m for m in meds)
    asked = " ".join(questions(results)).lower()
    assert "could not be read" in asked and "pharmacist" in asked
