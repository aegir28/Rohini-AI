"""The golden regression fixture: the fictional motorcycle-accident / right index-finger fracture packet.

The records are the fictional "SEVOAI | SYNTHETIC TEST FIXTURE" documents used in manual testing (nothing real): an
orthopaedic follow-up note, the right index-finger X-ray report, a blood count and a basic metabolic panel, two
photographs, and the person's own description. What the packet does NOT contain is exactly what the report must say it
cannot establish: the original X-ray, the prescription (the medicines were never named), and any documented treatment or
follow-up plan. The scripted model answers below are test data; they exercise the pipeline, they are not medical advice.
"""

from tests.image_support import analysis, spec
from tests.journey_cases import answer, finding
from tests.journey_support import Case, fact

OWN = (
    "I am a 25-year-old male. I had a motorcycle accident about two weeks ago. My right index finger was fractured in "
    "the accident. After the accident, I visited a doctor. The doctor examined me and prescribed some medicines. I was "
    "also advised to get an X-ray and some other necessary tests. I still have pain in my right index finger. "
    "I have difficulty bending and straightening the finger completely. The swelling in my finger has not fully gone "
    "away. I also injured my right knee and left elbow during the accident. These injuries are still recovering. "
    "I do not remember the exact names of the medicines prescribed by my doctor, so I am uploading the prescription."
)

PAGES = [
    "Orthopaedic Follow-up Note\nEncounter date: 11 Oct 2026\n"
    "Fictional case history: motorcycle accident approximately 14 days before this encounter (estimated date: 27 Sep "
    "2026). The patient reports a right index-finger fracture and superficial injuries involving the right knee and "
    "left elbow. Reported current symptoms include finger pain, swelling, and reduced ability to bend and straighten "
    "the finger fully.",
    "Right index finger radiographs: AP/PA, oblique and lateral views\nEncounter date: 11 Oct 2026\n"
    "Displaced, angulated fracture of the middle phalanx of the right index finger.\n"
    "Surrounding soft-tissue swelling is present.\nNo definite dislocation is described in this synthetic report.\n"
    "The degree of interval healing cannot be reliably established without comparison to the original study.\n"
    "Comparison with prior images and assessment by the treating orthopaedic clinician would be needed to assess "
    "interval change.",
    "Complete blood count 11 Oct 2026\nTotal white blood cell count 8.4 10^9/L\nHaemoglobin 14.6 g/dL\n"
    "Platelet count 264 10^9/L\nGlucose 98 mg/dL\nCreatinine 0.9 mg/dL\nSodium 139 mmol/L",
]


def golden_case() -> Case:
    xray = spec(
        3,
        "png",
        analysis(
            "xray",
            observations=(
                (
                    "Near the middle joint of the index finger, the bone outlines appear interrupted, with several "
                    "separated-appearing bony fragments visible.",
                    "moderate",
                ),
            ),
            limitations=("An X-ray image needs formal reading by a doctor who reads such images.",),
            # What is printed on the picture itself: an initial, a date before the accident, and two panels.
            marks={
                "name_present": True,
                "name_initials": "M",
                "date_text": "14-Sep-2026",
                "views_visible": 2,
            },
        ),
    )
    c = Case(
        name="golden_fracture",
        pages=PAGES,
        doc_facts=[
            fact(
                "history",
                "motorcycle accident",
                "motorcycle accident approximately 14 days before this encounter",
                value="approximately 14 days before this encounter",
                date="27 Sep 2026",
            ),
            fact(
                "diagnosis",
                "right index-finger fracture",
                "The patient reports a right index-finger fracture",
            ),
            fact("symptom", "finger pain", "Reported current symptoms include finger pain"),
            fact("symptom", "swelling", "finger pain, swelling, and reduced ability"),
            fact(
                "symptom",
                "reduced ability to bend and straighten the finger fully",
                "reduced ability to bend and straighten the finger fully",
            ),
            fact(
                "imaging_finding",
                "Displaced, angulated fracture of the middle phalanx of the right index finger",
                "Displaced, angulated fracture of the middle phalanx of the right index finger",
                page=2,
            ),
            fact(
                "imaging_finding",
                "Surrounding soft-tissue swelling is present",
                "Surrounding soft-tissue swelling is present.",
                page=2,
            ),
            fact(
                "imaging_finding",
                "The degree of interval healing cannot be reliably established without comparison to the original study",
                "The degree of interval healing cannot be reliably established without comparison to the original "
                "study",
                page=2,
            ),
            fact(
                "lab_result",
                "Total white blood cell count",
                "Total white blood cell count 8.4 10^9/L",
                page=3,
                value="8.4",
                unit="10^9/L",
                date="11 Oct 2026",
            ),
            fact(
                "lab_result",
                "Haemoglobin",
                "Haemoglobin 14.6 g/dL",
                page=3,
                value="14.6",
                unit="g/dL",
                date="11 Oct 2026",
            ),
            fact(
                "lab_result",
                "Glucose",
                "Glucose 98 mg/dL",
                page=3,
                value="98",
                unit="mg/dL",
                date="11 Oct 2026",
            ),
            fact(
                "lab_result",
                "Creatinine",
                "Creatinine 0.9 mg/dL",
                page=3,
                value="0.9",
                unit="mg/dL",
                date="11 Oct 2026",
            ),
        ],
        own_text=OWN,
        own_facts=[
            fact(
                "history",
                "motorcycle accident about two weeks ago",
                "I had a motorcycle accident about two weeks ago",
                date="about two weeks ago",
            ),
            fact(
                "condition",
                "right index finger fractured",
                "My right index finger was fractured in the accident",
            ),
            fact(
                "treatment_history",
                "prescribed some medicines",
                "The doctor examined me and prescribed some medicines",
            ),
            fact("symptom", "pain in the right index finger", "I still have pain in my right index finger"),
            fact(
                "symptom",
                "difficulty bending and straightening the finger",
                "I have difficulty bending and straightening the finger completely",
            ),
            fact("symptom", "swelling in the finger", "The swelling in my finger has not fully gone away"),
        ],
        images=[xray],
    )
    c.specialists = {
        "orthopedics": answer(
            findings=[
                finding(
                    1,
                    "The X-ray report describes a displaced, angulated fracture of the middle phalanx of the right "
                    "index finger.",
                    [c.doc_ref(6)],
                    "high",
                    "patient_fact",
                ),
                finding(
                    2,
                    "Alignment of a displaced, angulated finger fracture can affect how well the finger bends and "
                    "straightens once it heals.",
                    [c.doc_ref(6), c.own_ref(5)],
                    "high",
                ),
            ],
            missing=[
                (
                    "The original X-ray, for comparison",
                    "Healing cannot be judged without comparing with the first study.",
                ),
                (
                    "A documented treatment and follow-up plan",
                    "The records do not say how the fracture is being managed.",
                ),
            ],
        ),
        "radiology": answer(
            findings=[
                finding(
                    1,
                    "The report states that interval healing cannot be reliably established without the original "
                    "study.",
                    [c.doc_ref(8)],
                    "high",
                    "patient_fact",
                )
            ],
        ),
        "anesthesiology": answer(
            uncertainties=[("No procedure or anaesthesia is described in the records.", "low")]
        ),
    }
    return c
