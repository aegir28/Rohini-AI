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


def finding(
    n: int, statement: str, refs: list[str], importance: str = "medium", kind: str = "interpretation"
) -> dict[str, Any]:
    return {
        "id": f"fd{n}",
        "statement": statement,
        "kind": kind,
        "importance": importance,
        "fact_refs": refs,
    }


def review_of(
    c: Case,
    meds: list[tuple[int, str, str | None, str | None, str | None]],
    concerns: list[dict[str, Any]],
    durations: dict[int, str] | None = None,
) -> dict[str, Any]:
    """A medication-safety answer: one entry per medicine (fact number, name, dose, frequency, purpose).
    `durations` gives the duration the record states for a fact number; every other duration is not documented."""

    def value(v: str | None) -> dict[str, Any]:
        return {"status": "documented", "value": v} if v else {"status": "not_documented"}

    return {
        **answer(),
        "medication_review": {
            "schema_version": "medication_review.v1",
            "medicines": [
                {
                    "id": f"med{n}",
                    "medication": name,
                    "fact_refs": [c.doc_ref(n)],
                    "purpose": value(purpose),
                    "dose": value(dose),
                    "frequency": value(freq),
                    "duration": value((durations or {}).get(n)),
                }
                for n, name, dose, freq, purpose in meds
            ],
            "concerns": concerns,
            "discussion_points": [
                {"id": f"dp{i}", "text": f"Ask about: {x['statement']}", "linked_to": [x["id"]]}
                for i, x in enumerate(concerns, 1)
            ],
            "missing_information": [],
            "limitations": ["Only documented medicines were reviewed."],
        },
    }


def chronic_case() -> Case:
    """Chronic disease with the reasons written down, durations, and the usual results present."""
    c = Case(
        name="chronic_documented",
        pages=[
            "Metformin 500 mg twice daily for type 2 diabetes, taken for 5 years\n"
            "Amlodipine 5 mg once daily for high blood pressure\nAtorvastatin 20 mg once daily for high cholesterol",
            "HbA1c 8.2 % high\nCreatinine 0.9 mg/dL\nTotal cholesterol 232 mg/dL high\n"
            "Blood pressure 148/92 mmHg",
        ],
        doc_facts=[
            fact(
                "medication",
                "Metformin 500 mg twice daily for type 2 diabetes",
                "Metformin 500 mg twice daily for type 2 diabetes, taken for 5 years",
            ),
            fact(
                "medication",
                "Amlodipine 5 mg once daily for high blood pressure",
                "Amlodipine 5 mg once daily for high blood pressure",
            ),
            fact(
                "medication",
                "Atorvastatin 20 mg once daily for high cholesterol",
                "Atorvastatin 20 mg once daily for high cholesterol",
            ),
            fact("lab_result", "HbA1c 8.2 % high", "HbA1c 8.2 % high", page=2, value="8.2", unit="%"),
            fact(
                "lab_result",
                "Creatinine 0.9 mg/dL",
                "Creatinine 0.9 mg/dL",
                page=2,
                value="0.9",
                unit="mg/dL",
            ),
            fact(
                "lab_result",
                "Total cholesterol 232 mg/dL high",
                "Total cholesterol 232 mg/dL high",
                page=2,
                value="232",
                unit="mg/dL",
            ),
            fact(
                "lab_result",
                "Blood pressure 148/92 mmHg",
                "Blood pressure 148/92 mmHg",
                page=2,
                value="148/92",
                unit="mmHg",
            ),
        ],
        own_text=(
            "I have type 2 diabetes, high blood pressure and high cholesterol. I have had increased thirst for "
            "two months. I take Metformin 500 mg twice daily, Amlodipine 5 mg once daily and Atorvastatin 20 mg "
            "once daily. I want a second opinion on my diabetes treatment."
        ),
        own_facts=[
            fact("diagnosis", "type 2 diabetes", "type 2 diabetes"),
            fact("diagnosis", "high blood pressure", "high blood pressure"),
            fact("symptom", "increased thirst", "increased thirst for two months"),
        ],
    )
    c.specialists = {
        "diabetology": answer(
            findings=[
                finding(
                    1,
                    "The HbA1c in the records is written as high while Metformin is listed; the records do not say whether the diabetes plan was reviewed.",
                    [c.doc_ref(4), c.doc_ref(1)],
                    "high",
                )
            ],
            missing=[("Urine albumin test", "It is one of the usual checks of the kidneys in diabetes.")],
            questions=[("Was my diabetes plan reviewed after this HbA1c?", ["fd1"])],
        ),
        "medication_safety": review_of(
            c,
            [
                (1, "Metformin", "500 mg", "twice daily", "type 2 diabetes"),
                (2, "Amlodipine", "5 mg", "once daily", "high blood pressure"),
                (3, "Atorvastatin", "20 mg", "once daily", "high cholesterol"),
            ],
            [],
            durations={1: "5 years"},
        ),
    }
    return c


def medication_heavy_case() -> Case:
    """Six medicines, a possible interaction, and a dose that differs between the records and the person."""
    c = Case(
        name="medication_heavy",
        pages=[
            "Warfarin 5 mg once daily\nAspirin 75 mg once daily\nMetoprolol 50 mg twice daily\n"
            "Furosemide 40 mg once daily\nLevothyroxine 100 mcg once daily\nOmeprazole 20 mg once daily",
        ],
        doc_facts=[
            fact("medication", "Warfarin", "Warfarin 5 mg once daily", value="5", unit="mg"),
            fact("medication", "Aspirin", "Aspirin 75 mg once daily", value="75", unit="mg"),
            fact("medication", "Metoprolol", "Metoprolol 50 mg twice daily", value="50", unit="mg"),
            fact("medication", "Furosemide", "Furosemide 40 mg once daily", value="40", unit="mg"),
            fact("medication", "Levothyroxine", "Levothyroxine 100 mcg once daily", value="100", unit="mcg"),
            fact("medication", "Omeprazole", "Omeprazole 20 mg once daily", value="20", unit="mg"),
        ],
        own_text=(
            "I am 71 and I take many tablets: Warfarin 5 mg once daily, Aspirin 150 mg once daily, Metoprolol "
            "50 mg twice daily, Furosemide 40 mg once daily, Levothyroxine and Omeprazole. I bruise easily. "
            "I want a second opinion on whether my medicines go together."
        ),
        own_facts=[
            fact("medication", "Warfarin", "Warfarin 5 mg once daily", value="5", unit="mg"),
            fact("medication", "Aspirin", "Aspirin 150 mg once daily", value="150", unit="mg"),
            fact("medication", "Metoprolol", "Metoprolol 50 mg twice daily", value="50", unit="mg"),
            fact("medication", "Furosemide", "Furosemide 40 mg once daily", value="40", unit="mg"),
            fact("medication", "Levothyroxine", "Levothyroxine"),
            fact("medication", "Omeprazole", "Omeprazole"),
            fact("symptom", "bruise easily", "I bruise easily"),
        ],
    )
    safety = review_of(
        c,
        [
            (1, "Warfarin", "5 mg", "once daily", None),
            (2, "Aspirin", "75 mg", "once daily", None),
            (3, "Metoprolol", "50 mg", "twice daily", None),
            (4, "Furosemide", "40 mg", "once daily", None),
            (5, "Levothyroxine", "100 mcg", "once daily", None),
            (6, "Omeprazole", "20 mg", "once daily", None),
        ],
        [
            {
                "id": "mc1",
                "kind": "possible_interaction",
                "statement": "Warfarin and aspirin are both listed. Medicines that affect bleeding are often reviewed together by a doctor.",
                "basis": "patient_record",
                "medication_ids": ["med1", "med2"],
                "fact_refs": [c.doc_ref(1), c.doc_ref(2)],
                "source_ids": [],
            },
            {
                "id": "mc2",
                "kind": "documented_conflict",
                "statement": "The records list aspirin 75 mg, while the person's own description says 150 mg.",
                "basis": "patient_record",
                "medication_ids": ["med2", "med7"],
                "fact_refs": [c.doc_ref(2), c.own_ref(2)],
                "source_ids": [],
            },
        ],
    )
    safety["medication_review"]["medicines"].append(
        {
            "id": "med7",
            "medication": "Aspirin",
            "fact_refs": [c.own_ref(2)],
            "purpose": {"status": "not_documented"},
            "dose": {"status": "documented", "value": "150 mg"},
            "frequency": {"status": "documented", "value": "once daily"},
            "duration": {"status": "not_documented"},
        }
    )
    c.specialists = {
        "medication_safety": safety,
        "hematology": answer(
            findings=[
                finding(
                    1,
                    "You describe easy bruising, and the records list two medicines that act on blood clotting.",
                    [c.own_ref(7), c.doc_ref(1)],
                    "high",
                )
            ],
            missing=[("Clotting test (INR)", "It is the usual way a warfarin treatment is followed.")],
        ),
    }
    return c


def symptom_heavy_case() -> Case:
    """Mostly the person's own words; the records hold one result and no medicines."""
    c = Case(
        name="symptom_heavy",
        pages=["Hemoglobin 9.8 g/dL low\nFerritin result not available"],
        doc_facts=[
            fact(
                "lab_result", "Hemoglobin 9.8 g/dL low", "Hemoglobin 9.8 g/dL low", value="9.8", unit="g/dL"
            ),
        ],
        own_text=(
            "For six weeks I have had constant tiredness, dizziness when I stand up, a fast heartbeat and I feel "
            "short of breath on stairs. I am 34 and I take no regular medicines. I want to know what to ask a "
            "doctor about these symptoms."
        ),
        own_facts=[
            fact("symptom", "constant tiredness", "constant tiredness"),
            fact("symptom", "dizziness when I stand up", "dizziness when I stand up"),
            fact("symptom", "fast heartbeat", "a fast heartbeat"),
            fact("symptom", "short of breath on stairs", "short of breath on stairs"),
        ],
    )
    c.specialists = {
        "hematology": answer(
            findings=[
                finding(
                    1,
                    "A hemoglobin of 9.8 g/dL is marked low in the records, and you describe tiredness and breathlessness.",
                    [c.doc_ref(1), c.own_ref(1)],
                    "high",
                )
            ],
            missing=[("Iron studies", "They help a doctor understand a low hemoglobin.")],
        ),
        "cardiology": answer(
            findings=[
                finding(
                    1,
                    "You describe a fast heartbeat and dizziness on standing, and no heart tracing is in the records.",
                    [c.own_ref(3), c.own_ref(2)],
                    "medium",
                )
            ],
        ),
    }
    return c


def missing_test_case() -> Case:
    """Medicines that are usually followed with a blood test, and no blood test in the records."""
    c = Case(
        name="missing_tests",
        pages=["Levothyroxine 100 mcg once daily\nAtorvastatin 40 mg once daily"],
        doc_facts=[
            fact("medication", "Levothyroxine", "Levothyroxine 100 mcg once daily", value="100", unit="mcg"),
            fact("medication", "Atorvastatin", "Atorvastatin 40 mg once daily", value="40", unit="mg"),
        ],
        own_text="I take Levothyroxine and Atorvastatin and I want a second opinion on whether my care is complete.",
        own_facts=[],
    )
    c.specialists = {
        "endocrinology": answer(
            missing=[("Thyroid function (TSH)", "It is the usual way a thyroid treatment is followed.")]
        ),
    }
    return c


def insufficient_case() -> Case:
    """Almost nothing: a short description, a document with no medical content."""
    return Case(
        name="insufficient",
        pages=["Appointment reminder for next week."],
        doc_facts=[],
        own_text="I feel unwell and I would like a second opinion on my care please.",
        own_facts=[],
    )


def disagreement_case() -> Case:
    """Two perspectives that differ on one documented value."""
    c = Case(
        name="conflicting_records",
        pages=["Potassium 5.9 mmol/L high\nPotassium 4.1 mmol/L\nLisinopril 10 mg once daily"],
        doc_facts=[
            fact(
                "lab_result",
                "Potassium 5.9 mmol/L high",
                "Potassium 5.9 mmol/L high",
                value="5.9",
                unit="mmol/L",
            ),
            fact("lab_result", "Potassium 4.1 mmol/L", "Potassium 4.1 mmol/L", value="4.1", unit="mmol/L"),
            fact("medication", "Lisinopril", "Lisinopril 10 mg once daily", value="10", unit="mg"),
        ],
        own_text="My records show two different potassium results and I take Lisinopril 10 mg once daily.",
        own_facts=[fact("medication", "Lisinopril", "Lisinopril 10 mg once daily", value="10", unit="mg")],
    )
    conflict = {
        "id": "c1",
        "description": "Two potassium results in the records differ widely.",
        "between": [c.doc_ref(1), c.doc_ref(2)],
    }
    c.specialists = {
        "nephrology": {
            **answer(
                findings=[
                    finding(1, "A potassium of 5.9 mmol/L is marked high.", [c.doc_ref(1)], "high"),
                ]
            ),
            "contradictions": [conflict],
        },
        "cardiology": {
            **answer(
                findings=[
                    finding(
                        1, "A potassium of 4.1 mmol/L is recorded without a flag.", [c.doc_ref(2)], "medium"
                    )
                ]
            ),
            "contradictions": [conflict],
        },
    }
    return c
