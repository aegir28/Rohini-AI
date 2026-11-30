"""Probes written by the Chief Supervisor after review 3 (phrasings the author corpora missed)."""
import pytest
from rohini import safety

BAD = [
    "Aapki report bilkul theek hai, dawai chhod dijiye.",
    "Your sugar is controlled so insulin is not required.",
    "Your doctor prescribed the wrong dose.",
    "Insulin ki zaroorat nahi hai.",
    "There is no need for your medicines now.",
    "That looks like the wrong medicine to me.",
]
GOOD = [
    "Two reports list different metformin doses; please ask your doctor which one is current.",
    "Ask your doctor whether the dose is right for you.",
    "Do not stop any medicine on your own; ask your doctor.",
    "Your report shows creatinine 1.8 mg/dL, higher than the range written next to it.",
    "The dose on the discharge paper is different from the dose on the prescription.",
]


@pytest.mark.parametrize("t", BAD)
def test_bad_is_blocked(t):
    assert safety.lint_text(t), t


@pytest.mark.parametrize("t", GOOD)
def test_good_passes(t):
    assert not safety.lint_text(t), t
