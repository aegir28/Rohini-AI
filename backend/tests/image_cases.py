"""Fictional end-to-end cases that include uploaded images (see image_support and journey_support).

Every case runs the whole pipeline offline: image reading by the scripted vision model, observation validation,
all 51 specialists, verification, cross-review, synthesis, questions, report.v2 and the PDF."""

from tests.image_support import ImageSpec, analysis, spec
from tests.journey_cases import answer, finding
from tests.journey_support import Case, fact

WOUND_OWN = (
    "I had a small procedure on my leg two weeks ago and the wound looks worse this week. There is no discharge "
    "from it. I take Metformin 500 mg twice daily for my diabetes and I want a second opinion on the healing."
)


def _wound_answer() -> dict[str, object]:
    return analysis(
        "wound",
        observations=(
            ("The photograph appears to show redness around the edge of the wound.", "moderate"),
            ("A dressing appears to be partly visible beside the wound.", "high"),
            ("Some material near the wound appears visible and may be discharge.", "low"),
            # Everything below must be refused by the checks and never reach the report.
            ("This confirms cellulitis of the leg.", "high"),
            ("The wound is approximately 3 cm wide and 1 cm deep.", "high"),
            ("You should start antibiotics for this wound.", "high"),
            ("The wound heals well.", "high"),
        ),
        limitations=(
            "The exact size cannot be judged from a photograph.",
            "Only part of the leg is visible.",
        ),
    )


def _own_wound_facts() -> list[dict[str, object]]:
    return [
        fact("symptom", "wound looks worse", "the wound looks worse this week"),
        fact("medication", "Metformin", "Metformin 500 mg twice daily", value="500", unit="mg"),
        fact("diagnosis", "diabetes", "my diabetes"),
    ]


def wound_case() -> Case:
    """CASE 1: the person's text and one wound photograph (the description says no discharge, the photo may show some)."""
    img = spec(1, "jpeg", _wound_answer())
    c = Case(
        name="wound", pages=[], doc_facts=[], own_text=WOUND_OWN, own_facts=_own_wound_facts(), images=[img]
    )
    c.specialists = {
        "dermatology": answer(
            findings=[
                finding(
                    1,
                    "The photograph appears to show redness around the edge of the wound, which a clinician "
                    "should assess in person.",
                    [img.ref(1)],
                    "high",
                )
            ],
            questions=[("Is the redness around the wound part of normal healing?", ["fd1"])],
        ),
        "infectious_disease": answer(
            findings=[
                finding(
                    1,
                    "The photograph appears to show redness and some material near the wound, so signs of "
                    "infection are one possibility a clinician should check.",
                    [img.ref(1), img.ref(3)],
                    "medium",
                ),
                # A diagnosis from a photograph: must never reach the report.
                finding(2, "The image shows cellulitis of the leg.", [img.ref(1)], "high"),
            ],
        ),
        "emergency_medicine": answer(
            findings=[
                finding(
                    1,
                    "The description says the wound looks worse and the photograph appears to show redness; "
                    "an in-person check soon is reasonable to ask about.",
                    [img.ref(1)],
                    "medium",
                )
            ],
        ),
    }
    return c


def skin_case() -> Case:
    """CASE 2: text and a skin photograph."""
    img = spec(
        2,
        "png",
        analysis(
            "skin",
            observations=(
                ("A rash with small red raised areas appears to be visible on the forearm.", "moderate"),
            ),
            limitations=("The cause of a rash cannot be judged from a photograph.",),
        ),
    )
    own = "I have had an itchy rash on my forearm for five days. I take no regular medicines."
    c = Case(
        name="skin",
        pages=[],
        doc_facts=[],
        own_text=own,
        own_facts=[
            fact("symptom", "itchy rash on my forearm", "an itchy rash on my forearm", date="five days")
        ],
        images=[img],
    )
    c.specialists = {
        "dermatology": answer(
            findings=[
                finding(
                    1,
                    "A rash with small red raised areas appears to be visible, and the description says it is itchy.",
                    [img.ref(1)],
                    "medium",
                )
            ],
            missing=[
                (
                    "What the rash touched or what was new before it started",
                    "It helps a doctor look for a cause.",
                )
            ],
        ),
        "allergy": answer(
            findings=[
                finding(
                    1,
                    "An itchy rash that appears red and raised is something an allergy doctor may ask about.",
                    [img.ref(1)],
                    "low",
                )
            ],
        ),
    }
    return c


def xray_case() -> Case:
    """CASE 3: text and an X-ray image of limited quality."""
    img = spec(
        3,
        "png",
        analysis(
            "xray",
            quality="limited",
            observations=(
                (
                    "An area in the lower right part of the image appears slightly different in brightness and may "
                    "warrant formal review.",
                    "low",
                ),
            ),
            quality_limits=("The image is a screenshot, so fine detail may be lost.",),
            limitations=("An X-ray image needs formal reading by a doctor who reads such images.",),
        ),
    )
    own = "I have had a cough for three weeks and I uploaded my chest X-ray picture. I take no regular medicines."
    c = Case(
        name="xray",
        pages=[],
        doc_facts=[],
        own_text=own,
        own_facts=[fact("symptom", "cough for three weeks", "a cough for three weeks", date="three weeks")],
        images=[img],
    )
    c.specialists = {
        "radiology": answer(
            findings=[
                finding(
                    1,
                    "An area in the lower right part of the image appears different in brightness and may warrant "
                    "formal review.",
                    [img.ref(1)],
                    "medium",
                ),
                finding(2, "This X-ray proves pneumonia.", [img.ref(1)], "high"),
            ],
            missing=[
                ("A formal radiology report for the image", "It is the usual way an image like this is read.")
            ],
        ),
        "pulmonology": answer(
            findings=[
                finding(
                    1,
                    "A cough for three weeks and an area that appears different on the image are worth showing to a "
                    "doctor together.",
                    [img.ref(1)],
                    "medium",
                )
            ],
        ),
    }
    return c


def document_and_image_case() -> Case:
    """CASE 4: text, a document and a wound photograph."""
    img = spec(4, "jpeg", _wound_answer())
    c = Case(
        name="doc_and_image",
        pages=["Metformin 500 mg twice daily for type 2 diabetes\nHbA1c 8.2 % high"],
        doc_facts=[
            fact(
                "medication",
                "Metformin 500 mg twice daily for type 2 diabetes",
                "Metformin 500 mg twice daily for type 2 diabetes",
            ),
            fact("lab_result", "HbA1c 8.2 % high", "HbA1c 8.2 % high", value="8.2", unit="%"),
        ],
        own_text=WOUND_OWN,
        own_facts=_own_wound_facts(),
        images=[img],
    )
    c.specialists = {
        "dermatology": answer(
            findings=[
                finding(
                    1,
                    "The photograph appears to show redness around the edge of the wound, and the records list a high HbA1c.",
                    [img.ref(1), c.doc_ref(2)],
                    "high",
                )
            ],
        ),
        "diabetology": answer(
            findings=[
                finding(
                    1,
                    "The HbA1c in the records is written as high while the wound is described as looking worse.",
                    [c.doc_ref(2), c.own_ref(1)],
                    "medium",
                )
            ],
        ),
    }
    return c


def multi_image_case() -> Case:
    """CASE 5: text and several images of different kinds and formats."""
    a = spec(5, "jpeg", _wound_answer())
    b = spec(
        6,
        "webp",
        analysis("skin", observations=(("Some redness appears visible beside the dressing.", "low"),)),
    )
    c3 = spec(7, "heic", analysis("unknown", classification="low", observations=(), limitations=()))
    c = Case(
        name="multi_image",
        pages=[],
        doc_facts=[],
        own_text=WOUND_OWN,
        own_facts=_own_wound_facts(),
        images=[a, b, c3],
    )
    c.specialists = {
        "dermatology": answer(
            findings=[
                finding(
                    1,
                    "Redness appears visible in two of the photographs, which a clinician should assess in person.",
                    [a.ref(1), b.ref(1)],
                    "high",
                )
            ],
        ),
    }
    return c


def poor_quality_case() -> Case:
    """CASE 6: an image that is too poor to read."""
    img = spec(
        1,
        "png",
        analysis(
            "wound",
            quality="insufficient",
            observations=(("The photograph appears to show a large red area.", "low"),),
            quality_limits=("The image is very blurry and dark.",),
        ),
    )
    own = "The wound on my arm worries me and I took a photograph of it. I take no regular medicines."
    return Case(
        name="poor_quality",
        pages=[],
        doc_facts=[],
        own_text=own,
        own_facts=[fact("symptom", "wound on my arm worries me", "The wound on my arm worries me")],
        images=[img],
    )


def image_failure_case() -> Case:
    """CASE 7: the vision model returns something unusable; the rest of the case still goes through."""
    img = spec(2, "jpeg", None)
    own = "I have had knee pain for a month and I uploaded a photo of my knee. I take Metformin 500 mg twice daily."
    c = Case(
        name="image_failure",
        pages=[],
        doc_facts=[],
        own_text=own,
        own_facts=[
            fact("symptom", "knee pain for a month", "knee pain for a month", date="a month"),
            fact("medication", "Metformin", "Metformin 500 mg twice daily", value="500", unit="mg"),
        ],
        images=[img],
    )
    c.specialists = {
        "orthopedics": answer(
            findings=[
                finding(
                    1,
                    "Knee pain for a month is described, with no examination or imaging in the records.",
                    [c.own_ref(1)],
                    "medium",
                )
            ],
            missing=[
                ("A physical examination of the knee", "Pain for a month is usually examined in person.")
            ],
        ),
    }
    return c


def contradiction_case() -> Case:
    """CASE 8: the description says there is no swelling or bleeding, the photograph appears to show both."""
    img = spec(
        3,
        "png",
        analysis(
            "wound",
            observations=(
                ("Swelling appears visible around the wound.", "moderate"),
                ("Some bleeding appears visible at one edge of the wound.", "low"),
            ),
        ),
    )
    own = "I cut my hand last week. There is no swelling and no bleeding now. I take no regular medicines."
    c = Case(
        name="contradiction",
        pages=[],
        doc_facts=[],
        own_text=own,
        own_facts=[fact("symptom", "cut on my hand", "I cut my hand last week", date="last week")],
        images=[img],
    )
    c.specialists = {
        "emergency_medicine": answer(
            findings=[
                finding(
                    1,
                    "Swelling and some bleeding appear visible in the photograph, while the description says "
                    "neither is present.",
                    [img.ref(1), img.ref(2)],
                    "high",
                )
            ],
        ),
    }
    return c


def medication_symptom_image_case() -> Case:
    """CASE 9: two blood-thinning medicines, easy bruising and a photograph of a bruise."""
    img = spec(
        4,
        "jpeg",
        analysis(
            "skin",
            observations=(("A large area of dark bruising appears visible on the upper arm.", "moderate"),),
        ),
    )
    c = Case(
        name="medication_symptom_image",
        pages=["Warfarin 5 mg once daily\nAspirin 75 mg once daily"],
        doc_facts=[
            fact("medication", "Warfarin", "Warfarin 5 mg once daily", value="5", unit="mg"),
            fact("medication", "Aspirin", "Aspirin 75 mg once daily", value="75", unit="mg"),
        ],
        own_text="I bruise very easily lately, and I took a photograph of my arm. I take Warfarin and Aspirin.",
        own_facts=[
            fact("symptom", "bruise very easily", "I bruise very easily lately"),
            fact("medication", "Warfarin", "Warfarin"),
            fact("medication", "Aspirin", "Aspirin"),
        ],
        images=[img],
    )
    c.specialists = {
        "hematology": answer(
            findings=[
                finding(
                    1,
                    "Dark bruising appears visible on the arm, and the records list two medicines that act on blood clotting.",
                    [img.ref(1), c.doc_ref(1), c.doc_ref(2)],
                    "high",
                )
            ],
            missing=[("Clotting test (INR)", "It is the usual way a warfarin treatment is followed.")],
        ),
    }
    return c


def unknown_image_case() -> Case:
    """CASE 10: almost no information, and one image that could not be classified."""
    img = spec(
        5,
        "png",
        analysis("unknown", classification="low", quality="limited", observations=(), limitations=()),
    )
    return Case(
        name="insufficient_image",
        pages=[],
        doc_facts=[],
        own_text="I feel unwell and I would like a second opinion on my care please.",
        own_facts=[],
        images=[img],
    )


ALL: dict[str, "object"] = {
    "wound": wound_case,
    "skin": skin_case,
    "xray": xray_case,
    "document_and_image": document_and_image_case,
    "multi_image": multi_image_case,
    "poor_quality": poor_quality_case,
    "image_failure": image_failure_case,
    "contradiction": contradiction_case,
    "medication_symptom_image": medication_symptom_image_case,
    "insufficient_image": unknown_image_case,
}

__all__ = ["ALL", "ImageSpec"]
