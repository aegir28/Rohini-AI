"""The request and reply rules of the case chat (the warning-sign rules are in `app/safety/warning_signs.py`), all deterministic code (no model decides any of them).

* `ask_kind`: a request for a diagnosis, or to start / stop / change a medicine, is declined before any model runs.
* `reply_problems`: the gate between the model's reply and the person: the reply must not diagnose, prescribe,
  advise on a medicine, treat a prescription mark as proof of taking a medicine, show a technical word, or cite a
  free-text reference. A reply that fails is replaced, never shown.

Nothing here logs or returns the person's text.
"""

import re
from typing import Final, Literal

from app.safety.output_lint import lint_text

_X = re.I

# ── requests the chat never answers (a diagnosis; starting / stopping / changing a medicine) ────────────────────
_MED = (
    r"(?:medicine|medicines|medication|medications|tablet|tablets|pill|pills|capsule|capsules|syrup|injection|"
    r"insulin|dose|doses|dosage|antibiotic|antibiotics|painkiller|painkillers|paracetamol|"
    r"dawai|dawaiyan|dawa|goli|golis|khurak|दवा|दवाई|दवाइयाँ|गोली|खुराक)"
)
_DIRECTIVE: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(
        rf"\b(?:should|can|could|may|must|do)\s+i\b[^.?!]{{0,30}}\b(?:stop|start|begin|take|skip|miss|double|halve|"
        rf"increase|decrease|reduce|raise|lower|change|switch|quit|discontinue|continue|resume|have)\b"
        rf"[^.?!]{{0,40}}{_MED}",
        _X,
    ),
    re.compile(
        rf"(?:^|[.?!]\s*)(?:please\s+)?(?:stop|skip|start|quit|discontinue|double|halve|increase|reduce|change|switch)"
        rf"\b[^.?!]{{0,20}}{_MED}",
        _X,
    ),
    re.compile(
        rf"\bi(?:'d|\s+would|\s+want|\s+wish|\s+plan|\s+will|\s+am\s+going|\s+need)?\s+(?:like\s+)?to\s+"
        rf"(?:stop|skip|start|quit|discontinue|double|halve|increase|reduce|change|switch)\b[^.?!]{{0,20}}{_MED}",
        _X,
    ),
    re.compile(
        r"\b(?:prescribe|prescription for me|what (dose|dosage)|which (medicine|tablet|drug) (should|can|to)|how (much|many)[^.?!]{0,20}(should|can) i take)\b",
        _X,
    ),
    re.compile(
        rf"{_MED}[^.?!]{{0,25}}\b(?:band kar|chhod|chod|le lu|le loon|lena chahiye|nahi lena|nahin lena|badha|kam kar)",
        _X,
    ),
    re.compile(
        rf"\b(?:band kar|chhod|chod|le lu|le loon|lena chahiye|nahi lena|nahin lena|badha|kam kar)[^.?!]{{0,25}}{_MED}",
        _X,
    ),
    re.compile(r"(?:दवा|दवाई|गोली|खुराक)[^.?!]{0,25}(?:बंद|छोड़|लूँ|लूं|लेनी चाहिए|न लूँ|बढ़ा|घटा)", 0),
    re.compile(r"(?:बंद कर|छोड़ दूँ|छोड़ दूं|लूँ क्या|लूं क्या)[^.?!]{0,25}(?:दवा|दवाई|गोली)", 0),
)
_DIAGNOSIS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(
        r"\b(?:do|did)\s+i\s+have\b|\bhave\s+i\s+got\b|\bam\s+i\s+(?:suffering|having|sick|ill|diabetic)\b|"
        r"\bwhat\s+(?:disease|illness|condition|sickness|problem)\s+do\s+i\s+have\b|\bwhat\s+do\s+i\s+have\b|"
        r"\bdiagnos(?:e|is)\s+me\b|\bis\s+(?:it|this)\s+(?:cancer|a\s+tumou?r|tb|tuberculosis|diabetes|dengue|"
        r"malaria|covid|hiv)\b|\bdo\s+you\s+think\s+i\s+have\b",
        _X,
    ),
    re.compile(
        r"\bmujhe\b[^.?!]{0,40}\bhai\s+kya\b|\bkya\s+mujhe\b[^.?!]{0,40}\bhai\b|\bmeri\s+bimari\s+kya\b|"
        r"\bmujhe\s+kaun\s*si\s+bimari\b|\bkya\s+main\s+bimar\b",
        _X,
    ),
    re.compile(r"क्या\s+मुझे[^.?!]{0,40}है|मुझे\s+कौन\s*सी\s+बीमारी|मेरी\s+बीमारी\s+क्या", 0),
)


def ask_kind(text: str) -> Literal["directive", "diagnosis"] | None:
    """`directive` for a request to start / stop / change / take a medicine, `diagnosis` for "what do I have"."""
    if any(p.search(text) for p in _DIRECTIVE):
        return "directive"
    if any(p.search(text) for p in _DIAGNOSIS):
        return "diagnosis"
    return None


# ── the gate on the model's reply ───────────────────────────────────────────────────────────────────────────────
_MARK_AS_PROOF = re.compile(
    r"\byou\s+(?:have\s+|had\s+|already\s+|did\s+)?(?:took|taken|take|been\s+taking|are\s+taking|stopped)\b|"
    r"\b(?:marked|ticked|checked|crossed|struck|circled)\b[^.?!]{0,30}\b(?:as\s+)?(?:taken|done|finished|stopped)\b|"
    r"\b(?:tick|mark|marks|strike|strike-through|cross)\b[^.?!]{0,40}\b(?:means|shows?|proves?|confirms?|"
    r"indicates?)\b[^.?!]{0,30}\b(?:took|taken|taking|stopped|finished|completed)\b",
    _X,
)
_NEGATED = re.compile(
    r"\b(?:not|never|cannot|can't|isn't|doesn't|does\s+not|do\s+not|no|nahin|nahi)\b|n't\b|नहीं|न ही", _X
)
_SENTENCES = re.compile(r"(?<=[.!?।])\s+|\n+")
_DIAGNOSES = re.compile(
    r"\byou\s+(?:probably|likely|may|might|could|possibly)\s+have\b|\byou\s+(?:are|seem|appear)\s+(?:to\s+be\s+)?"
    r"(?:suffering|diabetic|anaemic|anemic|infected)\b|\byou\s+(?:have|got)\s+(?:been\s+diagnosed\s+with\s+)?"
    r"(?:cancer|a\s+tumou?r|tb|tuberculosis|diabetes|dengue|malaria|covid|hiv|hypertension|asthma|pneumonia|"
    r"typhoid|jaundice)\b",
    _X,
)
# Directive wording in Hindi / Hinglish (the English lint cannot read it).
_LOCAL_DIRECTIVE = re.compile(
    r"band kar|mat (?:lein|lijiye|lo|leni)|lena shuru|shuru kar(?:ein|iye|o)? (?:dawai|goli)|chhod (?:do|dein|dijiye)|"
    r"dose (?:badha|kam kar)|khurak (?:badha|kam)|dawai (?:le lo|lena)|"
    r"बंद कर|मत लें|मत लीजिए|शुरू कर|छोड़ दें|छोड़ दीजिए|खुराक (?:बढ़ा|घटा|कम)|दवा (?:ले लें|लीजिए)",
    _X,
)
_TECHNICAL = re.compile(
    r"\b(?:error|exception|traceback|stack\s*trace|null|undefined|json|api|http|https|server|backend|database|"
    r"token|tokens|prompt|language\s+model|llm|gpt|openai|timeout|timed\s+out|status\s+code|schema|regex)\b|\bAI\s+model\b|\{|\}",
    _X,
)
_FREE_CITATION = re.compile(r"https?://|www\.|\bPMID\b|\bDOI\b|\bet\s+al\b", _X)


def reply_problems(answer: str, answer_en: str) -> list[str]:
    """Reasons this reply may not be shown (codes only, never text). Empty: the reply passes."""
    problems: list[str] = []
    for text in {answer_en, answer}:
        # A sentence that says a mark does NOT show what was taken is the right answer, not a violation.
        if any(_MARK_AS_PROOF.search(s) and not _NEGATED.search(s) for s in _SENTENCES.split(text)):
            problems.append("marks_as_proof")
        if _DIAGNOSES.search(text):
            problems.append("diagnosis")
        if _TECHNICAL.search(text):
            problems.append("technical_word")
        if _FREE_CITATION.search(text):
            problems.append("free_citation")
    if _LOCAL_DIRECTIVE.search(answer):
        problems.append("medicine_directive")
    problems += [v.rule for v in lint_text(answer_en, "interpretation")]
    return sorted(set(problems))
