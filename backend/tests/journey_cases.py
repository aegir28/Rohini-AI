"""The fictional end-to-end cases (see journey_support)."""

from typing import Any

from tests.journey_support import Case, fact, quiet

DIABETES_OWN = (
    "I am a 52-year-old man with type 2 diabetes and high cholesterol. For the past 3 months, I have had occasional "
    "tiredness and mild breathlessness when walking quickly or climbing two flights of stairs. I do not have chest "
    "pain, fainting, severe breathing difficulty, or symptoms at rest. My doctor recently advised me to review my "
    "diabetes and cholesterol treatment and suggested some routine tests. I currently take Metformin 500 mg twice "
    "daily and Atorvastatin 20 mg once daily. I would like a second opinion on whether my current treatment plan and "
    "test results are reasonable, and what questions I should discuss with my doctor."
)
BREATH = "For the past 3 months, I have had occasional tiredness and mild breathlessness when walking quickly"


def answer(
    findings: list[dict[str, Any]] | None = None,
    missing: list[tuple[str, str]] | None = None,
    questions: list[tuple[str, list[str]]] | None = None,
    uncertainties: list[tuple[str, str]] | None = None,
    reason: str = "Based on what is written in the records.",
) -> dict[str, Any]:
    body = quiet()
    body["confidence"] = {"overall": "moderate", "reason": reason}
    body["limitations"] = ["Only the uploaded records and the person's own description were reviewed."]
    body["findings"] = findings or []
    body["missing_info"] = [
        {"id": f"m{i}", "item": a, "why_it_matters": b} for i, (a, b) in enumerate(missing or [], 1)
    ]
    body["questions"] = [
        {"id": f"q{i}", "text": t, "priority": 2, "linked_to": links}
        for i, (t, links) in enumerate(questions or [], 1)
    ]
    body["uncertainties"] = [
        {"id": f"u{i}", "text": t, "impact": imp} for i, (t, imp) in enumerate(uncertainties or [], 1)
    ]
    return body


def diabetes_case() -> Case:
    """The case the production demo ran: three medicines in the records, two in the person's own words, a
    hemoglobin and measurements, symptoms and conditions only in the description."""
    c = Case(
        name="diabetes_cholesterol",
        pages=[
            "Metformin 500 mg Twice daily\nAmlodipine 5 mg Once daily\nAtorvastatin 20 mg Once daily",
            "Hemoglobin 14.6 g/dL\nHeight: 172 cm.\nWeight: 82 kg.\nBMI: approximately 27.7 kg/m2.",
        ],
        doc_facts=[
            fact("medication", "Metformin", "Metformin 500 mg Twice daily", value="500", unit="mg"),
            fact("medication", "Amlodipine", "Amlodipine 5 mg Once daily", value="5", unit="mg"),
            fact("medication", "Atorvastatin", "Atorvastatin 20 mg Once daily", value="20", unit="mg"),
            fact("lab_result", "Hemoglobin", "Hemoglobin 14.6 g/dL", page=2, value="14.6", unit="g/dL"),
            fact("measurement", "Height", "Height: 172 cm.", page=2, value="172", unit="cm"),
            fact("measurement", "Weight", "Weight: 82 kg.", page=2, value="82", unit="kg"),
            fact("measurement", "BMI", "BMI: approximately 27.7 kg/m2.", page=2, value="27.7", unit="kg/m2"),
        ],
        own_text=DIABETES_OWN,
        own_facts=[
            fact("diagnosis", "type 2 diabetes", "type 2 diabetes"),
            fact("diagnosis", "high cholesterol", "high cholesterol"),
            fact("symptom", "occasional tiredness", BREATH, date="For the past 3 months"),
            fact("symptom", "mild breathlessness", BREATH, date="For the past 3 months"),
            fact("medication", "Metformin", "Metformin 500 mg twice daily", value="500", unit="mg"),
            fact("medication", "Atorvastatin", "Atorvastatin 20 mg once daily", value="20", unit="mg"),
        ],
    )
    c.specialists = {
        "cardiology": answer(
            findings=[
                {
                    "id": "fd1",
                    "statement": "You describe breathlessness on exertion, and no heart tracing or heart ultrasound is in the records.",
                    "kind": "interpretation",
                    "importance": "medium",
                    "fact_refs": [c.own_ref(4)],
                }
            ],
            missing=[
                (
                    "ECG (heart tracing)",
                    "Breathlessness can have a heart cause, and no tracing is in the records.",
                )
            ],
            questions=[("Has a heart tracing or heart ultrasound been done for my breathlessness?", ["fd1"])],
        ),
        "endocrinology": answer(
            missing=[
                ("HbA1c result", "It shows how well the blood sugar has been controlled over recent months.")
            ],
        ),
        "diabetology": answer(
            missing=[("HbA1c result", "It is the usual way a diabetes treatment is followed.")],
        ),
        "nephrology": answer(
            missing=[("Kidney function results", "Some medicines are reviewed against kidney function.")],
        ),
        "hematology": answer(
            findings=[
                {
                    "id": "fd1",
                    "statement": "A hemoglobin of 14.6 g/dL is recorded; the record does not say how it compares with the usual range.",
                    "kind": "interpretation",
                    "importance": "low",
                    "fact_refs": [c.doc_ref(4)],
                }
            ],
        ),
        "medication_safety": {
            **answer(),
            "medication_review": {
                "schema_version": "medication_review.v1",
                "medicines": [
                    {
                        "id": f"med{n}",
                        "medication": name,
                        "fact_refs": [c.doc_ref(n)],
                        "purpose": {"status": "not_documented"},
                        "dose": {"status": "documented", "value": dose},
                        "frequency": {"status": "documented", "value": freq},
                        "duration": {"status": "not_documented"},
                    }
                    for n, name, dose, freq in (
                        (1, "Metformin", "500 mg", "twice daily"),
                        (2, "Amlodipine", "5 mg", "once daily"),
                        (3, "Atorvastatin", "20 mg", "once daily"),
                    )
                ],
                "concerns": [
                    {
                        "id": "mc1",
                        "kind": "purpose_not_documented",
                        "statement": "The record does not say what Amlodipine is for, and you did not mention it.",
                        "basis": "patient_record",
                        "medication_ids": ["med2"],
                        "fact_refs": [c.doc_ref(2)],
                        "source_ids": [],
                    }
                ],
                "discussion_points": [
                    {"id": "dp1", "text": "Ask what Amlodipine is for.", "linked_to": ["mc1"]}
                ],
                "missing_information": ["Reason for each medicine", "Duration of treatment"],
                "limitations": ["Only documented medicines were reviewed."],
            },
        },
    }
    c.failing = {"pulmonology"}
    return c
