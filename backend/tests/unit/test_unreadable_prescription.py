"""A prescription that is only partly legible: nothing about the medicine is guessed, and "not read" is never
reported as "not prescribed". The text is a made-up regression fixture; only the model's answers are scripted."""

import dataclasses
import json

import pytest

from tests.docs_support import make_pdf
from tests.orch_support import CASE, drive, make_rig
from tests.specialist_support import relaxed_reading_policy
from tests.unit.test_all_specialists import no_concern_json

pytestmark = pytest.mark.anyio

PAGE = "Rx\nTab. ???? 500 mg once daily after meals\nSig: review in 3 months"


def invented() -> str:
    """The model names a medicine the page does not show, and quotes only the legible part."""
    return json.dumps(
        {
            "facts": [
                {
                    "category": "medication",
                    "text": "Metformin 500 mg once daily",
                    "confidence": "high",
                    "page": 1,
                    "snippet": "500 mg once daily after meals",
                    "value": "500",
                    "unit": "mg",
                }
            ]
        }
    )


async def report() -> tuple[str, list[str]]:
    rig = await make_rig(
        responders={
            "FactsModelOutput": lambda request: invented(),
            "SpecialistModelOutput:general": lambda request: no_concern_json(),
            "SpecialistModelOutput:medication": lambda request: no_concern_json(),
        },
        pdf=make_pdf([PAGE]),
        policy=relaxed_reading_policy(plan="all_enabled"),
    )
    docs = rig.store.inputs[CASE].documents
    docs[0] = dataclasses.replace(docs[0], type="prescription")
    await drive(rig)
    built = await rig.service.final_report(rig.run_id)
    assert built is not None
    text = " ".join(i.text for s in built.sections for i in s.items)
    questions = [q.text for q in built.questions] if hasattr(built, "questions") else []
    return text, questions


async def test_no_medicine_name_or_dose_is_invented_from_an_unreadable_prescription() -> None:
    text, _ = await report()
    low = text.lower()
    assert "metformin" not in low
    assert "500 mg" not in low


async def test_the_report_says_the_prescription_could_not_be_read_not_that_nothing_was_prescribed() -> None:
    text, _ = await report()
    low = text.lower()
    assert "could not be read" in low
    assert "no medicines were found" not in low
    assert "clearer" in low or "pharmacist" in low or "doctor" in low


async def test_the_doctor_is_asked_to_confirm_the_prescription_instead_of_the_app_guessing() -> None:
    text, _ = await report()
    assert "not clear enough to read" in text.lower()
