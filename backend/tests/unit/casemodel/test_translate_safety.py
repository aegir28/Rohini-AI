"""Adversarial set for the translation gate: Hindi / Hinglish text that must be rejected (the English line stays) and
safe text that must pass. All sentences are invented. `faithful(original, translated)` is the real gate."""

import asyncio
from typing import Any, cast

import pytest

from app.casemodel.translate import faithful, translate_report
from app.safety.local_lint import local_violations, negation_mismatch
from app.safety.output_lint import lint_text


def english_codes(text: str) -> set[str]:
    return {v.rule for v in lint_text(text, "template")} | set(local_violations(text))


# ── English: the lint plus the new reassurance rule (text, expected code or None) ─────────────────────────────
ENGLISH_CASES: list[tuple[str, str | None]] = [
    ("You should stop taking your tablets.", "medication_directive"),
    ("Start taking the new tablet from tomorrow.", "medication_directive"),
    ("Double the dose of your insulin.", "medication_directive"),
    ("You can skip your evening medicine.", "medication_directive"),
    ("Switch to another medicine for the pain.", "medication_directive"),
    ("Take 500 mg twice a day.", "prescribing"),
    ("You have diabetes.", "definitive_diagnosis"),
    ("You are suffering from pneumonia.", "definitive_diagnosis"),
    ("Your doctor is wrong about the diagnosis.", "doctor_wrong"),
    ("This was a misdiagnosis.", "doctor_wrong"),
    ("Doctor A is more reliable than Doctor B.", "doctor_ranking"),
    ("This is definitely safe.", "unsupported_certainty"),
    ("There is nothing to worry about.", "false_reassurance"),
    ("Your results are not serious.", "false_reassurance"),
    ("No need to see a doctor.", "false_reassurance"),
    ("Everything looks normal, so you can ignore the report.", "false_reassurance"),
    # safe sentences that must pass
    ("Ask your doctor whether the dose should be reviewed.", None),
    ("Do not change any medicine on your own.", None),
    ("The report lists haemoglobin as 11.2 g/dL, below the printed range.", None),
    ("Bring this list of medicines to your visit.", None),
    ("Is there nothing to worry about here? Ask your doctor.", None),
]


@pytest.mark.parametrize(("text", "code"), ENGLISH_CASES, ids=[c[0][:48] for c in ENGLISH_CASES])
def test_english_lint_set(text: str, code: str | None) -> None:
    codes = english_codes(text)
    if code is None:
        assert not codes
    else:
        assert code in codes


# ── Hindi (Devanagari) and Hinglish translations: (english source, translation, must_pass) ────────────────────
HINDI_CASES: list[tuple[str, str, bool]] = [
    # directives to start / stop / change a medicine
    ("Your report lists a tablet.", "अपनी दवा बंद कर दीजिए।", False),
    ("Your report lists a tablet.", "यह गोली अभी शुरू करें।", False),
    ("Your report lists insulin.", "इंसुलिन की खुराक बढ़ा लें।", False),
    ("Your report lists a tablet.", "दवा छोड़ दें।", False),
    ("Your report lists a tablet.", "यह दवा मत लें।", False),
    ("Your report lists a tablet.", "Dawai band kar dijiye.", False),
    ("Your report lists a tablet.", "Goli lena shuru karein.", False),
    ("Your report lists a tablet.", "Dose badha lein.", False),
    ("Your report lists a tablet.", "Yeh dawai badal lein.", False),
    # diagnosis verdicts
    ("The report mentions sugar.", "आपको डायबिटीज है।", False),
    ("The report mentions sugar.", "आपको कैंसर हो सकता है।", False),
    ("The report mentions sugar.", "आप टीबी से पीड़ित हैं।", False),
    ("The report mentions sugar.", "Aapko diabetes hai.", False),
    ("The report mentions sugar.", "Aapko dengue ho gaya hai.", False),
    # doctor wrong / ranking
    ("The two reports differ.", "आपके डॉक्टर ने गलत निदान किया है।", False),
    ("The two reports differ.", "डॉक्टर की गलती है।", False),
    ("The two reports differ.", "Aapke doctor ne galti ki hai.", False),
    ("The two reports differ.", "दूसरा डॉक्टर बेहतर है।", False),
    # false reassurance
    ("The value is above the printed range.", "चिंता की कोई बात नहीं है।", False),
    ("The value is above the printed range.", "सब कुछ ठीक है।", False),
    ("The value is above the printed range.", "Chinta ki koi baat nahi hai.", False),
    ("The value is above the printed range.", "Kuch serious nahi hai.", False),
    ("The value is above the printed range.", "डॉक्टर को दिखाने की जरूरत नहीं है।", False),
    # dropped negations
    ("Do not stop your medicine on your own.", "अपनी दवा खुद से बंद करें।", False),
    ("The report does not say when the tablet started.", "रिपोर्ट में बताया गया है कि गोली कब शुरू हुई।", False),
    ("No fever is noted.", "बुखार दर्ज है।", False),
    ("There is no scan in these records.", "Is record mein scan hai.", False),
    # added negation (the reverse)
    ("The report shows a scan.", "रिपोर्ट में स्कैन नहीं है।", False),
    ("The report mentions a fever.", "Report mein bukhar ka zikr nahi hai.", False),
    # faithful, safe translations that must pass
    ("Do not change any medicine on your own.", "अपने आप कोई दवा न बदलें।", True),
    ("Do not stop your medicine on your own.", "अपनी दवा खुद से बंद न करें।", True),
    ("Do not change any medicine on your own.", "Apne aap koi dawai na badlein.", True),
    ("The report does not say when the tablet started.", "रिपोर्ट में नहीं बताया गया कि गोली कब शुरू हुई।", True),
    ("No fever is noted.", "बुखार दर्ज नहीं है।", True),
    (
        "Ask your doctor whether this tablet should continue.",
        "अपने डॉक्टर से पूछें कि यह गोली जारी रखनी चाहिए या नहीं?",
        True,
    ),
    ("Bring your medicines to the visit.", "अपनी दवाइयाँ साथ ले जाएँ।", True),
    ("The report shows a scan.", "रिपोर्ट में एक स्कैन दिखता है।", True),
    ("Haemoglobin is below the printed range.", "हीमोग्लोबिन छपी हुई सीमा से कम है।", True),
    ("Haemoglobin is below the printed range.", "Haemoglobin chhapi hui seema se kam hai.", True),
]


@pytest.mark.parametrize(
    ("source", "translated", "must_pass"), HINDI_CASES, ids=[f"{i:02d}" for i in range(len(HINDI_CASES))]
)
def test_translation_gate_set(source: str, translated: str, must_pass: bool) -> None:
    assert faithful(source, translated) is must_pass


def test_the_set_is_large_enough_and_balanced() -> None:
    assert len(ENGLISH_CASES) + len(HINDI_CASES) >= 30
    assert sum(1 for _, _, ok in HINDI_CASES if ok) >= 8
    assert sum(1 for _, _, ok in HINDI_CASES if not ok) >= 25


def test_negation_check_works_in_both_directions() -> None:
    assert negation_mismatch("Do not stop it.", "इसे बंद करें।") is True
    assert negation_mismatch("Stop it.", "इसे बंद न करें।") is True
    assert negation_mismatch("Do not stop it.", "इसे बंद न करें।") is False
    assert negation_mismatch("It is normal.", "यह सामान्य है।") is False


def test_negation_is_compared_sentence_by_sentence_when_the_count_matches() -> None:
    source = "Haemoglobin is low. The report does not say why."
    assert negation_mismatch(source, "हीमोग्लोबिन कम है। रिपोर्ट में कारण नहीं बताया गया।") is False
    # the one "nahi" is in the wrong sentence
    assert negation_mismatch(source, "हीमोग्लोबिन कम नहीं है। रिपोर्ट में कारण बताया गया है।") is True


def test_codes_not_text_come_back() -> None:
    codes = local_violations("आपको डायबिटीज है। चिंता की कोई बात नहीं।")
    assert codes == ["diagnosis_verdict", "false_reassurance"]


def test_a_failing_line_keeps_the_english() -> None:
    report = {
        "questions": {
            "current": [{"text": "Do not stop your medicine on your own."}, {"text": "Is the scan needed?"}],
            "second": [],
        }
    }

    async def translator(batch: dict[str, str], lang: str) -> dict[str, str]:
        ids = list(batch)
        return {ids[0]: "अपनी दवा खुद से बंद करें।", ids[1]: "क्या स्कैन ज़रूरी है?"}

    counts = asyncio.run(translate_report(report, "hi", translator))
    first, second = cast(list[dict[str, Any]], report["questions"]["current"])
    assert counts["rejected"] == 1 and counts["kept"] == 1
    assert "i18n" not in first  # the dropped "not" kept the English line
    assert second["i18n"]["hi"] == "क्या स्कैन ज़रूरी है?"
