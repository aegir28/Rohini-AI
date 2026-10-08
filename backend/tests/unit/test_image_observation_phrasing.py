"""Live validation finding: 12 of 37 observations from the real model were dropped as `not_observational`
although they were plain descriptions ("The image shows a series of rectangular shapes arranged in a horizontal
arc."). The rule was a keyword list that did not know neutral verbs such as shows / depicts / lists / surrounds.
These sentences are the real ones the model wrote; they must now be kept, and every refusal must still hold."""

import pytest

from app.orchestration.image_evidence import claim_problem

LIVE_REJECTED = [
    "there is an illustration of a skin-toned background",
    "there is a lighter red area surrounding the dark red oval",
    "A dark reddish-brown oval is centered within the reddish area.",
    "The reddish area features a smaller, lighter-colored yellowish circular shape inside it.",
    "The image shows a symmetrical arrangement of curved lines extending from a central vertical bar.",
    "The image shows a cluster of numerous red circles of varying sizes against a plain beige background.",
    "The image shows a symmetrical, schematic arrangement of curved lines resembling ribs extending from a "
    "central vertical bar.",
    "The image shows a series of rectangular shapes arranged in a horizontal arc.",
    "There is a brown central oval shape with a black circular centre.",
    "A white oval shape surrounds the central brown shape.",
    "The image shows a document with printed text titled as a synthetic lab report.",
    "The document lists information including HbA1c, fasting glucose, and creatinine levels.",
]


@pytest.mark.parametrize("text", LIVE_REJECTED)
def test_a_neutral_visual_description_is_kept(text: str) -> None:
    assert claim_problem(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "The image depicts two dark oval areas on either side of the centre.",
        "The photograph displays a pale patch on the left.",
        "The picture contains a white square beside the oval.",
        "A small circle is located near the lower edge.",
        "A dressing is positioned beside the wound.",
        "The red area is surrounded by lighter skin.",
        "The lines are arranged in a symmetrical pattern.",
        "There are several round spots across the area.",
    ],
)
def test_other_neutral_verbs_are_kept(text: str) -> None:
    assert claim_problem(text) is None


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("The image shows pneumonia.", "diagnosis"),
        ("The image shows a fracture of the bone.", "diagnosis"),
        ("The scan shows cancer in the lung.", "diagnosis"),
        ("This confirms cellulitis of the leg.", "diagnosis"),
        ("The image definitely shows a red area.", "certainty"),
        ("The image clearly shows an infected wound.", "diagnosis"),
        ("The skin may be inflamed.", "diagnosis"),
        ("The image shows a wound about 3 cm wide.", "measurement"),
        ("The wound is 5 mm deep and visible.", "measurement"),
        ("You should start antibiotics, the image shows redness.", "advice"),
        ("Apply a dressing to the area shown.", "advice"),
        ("The image shows the patient name on a label.", "identifying_detail"),
        ("The wound heals well.", "not_observational"),
        ("The patient is fine.", "not_observational"),
    ],
)
def test_every_existing_refusal_still_holds(text: str, code: str) -> None:
    assert claim_problem(text) == code
