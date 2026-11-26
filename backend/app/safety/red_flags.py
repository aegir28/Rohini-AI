# ruff: noqa: E501  (pattern tables: one phrase list per line; Devanagari counts as many characters)
"""The safety gate: a deterministic, rule-based red-flag screen. No AI, no network, nothing stored.

It is a port of the frontend prototype's rules (`frontend/src/mocks/mock-api.ts`), kept identical by a
shared fixture that both test suites run (`backend/tests/fixtures/safety_cases.json`). It only decides
whether to stop and say "get urgent care now"; it never interprets, diagnoses or advises beyond that.

The text it reads is free text a person typed. It is NEVER logged, audited or returned in full: only the
short matched phrases come back, so the screen can show why it stopped.

Two rule sets: the English rules (shared fixture with the frontend) and the Hindi (Devanagari) and Hinglish
(Roman Hindi) rules, which are backend-only (`backend/tests/fixtures/safety_cases_indic.json`). The server runs
this screen itself when a case is created, so a client that skipped it cannot start a case with a red flag.
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Final, Literal

Category = Literal["cardiac", "stroke", "breathing", "bleeding", "self_harm"]

_RULES: Final[tuple[tuple[re.Pattern[str], Category], ...]] = (
    (re.compile(r"chest pain (right )?now|pain in (my )?chest (right )?now|crushing chest", re.I), "cardiac"),
    (re.compile(r"stroke|face (is )?drooping|slurred speech|sudden weakness", re.I), "stroke"),
    (
        re.compile(
            r"can'?t breathe|cannot breathe|breathless at rest|short of breath at rest|struggling to breathe",
            re.I,
        ),
        "breathing",
    ),
    (re.compile(r"heavy bleeding|bleeding (heavily|a lot)|won'?t stop bleeding", re.I), "bleeding"),
    (re.compile(r"suicid|kill myself|end my life|want to die|harm myself", re.I), "self_harm"),
)


def _fold(text: str) -> str:
    """NFC, lower case, the Devanagari nukta dropped (so ज़ = ज, ढ़ = ढ), spaces collapsed."""
    decomposed = unicodedata.normalize("NFD", text).replace("़", "")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", decomposed)).lower()


_GAP = r"[^.?!।]{0,30}"  # stays inside one sentence (the Hindi danda ends it too)
_NEAR = r"[^.?!।]{0,20}"


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile(_fold("|".join(parts)), re.I)


# Hindi and Hinglish. Conservative on purpose: pain and breathing need a present-tense marker (ho raha, abhi, hai),
# so "I had chest pain last year" does not stop anyone; self-harm and "will not stop bleeding" need none.
# Roman Hindi is spelled many ways, so common spellings are listed. This is a floor, not a triage:
# status draft, needs review by a native-speaker clinician (company/engineering/safety-fixes.md).
_INDIC_RULES: Final[tuple[tuple[re.Pattern[str], Category], ...]] = (
    (
        _rx(
            "आत्महत्या|aatmahatya|atmahatya",
            "मरना चाहत[ाी]|मर जाना चाहत[ाी]|मर जाऊं|मर जाऊँ|जान दे (?:दूं|दूँ|दूंगा|दूंगी)|जान देना चाहत[ाी]",
            "खुद को (?:खत्म|मार|नुकसान|चोट)|जीना नहीं चाहत[ाी]|जीने का मन नहीं|जिंदगी खत्म|ज़िंदगी खत्म",
            "marna chahta|marna chahti|mar jana chahta|mar jana chahti|mar jaun|mar jaaun|mar jaoon",
            "jaan de (?:dun|doon|dunga|dungi)|jaan dena chahta|jaan dena chahti|apni jaan le",
            "khud ko (?:khatam|maar|nuksan|chot|hurt)|jeena nahi[n]? chahta|jeena nahi[n]? chahti",
            "jeene ka (?:mann|man) nahi[n]?|zindagi khatam|jindagi khatam",
        ),
        "self_harm",
    ),
    (
        _rx(
            "(?:सीने|छाती) ?(?:में|का|की|मे) (?:[^ ]+ ){0,2}(?:दर्द|भारीपन|जकड़न)"
            + _GAP
            + "(?:हो रहा|हो रही|अभी|है)",
            "अभी" + _GAP + "(?:सीने|छाती)" + _GAP + "(?:दर्द|भारी)",
            "(?:seene|sine|seena|chhati|chati) ?(?:mein|me|main|ka|ki) (?:[a-z]+ ){0,2}(?:dard|bhaari|bhari|jakdan)"
            + _GAP
            + "(?:ho raha|ho rahi|abhi|hai\\b)",
            "abhi" + _GAP + "(?:seene|sine|chhati)" + _GAP + "(?:dard|bhaari|bhari)",
        ),
        "cardiac",
    ),
    (
        _rx(
            "चेहरा टेढ़ा|चेहरा टेढा|मुंह टेढ़ा|मुँह टेढ़ा|लकवा|ज़ुबान लड़खड़|जुबान लड़खड़",
            "अचानक" + _NEAR + "बोलने में|बोलने में" + _NEAR + "अचानक|अचानक" + _NEAR + "कमजोरी",
            "chehra tedha|muh tedha|munh tedha|face tedha|lakwa|laqwa|lakva|zubaan ladkhad|jubaan ladkhad",
            "achanak" + _NEAR + "bolne mein|bolne mein" + _NEAR + "achanak|achanak" + _NEAR + "kamzori",
        ),
        "stroke",
    ),
    (
        _rx(
            "(?:सांस|साँस) नहीं (?:ले पा|आ रही|आ रहा)",
            "(?:सांस|साँस) लेने में(?: बहुत| काफी)? (?:तकलीफ|दिक्कत|परेशानी)",
            "दम घुट रहा|(?:सांस|साँस) फूल रही|(?:सांस|साँस) फूल रहा",
            "(?:saans|sans) nahi[n]? (?:le pa|aa raha|aa rahi)",
            "saans lene (?:mein|me) (?:bahut |kaafi )?(?:takleef|dikkat|pareshani)",
            "dam ghut raha|dam ghut rahi|(?:saans|sans) phool (?:raha|rahi)",
        ),
        "breathing",
    ),
    (
        _rx(
            "खून (?:नहीं रुक|बहुत बह|बह रहा|ज्यादा बह)|बहुत (?:ज्यादा )?खून|ज्यादा खून बह",
            "(?:khoon|khun) nahi[n]? ruk|(?:khoon|khun) (?:bahut|zyada|jyada) beh|bahut (?:zyada |jyada )?khoon",
        ),
        "bleeding",
    ),
)

# The checkboxes the form shows, mapped to a category.
_SYMPTOM_CATEGORY: Final[dict[str, Category]] = {
    "chest_pain_now": "cardiac",
    "stroke_signs": "stroke",
    "breathless_rest": "breathing",
    "heavy_bleeding": "bleeding",
    "self_harm": "self_harm",
}
_MAX_MATCH_LENGTH = 60


@dataclass(frozen=True, slots=True)
class SafetyResult:
    red_flag: bool
    matched: list[str]
    category: Category | None


def check(text: str, current_symptoms: list[str]) -> SafetyResult:
    matched: list[str] = []
    category: Category | None = None
    for symptom in current_symptoms:
        # Only the known checkbox keys are echoed back, never arbitrary client text.
        if symptom in _SYMPTOM_CATEGORY:
            matched.append(symptom)
            category = category or _SYMPTOM_CATEGORY[symptom]
    for pattern, rule_category in _RULES:
        hit = pattern.search(text)
        if hit:
            matched.append(hit.group(0)[:_MAX_MATCH_LENGTH])
            category = category or rule_category
    folded = _fold(text)
    indic_self_harm = False
    for pattern, rule_category in _INDIC_RULES:
        hit = pattern.search(folded)
        if hit:
            matched.append(hit.group(0)[:_MAX_MATCH_LENGTH])
            category = category or rule_category
            indic_self_harm = indic_self_harm or rule_category == "self_harm"
    if indic_self_harm:  # thoughts of self-harm outrank every other category in Hindi / Hinglish text
        category = "self_harm"
    return SafetyResult(red_flag=bool(matched), matched=matched, category=category)
