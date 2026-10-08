"""Does what the person wrote agree with what an image appears to show?

Two independent sources are laid side by side, never merged and never ranked:

* a contradiction: the description says something is NOT there ("no discharge", "without swelling") while an
  observation of an uploaded image appears to show it. The description is not called wrong; the difference is
  surfaced so a clinician can look. The image alone cannot establish what a visible thing is.
* a reinforcement: the description says it is getting worse ("spreading", "worse", "bigger") and an observation
  appears to show a sign that fits that (redness, swelling, discharge...). Two sources pointing the same way is a
  reason to show the doctor, not a finding of what is happening.

Deliberately small and rule-based: a fixed vocabulary of visible signs, plain negation patterns, no model. A
miss is harmless (the images and the description are still both in the report); a false alarm is avoided by
requiring the sign to be named in both places.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

# A visible sign -> words that name it (lower case, matched as whole words or stems).
SIGNS: dict[str, tuple[str, ...]] = {
    "discharge": ("discharge", "pus", "oozing", "ooze", "drainage", "weeping", "leaking"),
    "bleeding": ("bleeding", "blood", "bloody"),
    "swelling": ("swelling", "swollen", "puffiness", "puffy"),
    "redness": ("redness", "red", "erythema", "reddened", "flushed"),
    "bruising": ("bruise", "bruising", "bruised", "discoloration", "discolouration"),
    "wound opening": ("opening", "separation", "gaping", "gap", "dehiscence", "open wound"),
    "rash": ("rash", "rashes", "blisters", "blister"),
    "scab or crust": ("scab", "crust", "crusting"),
}
_WORSENING = re.compile(
    r"\b(?:getting\s+worse|gets?\s+worse|worse|worsening|worsened|spreading|spread|growing|bigger|larger|"
    r"increasing|increased|more\s+(?:painful|red|swollen)|not\s+healing|isn'?t\s+healing|deteriorat\w+)\b",
    re.I,
)
# Signs that fit "it is getting worse" when an image appears to show them.
_WORSENING_SIGNS = ("redness", "swelling", "discharge", "wound opening", "bleeding", "rash")
_NEGATION = r"(?:no|not|without|nil|never|denies|denied|free\s+of|nothing)"


def _word(term: str) -> str:
    return rf"\b{re.escape(term)}s?\b"


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def negated_in(text: str) -> dict[str, str]:
    """sign -> the sentence in which the writer says it is absent ("There is no discharge")."""
    out: dict[str, str] = {}
    for sentence in _sentences(text):
        for sign, words in SIGNS.items():
            if sign in out:
                continue
            for w in words:
                if re.search(rf"\b{_NEGATION}\b(?:\W+\w+){{0,3}}?\W+{_word(w)}", sentence, re.I):
                    out[sign] = sentence
                    break
    return out


def shown_in(observation: str) -> set[str]:
    """The signs an observation appears to show (a sign the observation itself says is absent does not count)."""
    out: set[str] = set()
    for sign, words in SIGNS.items():
        for w in words:
            m = re.search(_word(w), observation, re.I)
            if m is None:
                continue
            before = observation[max(0, m.start() - 40) : m.start()]
            if re.search(rf"\b{_NEGATION}\b(?:\W+\w+){{0,3}}\W*$", before, re.I):
                continue  # "no visible discharge": the observation says it is not seen
            out.add(sign)
            break
    return out


@dataclass(frozen=True, slots=True)
class Observation:
    fact_id: str
    image_id: str
    text: str


@dataclass(frozen=True, slots=True)
class Finding:
    kind: str  # "contradiction" | "appearance" | "reinforcement"
    sign: str
    fact_ids: tuple[str, ...]
    image_ids: tuple[str, ...]
    patient_sentence: str
    observation: str
    # Only for kind "appearance": what the description says ("there is no discharge", "the area is dry") and the
    # appearance the observation names ("yellowish"). Both are fixed phrases from the lists below, never free text.
    says: str = ""
    appearance: str = ""


# ── the soft tier ───────────────────────────────────────────────────────────────────────────────────────────
# The strict tier above needs the observation to NAME a sign ("discharge", "pus"). An observation is written as an
# appearance and is not allowed to name what something is, so it will say "a pale, yellowish area" and never
# "discharge". The soft tier bridges that gap in one place only: when the person wrote that there is no discharge
# (or that the area is dry) and an observation describes a yellowish / greenish / cloudy / moist / wet / fluid-like
# / crust-like area. It is a note that two descriptions may differ, NEVER a finding that something is discharge,
# and it never says the person is wrong. The strict tier is untouched and takes precedence for the same sign.
_SOFT_NEGATION = (
    r"(?:no|not|without|nil|never|denies|denied|free\s+of|nothing|nor|"
    r"(?:is|are|was|were|has|have|had|does|do|did|could|can)n[\'\u2019]?t)"
)
_SOFT_DRY = re.compile(r"\bdry\b", re.I)
_SOFT_DRY_SITE = re.compile(
    r"\b(?:it|wound|cut|sore|area|site|incision|stitches?|dressing|bandage|scar|skin)\b", re.I
)
# appearance words -> the plain word used in the report. Order matters: the first match names the appearance.
SOFT_APPEARANCE: tuple[tuple[str, str], ...] = (
    (r"yellow(?:ish)?", "yellowish"),
    (r"green(?:ish)?", "greenish"),
    (r"cloudy|milky|opaque\s+white", "cloudy"),
    (r"pale\s+(?:\w+\s+){0,2}(?:material|substance|matter|fluid)", "pale, material-like"),
    (r"moist|damp|glistening|shiny", "moist"),
    (r"wet", "wet"),
    (r"fluid|liquid", "fluid-like"),
    (r"crust[- ]?like|crusty|crusted|encrusted", "crust-like"),
)


def soft_absent_in(text: str) -> tuple[str, str] | None:
    """(what the description says, its sentence) when it says there is no discharge in a form the strict tier does
    not read: contractions ("isn't leaking", "doesn't ooze") or a dry area. None otherwise."""
    for sentence in _sentences(text):
        for w in SIGNS["discharge"]:
            if re.search(rf"\b{_SOFT_NEGATION}\b(?:\W+\w+){{0,3}}?\W+{_word(w)}", sentence, re.I):
                return "there is no discharge", sentence
        if _SOFT_DRY.search(sentence) and _SOFT_DRY_SITE.search(sentence):
            return "the area is dry", sentence
    return None


def soft_appearance_in(observation: str) -> str | None:
    """The plain word for the first soft appearance an observation describes, unless it says that thing is absent
    ("no visible yellow material")."""
    for pattern, plain in SOFT_APPEARANCE:
        for m in re.finditer(rf"\b(?:{pattern})\b", observation, re.I):
            before = observation[max(0, m.start() - 40) : m.start()]
            if re.search(rf"\b{_SOFT_NEGATION}\b(?:\W+\w+){{0,3}}\W*$", before, re.I):
                continue
            return plain
    return None


def crosscheck(own_text: str, observations: Iterable[Observation]) -> list[Finding]:
    """Contradictions first, then reinforcements; at most one finding per sign and kind."""
    obs = list(observations)
    if not own_text.strip() or not obs:
        return []
    out: list[Finding] = []
    absent = negated_in(own_text)
    seen: set[tuple[str, str]] = set()
    for o in obs:
        for sign in sorted(shown_in(o.text)):
            if sign in absent and ("contradiction", sign) not in seen:
                seen.add(("contradiction", sign))
                out.append(Finding("contradiction", sign, (o.fact_id,), (o.image_id,), absent[sign], o.text))
    # The soft tier: only for discharge, and only where the strict tier found nothing for it.
    if ("contradiction", "discharge") not in seen:
        soft = soft_absent_in(own_text)
        if soft is not None:
            says, sentence = soft
            for o in obs:
                appearance = soft_appearance_in(o.text)
                if appearance is not None:
                    out.append(
                        Finding(
                            "appearance",
                            "discharge",
                            (o.fact_id,),
                            (o.image_id,),
                            sentence,
                            o.text,
                            says=says,
                            appearance=appearance,
                        )
                    )
                    break
    worse = next((s for s in _sentences(own_text) if _WORSENING.search(s)), None)
    if worse is not None:
        for o in obs:
            for sign in sorted(shown_in(o.text)):
                if sign in _WORSENING_SIGNS and sign not in absent and ("reinforcement", sign) not in seen:
                    seen.add(("reinforcement", sign))
                    out.append(Finding("reinforcement", sign, (o.fact_id,), (o.image_id,), worse, o.text))
    return out
