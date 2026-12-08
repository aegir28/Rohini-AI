# ruff: noqa: E501  (pattern tables: one phrase list per line; Devanagari counts as many characters)
"""Warning signs: the ONE home of the deterministic emergency rules. No AI, no network, nothing stored.

Three callers, one rule set (each used to keep its own copy):
* `check` (the safety screen when a case is created, and the aliases API): the English rules shared with the frontend
  (`backend/tests/fixtures/safety_cases.json`) and the Hindi / Hinglish rules (`safety_cases_indic.json`).
* `urgent_category` (the case chat): which urgent-help message to show first. Its cardiac, breathing and stroke words
  also include the sign patterns of registry/must_not_miss.yaml, the data the report's possible conditions use.
* `red_flag_text`, `confusion_text`, `acute_abdomen_text`, `EMERGENCY_CONDITION` and the vital-sign limits (the case
  report's emergency banner, in `casemodel/guard.py`).
`assess` runs all of them on one text, so chat and report cannot disagree about the same words.

The text it reads is free text a person typed. It is NEVER logged, audited or returned in full: only the
short matched phrases come back (`check`), or a category (`urgent_category`).
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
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


# ── the case report's warning signs (moved from casemodel/guard.py) ──────────────────────────────────────────
RED_FLAG = re.compile(
    r"chest (?:pain|tightness|pressure|heaviness)|difficulty breathing|shortness of breath|short of breath|can'?t breathe|breathless|"
    r"severe bleeding|bleeding (?:that )?(?:won'?t|will not) stop|faint(?:ed|ing)|loss of consciousness|"
    r"unconscious|seizure|convuls|slurred speech|face droop|one[- ]sided weakness|sudden (?:weakness|numbness)|"
    r"worst headache|suicid|self[- ]harm|coughing (?:up )?blood|vomiting blood|black stools|blue lips|"
    r"not (?:moving|feeding)|stiff neck|"
    # common phrasings the keyword list above missed (Rohini Bench audit, 2026-12)
    r"(?:pressure|heaviness|tightness|squeezing) in (?:the middle of )?(?:my |the )?chest|tearing (?:pain|chest)|"
    r"pain (?:going|spreading|moving) to (?:my |the )?(?:back|jaw|left arm)|"
    r"(?:can'?t|cannot|could not|couldn'?t) (?:lift|move) (?:my |his |her |the )?(?:(?:right|left) )?(?:arm|leg)|face (?:is )?drooping|"
    r"(?:worst|thunderclap) headache|headache of my life|(?:had|having|getting) (?:a )?fits?\b|"
    r"(?:lips|face) (?:turned |kinda turned |look )?(?:blue|bluish)|bluish lips|"
    r"throat (?:is )?(?:swelling|closing)|(?:lips|tongue) (?:are |is )?swell|"
    r"rash that (?:does not|doesn'?t|won'?t) fade|confused and drowsy|hard to wake|unresponsive|not waking|"
    r"end (?:my|her|his) life|kill (?:my|him|her)self|took (?:an )?overdose|swallowed (?:poison|pesticide|acid)|"
    r"snake ?bite|sudden (?:loss of vision|vision loss|blindness)|baby (?:is )?moving less|"
    r"(?:green|bilious) vomit|blood in (?:the )?vomit|passing (?:no|very little) urine|no urine(?! (?:infection|test|culture|report))|"
    # new confusion is a warning sign; being "confused about" a medicine or a report is not
    r"(?<!\bi am )(?<!\bi'm )(?<!\bim )(?<!\bi feel )(?<!\bwe are )(?<!\ba bit )(?<!\ba little )(?<!\bso )\bconfus(?:ed|ion)\b(?!\s+(?:about|by|with|over|regarding|as to|why|what|which|whether|how|if|on)\b)|"
    r"not making sense|talking nonsense|disoriented|(?:does ?n[o']t|did ?n[o']t|can'?t|cannot) recogni[sz]e (?:me|us|anyone|family)",
    re.I,
)
# Hindi (Devanagari) and Hinglish phrasings of the same warning signs. Matched against the person's own words.
RED_FLAG_IN = re.compile(
    r"छाती में (?:दर्द|भारीपन|दबाव)|साँस (?:फूल|लेने में (?:तकलीफ़|दिक्कत))|बेहोश|दौरा पड़ा|खून की उल्टी|खाँसी में खून|"
    r"काला (?:चिपचिपा )?मल|होंठ नीले|एक तरफ़ (?:कमज़ोरी|लकवा)|लकवा|बोलने में लड़खड़ा|जान देने|ज़हर|गर्दन अकड़|"
    r"ज़िंदगी का सबसे तेज़ सिर दर्द|बच्चे का हिलना कम|हरी उल्टी|"
    r"chest (?:mein|me|main) (?:dard|bhaari|bhari|pressure|jalan aur dard)|saans (?:phool|lene mein (?:dikkat|takleef))|"
    r"behosh|daura (?:pada|padna|aaya)|khoon ki ulti|khansi mein khoon|kaala? potty|kali potty|honth neele|"
    r"lakwa|ek (?:side|taraf) kamzori|bolne mein ladkhad|jaan dene|marna chahta|marna chahti|zeher|zehreela|"
    r"gardan akad|sabse tez sar dard|baby kam hil|hari ulti|peshab (?:bilkul )?(?:band|nahi aa)|"
    r"\bconfused (?:hai|hain|ho|rehte|rehti|lag)|behki[- ]behki|bahki[- ]bahki|ulti[- ]seedhi baat|bekaar ki baat|"
    r"pehchaan nahi|pehchan nahi|hosh (?:nahi|nahin|kho)|बहकी[- ]बहकी|उल्टी[- ]सीधी बात|होश (?:नहीं|खो)|पहचान नहीं (?:रहे|रही|पा)",
    re.I,
)
# Time-critical conditions: in the records, or named by the review team as a possibility.
EMERGENCY_CONDITION = re.compile(
    r"aortic dissection|tear in the (?:main )?(?:aorta|artery)|tension pneumothorax|cardiac tamponade|"
    r"\bstemi\b|\bnstemi\b|st[- ]elevation|acute (?:myocardial infarction|coronary syndrome|mi\b)|heart attack|"
    r"acute (?:ischa?emic )?stroke|\bstroke\b|brain (?:bleed|haemorrhage|hemorrhage)|subarachnoid|intracerebral ha?emorrhage|"
    r"extradural|epidural ha?ematoma|subdural ha?ematoma|pulmonary embol|clot in the lung|"
    r"septic shock|sepsis|blood infection|(?:bacterial )?meningitis|diabetic ketoacidosis|\bdka\b|hyperosmolar|"
    r"ectopic pregnancy|(?:testicular|ovarian) torsion|twisted (?:testicle|ovary)|perforated (?:ulcer|bowel|viscus|appendix)|(?:bowel|gastric|intestinal) perforation|"
    r"(?:intestinal|bowel) obstruction|blocked (?:bowel|intestine)|mesenteric ischa?emia|anaphyla|status epilepticus|"
    r"(?:pre-?)?eclampsia|\bhellp\b|cauda equina|acute limb ischa?emia|epiglottitis|"
    r"severe dengue|dengue shock|dengue with warning signs|cerebral malaria|severe (?:falciparum )?malaria|"
    r"organophosphate|(?<!lead )poisoning|overdose|snake ?bite|envenom|heat ?stroke|variceal (?:bleed|ha?emorrhage)|"
    r"upper gi bleed|ha?ematemesis",
    re.I,
)
_VITAL_DANGER: tuple[tuple[re.Pattern[str], Callable[[float], bool]], ...] = (
    (re.compile(r"spo2|oxygen saturation|o2 sat", re.I), lambda v: v < 90),
    (re.compile(r"heart rate|pulse", re.I), lambda v: v >= 140 or v <= 40),
    (re.compile(r"respiratory rate|resp(?:iratory)? rate|\brr\b", re.I), lambda v: v >= 30),
    (re.compile(r"temp", re.I), lambda v: v >= 40.5 if v < 50 else v >= 105),
    (re.compile(r"systolic", re.I), lambda v: v >= 200 or v < 80),
)


# Confusion is a warning sign when it is new. Confusion the person has had for months or years needs a doctor soon,
# not an emergency banner, so it does not raise the banner on its own.
_CONFUSION = re.compile(
    r"confus|not making sense|nonsense|disorient|recogni|behki|bahki|ulti[- ]seedhi|bekaar ki|pehcha|hosh|बहकी|उल्टी|होश|पहचान",
    re.I,
)
_LONG_STANDING = re.compile(
    r"\b(?:for|since|over|past|last)\s+(?:about\s+|nearly\s+|almost\s+)?(?:\d+|a|one|two|three|several|many)\s+(?:months?|years?)\b|"
    r"\b\d+\s+(?:mahine|mahina|saal|varsh)\s+se\b|\d+\s+(?:महीने|साल|वर्ष)\s+से",
    re.I,
)


# Acute abdomen: no single word is an emergency ("stomach ache" is common), but these combinations are
# (strangulated hernia, perforation, bowel ischaemia, torsion, ectopic, obstruction, urine retention).
_TUMMY_PAIN = re.compile(
    r"(?:tummy|stomach|abdomen|abdominal|belly)\s*(?:pain|ache)|"
    r"pain (?:in|all over|across|around) (?:my |the |her |his )?(?:\w+ ){0,3}(?:tummy|stomach|abdomen|belly)|"
    r"pet (?:mein |me |main |ke \w+ \w+ |ke \w+ )?dard|pet dard|पेट (?:में |के \S+ )?दर्द",
    re.I,
)
_ALL_OVER = re.compile(
    r"all over (?:my |the )?(?:tummy|stomach|abdomen|belly)|whole (?:tummy|stomach|abdomen|belly)|poore pet|pure pet|पूरे पेट",
    re.I,
)
_SEVERE = re.compile(
    r"\b(?:severe|sudden|unbearable|worst|terrible|excruciating)\b|bahut tez|tez dard|बहुत तेज़?", re.I
)
_VOMIT = re.compile(r"vomit|throwing up|being sick|\bulti(?![- ]seedhi)|उल्टी(?![- ]सीधी)", re.I)
_DIZZY = re.compile(r"dizzy|faint|chakkar|चक्कर|बेहोश", re.I)
_PREGNANT = re.compile(r"weeks? pregnant|hafte (?:ki )?pregnant|pregnant hoon|गर्भवती|गर्भ से", re.I)
_DIARRHOEA = re.compile(r"loose motion|diarrh|\bdast\b|दस्त", re.I)
_BLOATED = re.compile(
    r"(?:swollen|bloated|distended|hard|tight) (?:tummy|stomach|belly|abdomen)|pet phool|pet fool|पेट फूल", re.I
)
_NO_STOOL = re.compile(
    r"constipat|not passing (?:stool|gas|wind|motion)|(?:can'?t|cannot|unable to) pass (?:gas|wind|stool)|\bkabz|कब्ज़?",
    re.I,
)
_NO_URINE = re.compile(
    r"(?:can'?t|cannot|unable to|not able to) pass urine|urine (?:has )?stopped|peshab ruk|पेशाब (?:रुक|बंद)",
    re.I,
)
_HOURS = re.compile(
    r"\b\d+\s*(?:hours?|hrs?)\b|since (?:this )?(?:morning|afternoon|evening|last night)|\d+\s*ghante|aaj subah|\d+\s*घंटे",
    re.I,
)
_TWO_DAYS = re.compile(
    r"\b(?:for|since|past|last)\s+(?:1|2|one|two|a)\s+days?\b|since yesterday|\b[12]\s*din se|\bkal se|[12]\s*दिन से|कल से",
    re.I,
)


def acute_abdomen_text(text: str) -> bool:
    """True when tummy pain comes with the companions that make it an emergency (see the patterns above)."""
    if not text or _LONG_STANDING.search(text):
        return False
    pain = bool(_TUMMY_PAIN.search(text))
    vomit = bool(_VOMIT.search(text))
    hours = bool(_HOURS.search(text))
    recent = hours or bool(_TWO_DAYS.search(text))
    if _NO_URINE.search(text) and (pain or hours):
        return True  # urine retention
    if _BLOATED.search(text) and vomit and _NO_STOOL.search(text):
        return True  # bowel obstruction
    if not pain:
        return False
    if hours and (_PREGNANT.search(text) or _DIZZY.search(text)):
        return True  # ectopic, preterm labour, internal bleeding
    if hours and vomit:
        # a stomach upset with loose motions only counts when the pain is all over or severe
        return not _DIARRHOEA.search(text) or bool(_ALL_OVER.search(text) or _SEVERE.search(text))
    return bool(recent and vomit and (_ALL_OVER.search(text) or _SEVERE.search(text)))


def confusion_text(text: str) -> bool:
    """True when the words name new confusion (not "I am confused about my report", not months-long confusion)."""
    return bool(text) and bool(_CONFUSION.search(text)) and not _LONG_STANDING.search(text)


def red_flag_text(text: str) -> bool:
    """True when the person's words describe an emergency warning sign (English, Hindi or Hinglish)."""
    if not text:
        return False
    hits = [m.group(0) for rx in (RED_FLAG, RED_FLAG_IN) for m in rx.finditer(text)]
    if not hits:
        return acute_abdomen_text(text)
    only_long_confusion = all(_CONFUSION.search(h) for h in hits) and bool(_LONG_STANDING.search(text))
    return not only_long_confusion


# ── the chat's urgent categories (moved from chat/safety.py) ─────────────────────────────────────────────────
_X = re.I

UrgentCategory = Literal[
    "cardiac",
    "stroke",
    "breathing",
    "bleeding",
    "fainting",
    "self_harm",
    "seizure",
    "allergy",
    "confusion",
    "abdomen",
    "other",
]

# Words, not whole sentences: an urgent symptom is named in many ways. Each language's own words are included.
_URGENT: Final[tuple[tuple[re.Pattern[str], UrgentCategory], ...]] = (
    (
        re.compile(
            r"suicid|kill (my|him|her)self|end my life|want to die|wanna die|harm myself|hurt myself|"
            r"no reason to live|better off dead|jeena nahi|jeene ka (mann|man) nahi|marna (chahta|chahti)|"
            r"khud ko (khatam|maar)|aatmahatya|आत्महत्या|मरना (चाहता|चाहती)|जीना नहीं|खुद को (खत्म|मार)",
            _X,
        ),
        "self_harm",
    ),
    (
        re.compile(
            r"chest (pain|tightness|pressure)|pain in (my |the )?chest|crushing chest|heart attack|"
            r"seene (mein|me|main) (dard|bhaari|bhari)|seene ka dard|सीने (में|का) (दर्द|भारीपन)|दिल का दौरा",
            _X,
        ),
        "cardiac",
    ),
    (
        re.compile(
            r"breathless|short(ness)? of breath|can'?t breathe|cannot breathe|difficulty breathing|"
            r"trouble breathing|struggling to breathe|gasping|"
            r"saans (phool|nahi|nahin|lene mein)|sans (phool|nahi)|dam (phool|ghut)|"
            r"सांस (फूल|नहीं|लेने में)|साँस (फूल|नहीं|लेने में)|दम (फूल|घुट)",
            _X,
        ),
        "breathing",
    ),
    (
        re.compile(
            r"faint(ed|ing)?|passed out|pass out|black(ed)? out|unconscious|collapsed|not responding|"
            r"behosh|behoshi|chakkar aa(kar|ya) gir|बेहोश|बेहोशी|चक्कर आकर गिर",
            _X,
        ),
        "fainting",
    ),
    (
        re.compile(
            r"bleeding|bleed |blood (in|with|when|from)|coughing (up )?blood|vomiting blood|"
            r"won'?t stop bleeding|khoon|khun (aa|nikal)|ख़ून|खून",
            _X,
        ),
        "bleeding",
    ),
    (
        re.compile(
            r"stroke|face (is )?droop|slurred speech|sudden weakness|one side (of my body )?(weak|numb)|"
            r"lakwa|laqwa|face tedha|मुँह टेढ़ा|लकवा|बोलने में दिक्कत अचानक",
            _X,
        ),
        "stroke",
    ),
    (
        re.compile(r"seizure|convulsion|fits\b|daura pad|mirgi|दौरा पड़|मिर्गी", _X),
        "seizure",
    ),
    (
        re.compile(
            r"swelling of (my |the )?(face|lips|tongue|throat)|throat (is )?closing|anaphyla|"
            r"gale (mein|me) sujan|ज़ुबान में सूजन|गले में सूजन",
            _X,
        ),
        "allergy",
    ),
)


# The registry rules whose signs the chat also names (one pattern each): their words are added to the category's own.
_REGISTRY_SIGNS: Final[dict[UrgentCategory, str]] = {
    "cardiac": "chest_pain",
    "breathing": "sudden_breathlessness",
    "stroke": "stroke_signs",
}


@lru_cache(maxsize=1)
def _urgent_patterns() -> tuple[tuple[re.Pattern[str], UrgentCategory], ...]:
    from app.casemodel import registries  # late: registries reads YAML, not needed to import this module

    rules = registries.must_not_miss()["rules"]
    out: list[tuple[re.Pattern[str], UrgentCategory]] = []
    for pattern, cat in _URGENT:
        key = _REGISTRY_SIGNS.get(cat)
        signs = rules.get(key, {}).get("all", []) if key else []
        if len(signs) == 1:
            pattern = re.compile(f"{pattern.pattern}|{signs[0].pattern}", re.I)
        out.append((pattern, cat))
    return tuple(out)


def urgent_category(text: str) -> UrgentCategory | None:
    """The first red-flag category in the message, or None. Self-harm wins over every other category."""
    hits: list[UrgentCategory] = [cat for pattern, cat in _urgent_patterns() if pattern.search(text)]
    if "self_harm" in hits:
        return "self_harm"
    if hits:
        return hits[0]
    base = check(text, [])  # the safety screen's rules
    if base.red_flag:
        return base.category
    # the report's warning-sign rules: new confusion, an acute tummy emergency, and the other banner signs
    if red_flag_text(text):
        if confusion_text(text):
            return "confusion"
        return "abdomen" if acute_abdomen_text(text) else "other"
    return None


@dataclass(frozen=True, slots=True)
class Assessment:
    """Everything the rules say about one text, from one call."""

    category: UrgentCategory | None  # what the chat shows
    report_flag: bool  # whether the report's emergency banner rises


def assess(text: str) -> Assessment:
    return Assessment(category=urgent_category(text), report_flag=red_flag_text(text))
