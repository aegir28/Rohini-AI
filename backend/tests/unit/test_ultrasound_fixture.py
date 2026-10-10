"""A readable synthetic ultrasound report reaches the final report with its findings, measurements and limits.

The text below is a made-up regression fixture, NOT a real patient and NOT evidence for any other case. Only the
model's answers are scripted; the exact-quote check, structuring, journey and report are the real code. Nothing here
is injected for other cases: the same pipeline is run on a different document in the second test."""

import json
from typing import Any

import pytest

from tests.docs_support import make_pdf
from tests.orch_support import DOC8, drive, make_rig
from tests.specialist_support import relaxed_reading_policy, specialist_responder

pytestmark = pytest.mark.anyio

ULTRASOUND = (
    "ABDOMINAL ULTRASOUND REPORT (SYNTHETIC TEST DOCUMENT)\n"
    "Study date: 12 March 2026\n"
    "Findings: A few small mobile echogenic foci with posterior acoustic shadowing are seen in the gallbladder.\n"
    "Gallbladder wall: 2 mm.\n"
    "Common bile duct: 4 mm.\n"
    "No pericholecystic fluid.\n"
    "Impression: Findings may be compatible with gallstones. Clinical correlation is required."
)
OTHER = (
    "CHEST X-RAY REPORT (SYNTHETIC TEST DOCUMENT)\n"
    "Study date: 03 February 2026\n"
    "Findings: The lungs are clear. The heart size is normal.\n"
    "Impression: No acute abnormality."
)


def fact(category: str, text: str, snippet: str, **extra: Any) -> dict[str, Any]:
    return {"category": category, "text": text, "confidence": "high", "page": 1, "snippet": snippet, **extra}


def ultrasound_facts() -> str:
    return json.dumps(
        {
            "facts": [
                fact(
                    "imaging_finding",
                    "Gallbladder: a few small mobile echogenic foci with posterior acoustic shadowing",
                    "A few small mobile echogenic foci with posterior acoustic shadowing are seen in the gallbladder",
                    date="12 March 2026",
                ),
                fact(
                    "measurement",
                    "Gallbladder wall thickness",
                    "Gallbladder wall: 2 mm",
                    value="2",
                    unit="mm",
                ),
                fact(
                    "measurement", "Common bile duct diameter", "Common bile duct: 4 mm", value="4", unit="mm"
                ),
                fact("imaging_finding", "No pericholecystic fluid", "No pericholecystic fluid"),
                fact(
                    "imaging_finding",
                    "Impression: findings may be compatible with gallstones; clinical correlation required",
                    "Findings may be compatible with gallstones. Clinical correlation is required",
                ),
            ]
        }
    )


def chest_facts() -> str:
    return json.dumps(
        {
            "facts": [
                fact(
                    "imaging_finding", "The lungs are clear", "The lungs are clear", date="03 February 2026"
                ),
                fact("imaging_finding", "Heart size normal", "The heart size is normal"),
                fact("imaging_finding", "No acute abnormality", "No acute abnormality"),
            ]
        }
    )


async def report_text(page: str, facts: str) -> tuple[str, dict[str, str]]:
    rig = await make_rig(
        responders={"FactsModelOutput": lambda request: facts} | specialist_responder(facts, DOC8),
        pdf=make_pdf([page]),
        policy=relaxed_reading_policy(plan="all_enabled"),
    )
    stages = await drive(rig)
    built = await rig.service.final_report(rig.run_id)
    assert built is not None, stages
    everything = " ".join(i.text for s in built.sections for i in s.items)
    return everything, stages


async def test_the_ultrasound_findings_measurements_and_impression_reach_the_final_report() -> None:
    text, _ = await report_text(ULTRASOUND, ultrasound_facts())
    low = text.lower()
    assert "echogenic foci" in low and "posterior acoustic shadowing" in low
    assert "2 mm" in low and "4 mm" in low
    assert "pericholecystic" in low
    assert "may be compatible with gallstones" in low
    # The impression stays a possibility: it is never turned into a confirmed diagnosis.
    assert "confirmed gallstones" not in low and "you have gallstones" not in low
    assert "clinical correlation" in low


async def test_the_same_pipeline_reports_a_different_document_from_its_own_contents() -> None:
    text, _ = await report_text(OTHER, chest_facts())
    low = text.lower()
    assert "lungs are clear" in low and "no acute abnormality" in low
    for ultrasound_only in ("gallbladder", "gallstones", "bile duct", "echogenic"):
        assert ultrasound_only not in low, "nothing from the other fixture is injected into this case"


async def test_a_detail_the_model_misquotes_is_left_out_and_counted_not_shown() -> None:
    bad = json.loads(ultrasound_facts())
    bad["facts"].append(fact("measurement", "Spleen length", "Spleen length: 15 cm", value="15", unit="cm"))
    text, _ = await report_text(ULTRASOUND, json.dumps(bad))
    assert "spleen" not in text.lower() and "15 cm" not in text.lower()
    assert "could not be matched word for word" in text.lower() or "left out" in text.lower()
