"""Whose case is it? The wording that follows from the answer.

Questions, and the person's own description, are written in the voice of the patient ("I have had no follow-up scan",
"Which medicines should I take?"). When the case belongs to a family member, that wording is wrong: the person using
the app is asking about someone else, and a doctor reading "I" would take the speaker for the patient. This module
turns that first-person wording into wording about the patient ("my parent", "the patient"), and does nothing at all
for a case about the person themselves.

Pure code, no model call, so the result is the same every time and testable. It only changes pronouns and the verbs
that agree with them; it never adds, removes or changes a medical fact.
"""

import re
from typing import Final

SELF: Final = "self"

# How the patient is named inside a sentence. "other" is a person the app was not told the relation of.
_SUBJECT: Final[dict[str, str]] = {
    "parent": "my parent",
    "spouse": "my spouse",
    "child": "my child",
    "sibling": "my sibling",
    "other": "the patient",
}

# The caregiver's own statement, said once at the start of a second-opinion list.
_OPENER: Final = "I have all my records from my current treatment."

# Present-tense verbs that change after "I" (I have -> my parent has). Past tense and modals do not change.
_PRESENT: Final[dict[str, str]] = {
    "have": "has",
    "am": "is",
    "do": "does",
    "take": "takes",
    "need": "needs",
    "watch": "watches",
    "avoid": "avoids",
    "get": "gets",
    "feel": "feels",
    "see": "sees",
    "use": "uses",
    "want": "wants",
    "start": "starts",
    "stop": "stops",
    "keep": "keeps",
    "notice": "notices",
    "check": "checks",
    "experience": "experiences",
    "go": "goes",
    "wake": "wakes",
    "sleep": "sleeps",
    "eat": "eats",
    "drink": "drinks",
    "smoke": "smokes",
    "work": "works",
    "live": "lives",
    "know": "knows",
    "think": "thinks",
    "worry": "worries",
    "struggle": "struggles",
    "carry": "carries",
    "wear": "wears",
    "cough": "coughs",
    "vomit": "vomits",
    "bleed": "bleeds",
    "sweat": "sweats",
    "lose": "loses",
    "gain": "gains",
    "pass": "passes",
    "report": "reports",
    "describe": "describes",
    "mention": "mentions",
    "show": "shows",
    "answer": "answers",
}
_ADVERB = r"(?:(?:also|still|now|currently|often|usually|never|always|already|just|really|only)\s+)*"
_VERBS = "|".join(sorted(_PRESENT, key=len, reverse=True))
_AUX = {"can": "can", "could": "could", "will": "will", "would": "would", "must": "must", "may": "may"}


def subject_for(relation: str | None) -> str | None:
    """How to name the patient, or None when the case is about the person themselves (or nothing is known)."""
    if relation is None or relation == SELF:
        return None
    return _SUBJECT.get(relation, _SUBJECT["other"])


def _possessive(subject: str) -> str:
    return f"{subject}'s"


def _capitalise_sentences(text: str) -> str:
    def up(match: re.Match[str]) -> str:
        return match.group(1) + match.group(2).upper()

    return re.sub(r"(^|[.?!]\s+)([a-z])", up, text)


def to_patient_voice(text: str, relation: str | None) -> str:
    """`text` with the patient's own first person turned into wording about the patient.

    "Which medicines should I take now?"      -> "Which medicines should my parent take now?"
    "I have had no follow-up scan since my fall."  -> "My parent has had no follow-up scan since my parent's fall."
    Returns `text` unchanged for a case about oneself."""
    subject = subject_for(relation)
    if subject is None or not text:
        return text
    poss = _possessive(subject)
    if text.startswith(_OPENER):
        # the caregiver is the one holding the records: this sentence stays in their own voice
        rest = text[len(_OPENER) :]
        head = f"I have all the records from {poss} current treatment."
        return head + (to_patient_voice(rest, relation) if rest.strip() else rest)
    out = text

    # contractions first
    out = re.sub(r"\bI'm\b", f"{subject} is", out)
    out = re.sub(r"\bI've\b", f"{subject} has", out)
    out = re.sub(r"\bI'd\b", f"{subject} would", out)
    out = re.sub(r"\bI'll\b", f"{subject} will", out)
    # a question: "should I take", "do I need", "am I", "have I", "can I"
    out = re.sub(r"\b(do|does)\s+I\b", f"does {subject}", out, flags=re.I)
    out = re.sub(r"\bam\s+I\b", f"is {subject}", out, flags=re.I)
    out = re.sub(r"\bhave\s+I\b", f"has {subject}", out, flags=re.I)
    out = re.sub(
        r"\b(should|can|could|will|would|must|may|might|shall)\s+I\b", rf"\1 {subject}", out, flags=re.I
    )
    # a statement: "I still take", "I have", "I need"
    out = re.sub(
        rf"\bI\s+({_ADVERB})({_VERBS})\b",
        lambda m: f"{subject} {m.group(1)}{_PRESENT[m.group(2).lower()]}",
        out,
    )
    # everything else after "I" keeps its verb (was, had, did, could, ...)
    out = re.sub(r"\bI\b", subject, out)
    # object and possessive forms
    out = re.sub(r"\bmyself\b", subject, out, flags=re.I)
    out = re.sub(r"\bmine\b", "theirs", out, flags=re.I)
    out = re.sub(r"\bme\b", subject, out, flags=re.I)
    out = re.sub(r"\bmy\b(?!\s+(?:parent|spouse|child|sibling)\b)", poss, out, flags=re.I)
    return _capitalise_sentences(out)


def to_patient_voice_all(texts: list[str], relation: str | None) -> list[str]:
    return [to_patient_voice(t, relation) for t in texts]


def second_to_third(text: str, relation: str | None) -> str:
    """Report wording addressed to "you" turned to wording about the patient: "your results" -> "their results".

    Used for the lines a report shows about the case ("Your main problems are fever"). A case about oneself is
    returned unchanged."""
    if subject_for(relation) is None or not text:
        return text
    out = re.sub(r"\byourself\b", "themselves", text, flags=re.I)
    out = re.sub(r"\byours\b", "theirs", out, flags=re.I)
    out = re.sub(r"\byour\b", "their", out, flags=re.I)
    out = re.sub(r"\byou(?:'re)\b", "they are", out, flags=re.I)
    out = re.sub(r"\byou(?:'ve)\b", "they have", out, flags=re.I)
    out = re.sub(r"\byou\b", "they", out, flags=re.I)
    return _capitalise_sentences(out)


# ── Hindi and Hinglish ──────────────────────────────────────────────────────────────────────────────────
# The rule-written short lines exist in Hindi and Hinglish already and speak to the patient ("आपकी पर्ची", "Aapki
# parchi"). For a family member's case they must speak about the patient ("उनकी पर्ची", "Unki parchi"). The honorific
# plural used for "you" (आप ... हैं) is the same verb form as for "they" (वे ... हैं), so only the pronouns change.
_DEV = "\u0900-\u097f"
_HI: Final[tuple[tuple[str, str], ...]] = (
    ("आपके", "उनके"),
    ("आपकी", "उनकी"),
    ("आपका", "उनका"),
    ("आपको", "उनको"),
    ("आपसे", "उनसे"),
    ("आपने", "उन्होंने"),
    ("आपमें", "उनमें"),
    ("आप", "वे"),
    ("अपने", "उनके"),
    ("अपनी", "उनकी"),
    ("अपना", "उनका"),
)
_HING: Final[tuple[tuple[str, str], ...]] = (
    ("aapke", "unke"),
    ("aapki", "unki"),
    ("aapka", "unka"),
    ("aapko", "unko"),
    ("aapse", "unse"),
    ("aapne", "unhone"),
    ("aap", "ve"),
    ("apne", "unke"),
    ("apni", "unki"),
    ("apna", "unka"),
)


def second_to_third_hi(text: str, relation: str | None, lang: str) -> str:
    """Hindi (`hi`) or Hinglish (`hinglish`) report wording about "you" turned into wording about the patient."""
    if subject_for(relation) is None or not text:
        return text
    out = text
    if lang == "hi":
        for old, new in _HI:
            out = re.sub(rf"(?<![{_DEV}]){old}(?![{_DEV}])", new, out)
    elif lang == "hinglish":
        for old, new in _HING:
            out = re.sub(rf"\b{old.capitalize()}\b", new.capitalize(), out)  # a sentence start first
            out = re.sub(rf"\b{old}\b", new, out)
    return out


def translation_hint(relation: str | None) -> str | None:
    """A sentence for the translator: who the patient is, so "my parent" stays "my parent" in the other language and
    nothing is turned back into "I" or "you". None for a case about oneself."""
    subject = subject_for(relation)
    if subject is None:
        return None
    return (
        f"The person who will read these lines is looking after {subject.replace('my ', 'their ', 1) if subject.startswith('my ') else 'the patient'} "
        f'and is not the patient. Wherever a line says "{subject}", "{subject}\'s" or "the patient", keep that '
        'meaning in the target language (for example "my parent" is "मेरे माता या पिता" in Hindi). '
        'Never turn the patient into "I", "me" or "you".'
    )
