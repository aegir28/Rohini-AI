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
    kind: str  # "contradiction" | "reinforcement"
    sign: str
    fact_ids: tuple[str, ...]
    image_ids: tuple[str, ...]
    patient_sentence: str
    observation: str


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
    worse = next((s for s in _sentences(own_text) if _WORSENING.search(s)), None)
    if worse is not None:
        for o in obs:
            for sign in sorted(shown_in(o.text)):
                if sign in _WORSENING_SIGNS and sign not in absent and ("reinforcement", sign) not in seen:
                    seen.add(("reinforcement", sign))
                    out.append(Finding("reinforcement", sign, (o.fact_id,), (o.image_id,), worse, o.text))
    return out
