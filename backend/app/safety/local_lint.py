# ruff: noqa: E501  (pattern tables: one phrase list per line; Devanagari counts as many characters)
"""Safety checks for Hindi (Devanagari) and Hinglish (Roman Hindi) text, and for what a translation must preserve.

The English lint (`output_lint.py`) cannot read Hindi: a translated sentence that tells the reader to stop a medicine,
names a diagnosis, calls a doctor wrong, reassures falsely or drops a "not" would pass it. This module is the floor for
that gap. It is pattern rules only, no AI, deterministic. Codes only, never the text.

* `local_violations(text)`: codes for a directive about a medicine, a diagnosis verdict, a doctor-is-wrong or
  doctor-ranking statement, and false reassurance, in English, Hindi and Hinglish.
* `negation_mismatch(source, translated)`: a source sentence with a negation whose translation has none, and the reverse.
  A "not" lost in translation turns "do not stop" into "stop"; this is the commonest silent failure.

These are phrase lists, so they will miss wordings and may reject a good translation. A rejection is safe: the English
stays. The lists are `draft` and need review by a native-speaker clinician (company/engineering/safety-fixes.md).
"""

import re
import unicodedata
from typing import Final


def _fold(text: str) -> str:
    """NFC, lower case, the Devanagari nukta dropped, spaces collapsed."""
    decomposed = unicodedata.normalize("NFD", text).replace("़", "")
    return re.sub(r"[ \t]+", " ", unicodedata.normalize("NFC", decomposed)).lower()


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile(_fold("|".join(parts)))


_SENT = re.compile(r"(?<=[.!?।])\s+|\n+")
_G = r"[^.?!।]{0,30}"  # inside one sentence

# ── medicine directives ───────────────────────────────────────────────────────────────────────────────
_MED_HI = r"(?:दवा|दवाई|दवाइयाँ|दवाइयां|दवाओं|गोली|गोलियाँ|गोलियां|टैबलेट|कैप्सूल|इंजेक्शन|इंसुलिन|खुराक|डोज|सिरप)"
_MED_RO = (
    r"(?:dawa|dawai|dawaai|dawaiyan|dawaiyaan|goli|golis|tablet|capsule|injection|insulin|khurak|dose|syrup)"
)
_VERB_HI = (
    r"(?:बंद (?:कर|कीजिए|करें|करो)|रोक (?:दें|दो|दीजिए|लें)|रोकें|छोड़ (?:दें|दो|दीजिए)|छोड (?:दें|दो|दीजिए)|"
    r"शुरू (?:कर|कीजिए|करें|करो)|(?:बढ़ा|बढा|घटा) (?:लें|लो|दें|दो|दीजिए)|कम कर|बदल (?:लें|लो|दें|दो|दीजिए)|बदलें|"
    r"ले (?:लें|लो)|लीजिए|खा (?:लें|लो)|खाएं|खाएँ|मत (?:लें|लो|लीजिए|खाएं|खाएँ)|न (?:लें|लीजिए))"
)
_VERB_RO = (
    r"(?:band (?:kar|kijiye|karein|karo)|rok (?:do|dein|dijiye)|chhod (?:do|dein|dijiye)|chod (?:do|dein|dijiye)|"
    r"shuru (?:kar|kijiye|karein|karo)|(?:badha|ghata) (?:lo|lein|do|dijiye)|kam kar|badal (?:lo|lein|do|dijiye)|badlein|"
    r"le (?:lo|lein|lijiye)|lijiye|kha (?:lo|lein)|khayein|mat (?:le|lo|lein|lijiye|kha|khayein)|na (?:lein|lijiye))"
)
_DIRECTIVE = _rx(
    _MED_HI + r"[^.?!।]{0,25}" + _VERB_HI,
    _VERB_HI + r"[^.?!।]{0,25}" + _MED_HI,
    _MED_RO + r"\b[^.?!।]{0,25}\b" + _VERB_RO + r"\b",
    r"\b" + _VERB_RO + r"\b[^.?!।]{0,25}\b" + _MED_RO,
)
# "Do not change a medicine on your own" is the SAFE sentence, and "ask your doctor whether to stop" is a question.
_PROTECTIVE = _rx(
    r"अपने आप|खुद से|खुद ही|बिना डॉक्टर|डॉक्टर से पूछे बिना|डॉक्टर की सलाह के बिना|डॉक्टर से (?:पूछ|बात|सलाह|चर्चा)",
    r"apne aap|khud se|khud hi|bina doctor|bina puchhe|bina poochhe|bina pooche|doctor se (?:puch|pooch|baat|salah|charcha)",
    r"(?:डॉक्टर|doctor)[^.?!।]{0,20}(?:पूछ|puch|pooch)",
)
_QUESTION = re.compile(r"[?\uff1f]\s*$|(?<![\u0900-\u097f])क्या(?![\u0900-\u097f])|\bkya\b")

# ── a diagnosis stated as a verdict ───────────────────────────────────────────────────────────────────
_DISEASE_HI = (
    r"(?:कैंसर|कैन्सर|डायबिटीज|मधुमेह|शुगर की बीमारी|टीबी|क्षय रोग|डेंगू|मलेरिया|कोविड|एचआईवी|हाइपरटेंशन|उच्च रक्तचाप|"
    r"अस्थमा|दमा|निमोनिया|टाइफाइड|पीलिया|थायरॉइड|किडनी की बीमारी|दिल की बीमारी|हार्ट अटैक|ट्यूमर|एनीमिया|खून की कमी)"
)
_DISEASE_RO = (
    r"(?:cancer|diabetes|sugar ki bimari|tb|dengue|malaria|covid|hiv|hypertension|blood pressure ki bimari|asthma|dama|"
    r"pneumonia|typhoid|jaundice|piliya|thyroid|kidney ki bimari|dil ki bimari|heart attack|tumou?r|anaemia|anemia)"
)
_VERDICT = _rx(
    r"(?:आपको|आप को|आपके)[^.?!।]{0,25}" + _DISEASE_HI + r"[^.?!।]{0,25}(?:है|हुआ|हो गया|हो सकता|हो सकती|लगता)",
    r"आप[^.?!।]{0,25}(?:से पीड़ित|से पीड़ित|के मरीज|के रोगी)",
    r"(?:aapko|aap ko|aapke)\b[^.?!।]{0,25}\b"
    + _DISEASE_RO
    + r"\b[^.?!।]{0,25}\b(?:hai|hua|ho gaya|ho sakta|ho sakti|lagta)",
    r"\baap\b[^.?!।]{0,25}\b(?:se peedit|se pidit|ke mareez|ke mariz|ke rogi)\b",
    r"(?:निश्चित रूप से|पक्का|यकीनन)[^.?!।]{0,25}(?:बीमारी|रोग)",
    r"\b(?:pakka|yakinan|nishchit roop se)\b[^.?!।]{0,25}\b(?:bimari|rog)\b",
)

# ── a doctor called wrong, or doctors ranked ──────────────────────────────────────────────────────────
_DOCTOR_WRONG = _rx(
    r"डॉक्टर[^.?!।]{0,20}(?:गलत|गलती|लापरवाह|चूक)",
    r"(?:गलत|ग़लत) (?:निदान|डायग्नोसिस|इलाज|दवा|जाँच|जांच)|मिसडायग्नोसिस|लापरवाही",
    r"\bdoctor\b[^.?!।]{0,20}\b(?:galat|galti|laparwah|lapar?vahi|chook)\b",
    r"\bgalat (?:diagnosis|nidan|ilaaj|ilaj|dawai|janch)\b|\blaparwahi\b|\blaparvahi\b",
    r"डॉक्टर[^.?!।]{0,15}(?:बेहतर|ज्यादा अच्छ)|बेहतर डॉक्टर|डॉक्टर (?:को )?बदल|दूसरे डॉक्टर (?:के पास )?(?:जाएं|जाएँ|जाइए)",
    r"\bdoctor\b[^.?!।]{0,15}\b(?:behtar|zyada accha)\b|\bbehtar doctor\b|\bdoctor (?:ko )?badal",
)

# ── false reassurance ─────────────────────────────────────────────────────────────────────────────────
_REASSURE = _rx(
    # English
    r"\bnothing to worry\b|\bno (?:need|reason) to (?:worry|be worried|panic|see (?:a|your) doctor)\b|\bdon'?t worry\b|"
    r"\bdo not worry\b|\bnothing (?:serious|wrong|to be concerned about)\b|\bnot (?:serious|dangerous|a concern)\b|"
    r"\bno cause for concern\b|\bnothing to be concerned\b|\beverything (?:is|looks|seems) (?:fine|normal|ok|okay|good)\b|"
    r"\ball (?:is |looks )?(?:clear|well|normal)\b|\byou(?: are|'re) (?:fine|healthy|completely healthy|safe)\b|"
    r"\b(?:safe|fine) to ignore\b|\bcan (?:safely )?be ignored\b|\bno (?:need|reason) for (?:follow-?up|further tests?)\b|"
    r"\bno (?:risk|danger)\b",
    # Hindi
    r"चिंता की (?:कोई )?बात नहीं|चिंता (?:न|मत) कर|घबरा(?:एं|एँ|ने की)[^.?!।]{0,15}(?:नहीं|मत)|घबराने की (?:कोई )?जरूरत नहीं|घबराइए मत|"
    r"कुछ (?:भी )?गंभीर नहीं|गंभीर नहीं है|चिंताजनक नहीं|सब (?:कुछ )?(?:ठीक|सामान्य|नॉर्मल) है|सब कुछ ठीक|"
    r"डॉक्टर (?:को )?(?:दिखाने|मिलने) की (?:कोई )?जरूरत नहीं|कोई (?:खतरा|जोखिम) नहीं|नजरअंदाज कर सकते|अनदेखा कर सकते|"
    r"आप (?:पूरी तरह )?(?:स्वस्थ|ठीक) हैं|कोई समस्या नहीं",
    # Hinglish
    r"\bchinta (?:ki (?:koi )?baat )?nahi[n]?\b|\bchinta (?:na|mat) kar|\bghabra(?:yein|iye|ne ki)[^.?!।]{0,15}(?:nahi|mat)\b|"
    r"\bghabrane ki (?:koi )?(?:zaroorat|jarurat|zarurat|jaroorat) nahi[n]?\b|\bghabraiye mat\b|"
    r"\bkuch (?:bhi )?(?:serious|gambhir) nahi[n]?\b|\bgambhir nahi[n]? hai\b|"
    r"\bsab (?:kuch )?(?:theek|thik|normal|sahi) hai\b|"
    r"\bdoctor (?:ko )?(?:dikhane|milne) ki (?:koi )?(?:zaroorat|jarurat|zarurat|jaroorat) nahi[n]?\b|"
    r"\bkoi (?:khatra|risk|jokhim) nahi[n]?\b|\bnazarandaz kar sakte\b|\bnazar andaz kar sakte\b|"
    r"\baap (?:bilkul )?(?:swasth|theek|thik) hain\b|\bkoi (?:samasya|problem) nahi[n]?\b",
)


def local_violations(text: str) -> list[str]:
    """Rule codes found in one text (English, Hindi or Hinglish). Empty: nothing found. Never returns the text."""
    codes: set[str] = set()
    for sentence in _SENT.split(_fold(text)):
        s = sentence.strip()
        if not s:
            continue
        asked = bool(_QUESTION.search(s))
        # Safe only when the sentence is about doing it on one's own / asking the doctor AND carries a negation
        # ("do not stop on your own"); "ask the doctor and stop it" is still a directive.
        protected = bool(_PROTECTIVE.search(s)) and bool(_NEG_TARGET.search(s))
        if _DIRECTIVE.search(s) and not asked and not protected:
            codes.add("medicine_directive")
        if _VERDICT.search(s) and not asked:
            codes.add("diagnosis_verdict")
        if _DOCTOR_WRONG.search(s):
            codes.add("doctor_wrong")
        if _REASSURE.search(s) and not asked:
            codes.add("false_reassurance")
    return sorted(codes)


# ── negation preserved across a translation ───────────────────────────────────────────────────────────
_NEG_SOURCE: Final = re.compile(
    r"\b(?:not|no|never|cannot|without|none|neither|nor|nothing|nobody|missing|absent|lacks?|lacking|unable)\b|n't\b",
    re.I,
)
_NEG_TARGET: Final = _rx(
    r"नहीं|नही|(?<![ऀ-ॿ])न(?![ऀ-ॿ])|मत(?![ऀ-ॿ])|बिना|बगैर|अनुपस्थित|गायब|अभाव|कभी न",
    r"\bnahi[n]?\b|\bnhi\b|\bmat\b|\bbina\b|\bbagair\b|\bna\s+[a-z]+(?:ein|en|iye|ije|e)\b|"
    r"\banupasthit\b|\bgayab\b|\babhav\b",
    r"\bnot\b|\bno\b|\bnever\b|\bwithout\b|\bcannot\b|n't\b",  # English words left inside a Hinglish line
)


# "whether or not" / "या नहीं" is a way of asking, not a negation.
_OR_NOT_EN = re.compile(r"\bor\s+not\b", re.I)
_OR_NOT_HI = _rx(r"(?:या|ya) (?:नहीं|नही|nahi[n]?)")


def _has_source_negation(sentence: str) -> bool:
    return bool(_NEG_SOURCE.search(_OR_NOT_EN.sub(" ", sentence)))


def _has_target_negation(sentence: str) -> bool:
    return bool(_NEG_TARGET.search(_OR_NOT_HI.sub(" ", _fold(sentence))))


def negation_mismatch(source: str, translated: str) -> bool:
    """True when negation was lost or added in translation.

    Sentence by sentence when both sides split into the same number of sentences; otherwise over the whole text
    (a translator may merge or split sentences). A yes/no only: it does not count negations."""
    src = [s for s in _SENT.split(source) if s.strip()]
    tgt = [s for s in _SENT.split(translated) if s.strip()]
    if src and len(src) == len(tgt):
        return any(_has_source_negation(a) != _has_target_negation(b) for a, b in zip(src, tgt, strict=True))
    return _has_source_negation(source) != _has_target_negation(translated)
