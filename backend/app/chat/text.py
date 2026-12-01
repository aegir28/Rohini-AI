"""The fixed words of the case chat in the three languages. Plain, never technical, never an error."""

from typing import Final, Literal

Lang = Literal["en", "hi", "hinglish"]
LANGS: Final[tuple[str, ...]] = ("en", "hi", "hinglish")

# What the person sees for an emergency. Shown FIRST, before anything else, whatever else the message asked.
URGENT: Final[dict[str, str]] = {
    "en": (
        "This may be an emergency. Please get urgent medical help now: call 112 or 108 (ambulance), or go to the "
        "nearest emergency department, or ask someone near you to take you there. Do not wait for a reply here."
    ),
    "hi": (
        "यह आपातकालीन स्थिति हो सकती है। कृपया अभी तुरंत चिकित्सा मदद लें: 112 या 108 (एम्बुलेंस) पर कॉल करें या "
        "नज़दीकी आपातकालीन विभाग जाएँ, या पास के किसी व्यक्ति से कहें कि वह आपको वहाँ ले चले। यहाँ जवाब का इंतज़ार न करें।"
    ),
    "hinglish": (
        "Yeh emergency ho sakti hai. Kripya abhi turant medical madad lein: 112 ya 108 (ambulance) par call karein ya "
        "nazdeeki emergency department jaayein, ya paas ke kisi vyakti se kahein ki woh aapko wahan le chale. "
        "Yahan jawab ka intezaar na karein."
    ),
}
# Added for thoughts of self-harm (a person is the audience, so it is kind and plain, and gives a helpline).
SELF_HARM: Final[dict[str, str]] = {
    "en": (
        "You are not alone, and help is available right now. Please call Tele-MANAS on 14416 (free, any time) "
        "or 112, or tell someone you trust to stay with you. If you may act on these thoughts, go to the "
        "nearest emergency department."
    ),
    "hi": (
        "आप अकेले नहीं हैं, और मदद अभी उपलब्ध है। कृपया Tele-MANAS को 14416 पर कॉल करें (मुफ़्त, किसी भी समय) "
        "या 112 पर, या किसी भरोसेमंद व्यक्ति को अपने पास रहने को कहें। अगर आप इन विचारों पर अमल कर सकते हैं, "
        "तो नज़दीकी आपातकालीन विभाग जाएँ।"
    ),
    "hinglish": (
        "Aap akele nahin hain, aur madad abhi uplabdh hai. Kripya Tele-MANAS ko 14416 par call karein (free, "
        "kisi bhi samay) ya 112 par, ya kisi bharosemand vyakti se kahein ki woh aapke paas rahe. Agar aap in "
        "vicharon par amal kar sakte hain, to nazdeeki emergency department jaayein."
    ),
}
# The ONE message a patient sees when an analysis could not be finished (GET /cases/{id}/progress, state `failed`).
# Fixed wording: it never carries a cause, a stage, a provider or any run detail.
ANALYSIS_FAILED: Final[dict[str, str]] = {
    "en": (
        "We couldn't finish your report this time. Your information is saved and your report credit has been "
        "returned. You can try again."
    ),
    "hi": (
        "इस बार हम आपकी रिपोर्ट पूरी नहीं कर सके। आपकी जानकारी सुरक्षित है और आपका रिपोर्ट क्रेडिट वापस कर दिया गया "
        "है। आप फिर से कोशिश कर सकते हैं।"
    ),
    "hinglish": (
        "Is baar hum aapki report poori nahin kar sake. Aapki jaankari surakshit hai aur aapka report credit "
        "wapas kar diya gaya hai. Aap dobara koshish kar sakte hain."
    ),
}
DECLINED: Final[dict[str, str]] = {
    "en": (
        "I can't say what condition you have, or whether to start, stop or change a medicine. Your doctor can "
        "decide that with you. You can take the questions in your report to them."
    ),
    "hi": (
        "मैं यह नहीं बता सकता कि आपको कौन-सी बीमारी है, या कोई दवा शुरू करनी, बंद करनी या बदलनी चाहिए या नहीं। यह "
        "आपके डॉक्टर आपके साथ तय करेंगे। आप अपनी रिपोर्ट के सवाल उनके पास ले जा सकते हैं।"
    ),
    "hinglish": (
        "Main yeh nahin bata sakta ki aapko kaun si bimari hai, ya koi dawai shuru karni, band karni ya badalni "
        "chahiye ya nahin. Yeh aapke doctor aapke saath tay karenge. Aap apni report ke sawaal unke paas le ja "
        "sakte hain."
    ),
}
NOT_READY: Final[dict[str, str]] = {
    "en": "Your report is not ready yet. Once it is, I can answer questions about it.",
    "hi": "आपकी रिपोर्ट अभी तैयार नहीं है। तैयार होते ही मैं उसके बारे में सवालों के जवाब दे सकूँगा।",
    "hinglish": "Aapki report abhi tayyar nahin hai. Tayyar hote hi main uske baare mein sawaalon ke jawab de sakunga.",
}
LIMIT: Final[dict[str, str]] = {
    "en": "You have used all the questions for this case. Your report and its questions for your doctor are still here.",
    "hi": "आपने इस केस के सभी सवाल पूछ लिए हैं। आपकी रिपोर्ट और डॉक्टर के लिए सवाल यहीं मौजूद हैं।",
    "hinglish": "Aapne is case ke saare sawaal pooch liye hain. Aapki report aur doctor ke liye sawaal yahin maujood hain.",
}
UNAVAILABLE: Final[dict[str, str]] = {
    "en": "Please try again in a moment. This did not use one of your questions.",
    "hi": "कृपया थोड़ी देर में फिर कोशिश करें। इससे आपका कोई सवाल नहीं गिना गया।",
    "hinglish": "Kripya thodi der mein phir koshish karein. Isse aapka koi sawaal nahin gina gaya.",
}
CANNOT_SAY_SAFELY: Final[dict[str, str]] = {
    "en": "I can't answer that in a way that is safe for you. Please ask your doctor; your report has questions to take along.",
    "hi": "मैं इसका जवाब इस तरह नहीं दे सकता जो आपके लिए सुरक्षित हो। कृपया अपने डॉक्टर से पूछें; रिपोर्ट में साथ ले जाने के सवाल हैं।",
    "hinglish": "Main iska jawab is tarah nahin de sakta jo aapke liye surakshit ho. Kripya apne doctor se poochein; report mein saath le jaane ke sawaal hain.",
}
NOT_IN_REPORT: Final[dict[str, str]] = {
    "en": "(This is not in your report. Please ask your doctor.)",
    "hi": "(यह आपकी रिपोर्ट में नहीं है। कृपया अपने डॉक्टर से पूछें।)",
    "hinglish": "(Yeh aapki report mein nahin hai. Kripya apne doctor se poochein.)",
}
FROM_REPORT: Final[dict[str, str]] = {
    "en": "From your report: {label}",
    "hi": "आपकी रिपोर्ट से: {label}",
    "hinglish": "Aapki report se: {label}",
}

# The report's own section names (the same words as the dashboard), keyed by the section a reply came from.
SECTION_LABELS: Final[dict[str, dict[str, str]]] = {
    "in_short": {"en": "In short", "hi": "संक्षेप में", "hinglish": "Sankshep mein"},
    "symptoms": {"en": "Your symptoms", "hi": "आपके लक्षण", "hinglish": "Aapke lakshan"},
    "conditions": {
        "en": "What doctors usually consider",
        "hi": "डॉक्टर आम तौर पर क्या सोचते हैं",
        "hinglish": "Doctor aam taur par kya sochte hain",
    },
    "prescription": {"en": "Your prescription", "hi": "आपकी पर्ची", "hinglish": "Aapki parchi"},
    "tests": {"en": "Your test reports", "hi": "आपकी जाँच रिपोर्ट", "hinglish": "Aapki jaanch report"},
    "next_steps": {"en": "What to do next", "hi": "आगे क्या करें", "hinglish": "Aage kya karein"},
    "urgent_help": {
        "en": "When to get help urgently",
        "hi": "तुरंत मदद कब लें",
        "hinglish": "Turant madad kab lein",
    },
    "gaps": {"en": "What is missing", "hi": "क्या कम है", "hinglish": "Kya kam hai"},
    "questions": {"en": "Questions to ask", "hi": "पूछने के सवाल", "hinglish": "Poochne ke sawaal"},
    "prescription_check": {
        "en": "Your prescription photo check",
        "hi": "आपके पर्चे की फ़ोटो की जाँच",
        "hinglish": "Aapke parche ki photo ki jaanch",
    },
}
SECTIONS: Final[tuple[str, ...]] = (*SECTION_LABELS, "none")


def section_label(section: str | None, lang: str) -> str | None:
    labels = SECTION_LABELS.get(section or "")
    return None if labels is None else labels.get(lang) or labels["en"]


def pick(table: dict[str, str], lang: str) -> str:
    return table.get(lang) or table["en"]
