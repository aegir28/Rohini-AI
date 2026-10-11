"""Case names: a short, human-readable title that tells one case from another.

Deterministic, no model and no network. A suggestion is built ONLY from words the person themselves wrote,
mapped through a fixed vocabulary, so it can never contain a name, a date of birth or any other identifying
detail, and never states a diagnosis or finding the person did not write. A condition that was negated or only
suspected ("no fracture", "I think it may be broken") is not put in the title as if it were established; the
title then names the body part and "Concern". With too little to go on the title is the neutral NEUTRAL_TITLE.
"""

import re
from collections.abc import Iterable
from datetime import date

NEUTRAL_TITLE = "New Medical Case"
MAX_TITLE_CHARS = 80  # what a person may type when renaming; the database allows 120 with the suffix room

# Fixed vocabularies: pattern -> the wording shown. Only these words can ever appear in a suggested title.
_CAUSES: tuple[tuple[str, str], ...] = (
    (
        r"\b(bike|bicycle|cycling|cycle)\b[^.]{0,30}\b(accident|crash|fall|fell)\b"
        r"|\bfell off (my|a|the) (bike|bicycle)\b",
        "Bike Accident",
    ),
    (r"\b(motorbike|motorcycle|scooter)\b[^.]{0,30}\b(accident|crash)\b", "Motorbike Accident"),
    (r"\b(car|road|traffic)\b[^.]{0,20}\b(accident|crash|collision)\b", "Road Accident"),
    (
        r"\b(sport|sports|football|cricket|rugby|basketball|running|gym)\b[^.]{0,30}\b(injury|injured)\b",
        "Sports Injury",
    ),
    (r"\b(work|workplace|factory)\b[^.]{0,20}\b(accident|injury)\b", "Work Injury"),
    (r"\b(fall|fell|slipped|tripped)\b", "Fall"),
)
_PARTS: tuple[tuple[str, str], ...] = (
    (r"\bfingers?\b", "Finger"),
    (r"\bthumbs?\b", "Thumb"),
    (r"\bwrists?\b", "Wrist"),
    (r"\bhands?\b", "Hand"),
    (r"\belbows?\b", "Elbow"),
    (r"\bshoulders?\b", "Shoulder"),
    (r"\barms?\b", "Arm"),
    (r"\bknees?\b", "Knee"),
    (r"\bankles?\b", "Ankle"),
    (r"\b(foot|feet)\b", "Foot"),
    (r"\btoes?\b", "Toe"),
    (r"\bhips?\b", "Hip"),
    (r"\blegs?\b", "Leg"),
    (r"\b(back|spine)\b", "Back"),
    (r"\bneck\b", "Neck"),
    (r"\bribs?\b", "Rib"),
    (r"\bchest\b", "Chest"),
    (r"\bhead\b", "Head"),
    (r"\bskin\b", "Skin"),
)
_CONDITIONS: tuple[tuple[str, str], ...] = (
    (r"\b(fracture[ds]?|broken|broke)\b", "Fracture"),
    (r"\b(sprain(ed)?|strain(ed)?)\b", "Sprain"),
    (r"\b(wound|cut|laceration)\b", "Wound"),
    (r"\bburns?\b", "Burn"),
    (r"\bdiabet\w*\b", "Diabetes"),
    (r"\b(blood pressure|hypertension)\b", "Blood Pressure"),
    (r"\bcholesterol\b", "Cholesterol"),
    (r"\bthyroid\b", "Thyroid"),
    (r"\basthma\b", "Asthma"),
    (r"\b(rash|eczema)\b", "Skin Rash"),
    (r"\binfection\b", "Infection"),
    (r"\bheadaches?\b|\bmigraines?\b", "Headache"),
    (r"\bkidney\b", "Kidney"),
    (r"\bpregnan\w*\b", "Pregnancy"),
)
_SYMPTOMS = r"\b(pain|painful|ache|aching|sore|swelling|swollen|numb|numbness|stiff|stiffness)\b"
_NEGATION = re.compile(
    r"\b(no|not|without|never|ruled out|rule out|isn'?t|wasn'?t|doesn'?t|don'?t)\b"
    r"|\b(worried|worry|suspect\w*|might|maybe|possibl\w*|perhaps|think|thought|wonder\w*|fear\w*|could)\b"
)
_FOLLOW_UP = re.compile(
    r"\b(follow[- ]?up|check[- ]?up|review|after (the )?(cast|surgery|operation)|healing|recovery)\b"
)
_SECOND_OPINION = re.compile(r"\bsecond opinion\b")
_GENERIC_INTENTS = frozenset({"my case", "other", "new case", "case", "something else", ""})
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _first(table: Iterable[tuple[str, str]], text: str) -> tuple[str, int] | None:
    for pattern, label in table:
        m = re.search(pattern, text)
        if m:
            return label, m.start()
    return None


def _hedged(text: str, position: int) -> bool:
    """True when a negation or doubt word sits just before the term, so it is not an established finding."""
    window = " ".join(text[max(0, position - 40) : position].split()[-4:])
    return bool(_NEGATION.search(window))


def suggest_title(concern: str, intent: str | None = None) -> str:
    """A short name for a new case, from the person's own words. Never a diagnosis they did not write."""
    text = " ".join(f"{concern} {intent or ''}".lower().split())
    cause = _first(_CAUSES, text)
    part = _first(_PARTS, text)
    condition = _first(_CONDITIONS, text)
    subject = ""
    if condition and not _hedged(text, condition[1]):
        subject = (
            f"{part[0]} {condition[0]}"
            if part and condition[0] in {"Fracture", "Sprain", "Wound", "Burn", "Infection", "Skin Rash"}
            else condition[0]
        )
    elif part or condition:
        label = part[0] if part else (condition[0] if condition else "")
        subject = f"{label} Pain" if re.search(_SYMPTOMS, text) and part else f"{label} Concern"
    tail = " Second Opinion" if not subject and _SECOND_OPINION.search(text) else ""
    follow = " Follow-up" if subject and _FOLLOW_UP.search(text) else ""
    if cause and subject:
        title = f"{cause[0]} — {subject}{follow}"
    elif cause:
        title = f"{cause[0]}{' Follow-up' if _FOLLOW_UP.search(text) else ''}"
    elif subject:
        title = f"{subject}{follow}"
    elif tail:
        title = tail.strip()
    else:
        label = " ".join((intent or "").split())
        if label.lower() in _GENERIC_INTENTS or len(label) > 40:
            return NEUTRAL_TITLE
        title = label  # a label the person chose from the list on the new-case screen
    return title[:MAX_TITLE_CHARS].strip()


def clean_title(raw: str) -> str:
    """A person's own name for a case: control characters out, spaces collapsed, length bounded."""
    return " ".join(_CONTROL.sub(" ", raw).split())[:MAX_TITLE_CHARS].strip()


def distinct_title(title: str, taken: Iterable[str], *, created: date, code: str) -> str:
    """The title, made distinguishable from the person's other cases with a short, unobtrusive suffix.

    Same title as another case -> add the date ("(11 Oct)"); same title on the same date -> add the case code
    too. Comparison ignores case and spacing. Titles are never merged or hidden; they only gain a suffix."""
    seen = {" ".join(t.casefold().split()) for t in taken}

    def free(candidate: str) -> bool:
        return " ".join(candidate.casefold().split()) not in seen

    if free(title):
        return title
    dated = f"{title} ({created.day} {created.strftime('%b')})"
    if free(dated):
        return dated
    return f"{title} ({created.day} {created.strftime('%b')}, {code})"
