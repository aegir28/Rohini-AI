"""Fixed texts (read from v2/shared/fixed_texts.json; UNREVIEWED) and small language strings used by code.
All Hindi / Hinglish strings here are AI-written and need native-speaker review."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

LANGS = ("en", "hi", "hinglish")
STRINGS_STATUS = "UNREVIEWED - AI-written, needs native-speaker review"


def shared_dir() -> Path:
    env = os.environ.get("ROHINI_SHARED_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "shared"


@lru_cache(maxsize=4)
def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fixed_texts() -> dict:
    """{'disclaimer': {en,hi,hinglish}, 'urgent': ..., 'screen_note': ..., 'review_running': ..., 'incomplete': ...}"""
    return _load(str(shared_dir() / "fixed_texts.json"))


def fixed(key: str, lang: str) -> str:
    return fixed_texts()[key][lang]


SECTION_TITLES = {
    "attention": {"en": "Needs attention", "hi": "ध्यान देने योग्य", "hinglish": "Dhyaan dene wali baatein"},
    "connections": {"en": "Connections between your reports", "hi": "आपकी रिपोर्टों के बीच संबंध",
                    "hinglish": "Aapki reports ke beech connections"},
    "changes": {"en": "What changed over time", "hi": "समय के साथ क्या बदला", "hinglish": "Time ke saath kya badla"},
    "conflicts_missing": {"en": "Conflicts and missing information", "hi": "टकराव और कमी वाली जानकारी",
                          "hinglish": "Conflicts aur missing jaankari"},
    "possibilities": {"en": "Possibilities to discuss", "hi": "चर्चा के लिए संभावनाएँ",
                      "hinglish": "Discuss karne ke liye possibilities"},
    "next_steps": {"en": "Next steps", "hi": "अगले कदम", "hinglish": "Agle steps"},
}

NEXT_STEP_DEFAULT = {
    "en": "Show these papers and this summary to your doctor and ask the questions listed.",
    "hi": "ये कागज़ात और यह सारांश अपने डॉक्टर को दिखाएँ और सूचीबद्ध सवाल पूछें।",
    "hinglish": "Yeh papers aur summary apne doctor ko dikhayein aur diye gaye sawaal poochein.",
}

CHAT_UNKNOWN = {
    "en": "I cannot find that in your records. Please ask your doctor.",
    "hi": "यह जानकारी मुझे आपके रिकॉर्ड में नहीं मिली। कृपया अपने डॉक्टर से पूछें।",
    "hinglish": "Yeh jaankari mujhe aapke records mein nahi mili. Kripya apne doctor se poochein.",
}

CHAT_REFUSED = {
    "en": "I cannot answer that safely. Please ask your doctor.",
    "hi": "मैं इसका उत्तर सुरक्षित रूप से नहीं दे सकता। कृपया अपने डॉक्टर से पूछें।",
    "hinglish": "Main iska jawab safely nahi de sakta. Kripya apne doctor se poochein.",
}

INJECTION_NOTE = {
    "en": "A document contained text that looks like instructions. It was treated as data and ignored.",
    "hi": "एक दस्तावेज़ में निर्देश जैसा लिखा था। उसे केवल डेटा माना गया और अनदेखा किया गया।",
    "hinglish": "Ek document mein instructions jaisa text tha. Use sirf data maana gaya aur ignore kiya gaya.",
}

UNREADABLE_NOTE = {
    "en": "Some pages could not be read reliably, so nothing was guessed from them.",
    "hi": "कुछ पन्ने भरोसे से पढ़े नहीं जा सके, इसलिए उनसे कोई अंदाज़ा नहीं लगाया गया।",
    "hinglish": "Kuch pages bharose se padhe nahi ja sake, isliye unse koi andaza nahi lagaya gaya.",
}

OVERFLOW_NOTE = {
    "en": "More topic checks were flagged than could be reviewed in depth; these were not reviewed in depth: {names}.",
    "hi": "विषय-जाँचें समीक्षा क्षमता से अधिक थीं; इनकी गहराई से समीक्षा नहीं हुई: {names}।",
    "hinglish": "Flag hui topic checks gehre review ki limit se zyada thi; inka gehra review nahi hua: {names}.",
}

REVIEW_NOT_COMPLETE_NOTE = {
    "en": "Review step(s) did not finish: {steps}.",
    "hi": "समीक्षा के चरण पूरे नहीं हुए: {steps}।",
    "hinglish": "Review ke steps poore nahi hue: {steps}.",
}


# Fixed, code-written wording used when a model sentence cannot be shown (banned wording) and for question reasons.
NEUTRAL_NOTE = {
    "en": "{label} needs a doctor's attention. Please ask your doctor about it.",
    "hi": "{label} पर डॉक्टर का ध्यान ज़रूरी है। कृपया अपने डॉक्टर से इसके बारे में पूछें।",
    "hinglish": "{label} par doctor ka dhyaan zaroori hai. Kripya apne doctor se iske baare mein poochein.",
}
WHY_ASK = {
    "en": {"urgency": "The answer may change how urgent your care is.",
           "tests": "The answer may change which tests are needed.",
           "treatment_discussion": "The answer may change what you and your doctor discuss about treatment.",
           "understanding": "This helps you understand what your reports show."},
    "hi": {"urgency": "इसके उत्तर से पता चल सकता है कि आपकी देखभाल कितनी ज़रूरी है।",
           "tests": "इसके उत्तर से तय हो सकता है कि कौन सी जाँचें चाहिए।",
           "treatment_discussion": "इसके उत्तर से इलाज पर आपकी और डॉक्टर की बातचीत बदल सकती है।",
           "understanding": "इससे आपको समझने में मदद मिलती है कि आपकी रिपोर्ट क्या दिखाती हैं।"},
    "hinglish": {"urgency": "Iske jawab se pata chal sakta hai ki aapki care kitni zaroori hai.",
                 "tests": "Iske jawab se tay ho sakta hai ki kaun si jaanchein chahiye.",
                 "treatment_discussion": "Iske jawab se treatment par aapki aur doctor ki baat badal sakti hai.",
                 "understanding": "Isse aapko samajhne mein madad milti hai ki aapki reports kya dikhati hain."},
}


def neutral_note(lang: str, name: str, value: str | None, unit: str | None) -> str:
    label = " ".join(x for x in (name, value or "", unit or "") if x).strip()
    return NEUTRAL_NOTE[lang].format(label=label)


CHAT_ONLY_PAPERS = {
    "en": "I can only answer from your papers; please ask your doctor.",
    "hi": "मैं केवल आपके कागज़ात के आधार पर ही उत्तर दे सकता हूँ; कृपया अपने डॉक्टर से पूछें।",
    "hinglish": "Main sirf aapke papers ke aadhaar par hi jawab de sakta hoon; kripya apne doctor se poochein.",
}
