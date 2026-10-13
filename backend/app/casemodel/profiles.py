"""The right analysis for each case (registry/analysis_profiles.yaml): the case type decides what matters most, which
sections lead, which questions are most useful and which charts make sense. A case can have more than one type
(diabetes plus a new infection): their profiles are combined, the first type leading.

The Interim Doctor names the case types from the records (`assessment.case_types`). When it does not, the signals in the
registry choose them from the whole case: two or more signals, or a documented condition, never one stray word."""

import re
from typing import Any

from app.casemodel import glossary
from app.casemodel.entities import CaseModel

MAX_TYPES = 3
_INFECTION_SYMPTOMS = frozenset(
    {
        "fever",
        "cough",
        "sore_throat",
        "cold",
        "diarrhoea",
        "vomiting",
        "body_ache",
        "blocked_nose",
        "burning_urine",
    }
)


def known_types() -> list[str]:
    return list(glossary.analysis_profiles()["cases"])


def _haystack(case: CaseModel, text: str = "") -> tuple[str, str]:
    """(documented text: conditions, medicines, tests, imaging, events; symptom text)."""
    documented = " ".join(
        [
            *(c.name for c in case.conditions),
            *(p.name for p in case.procedures),
            *(m.name for m in case.medications if m.name != "UNREADABLE"),
            *(o.name for o in case.observations),
            *(f"{s.modality} {s.body_part or ''} {' '.join(s.findings)}" for s in case.imaging),
            *(e.label for e in case.events),
            *(d.doc_type for d in case.documents),
        ]
    ).lower()
    symptoms = " ".join(s.name for s in case.symptoms).lower()
    quotes = " ".join(e.quote or "" for e in case.entities()).lower()
    return f"{documented} {quotes} {text.lower()}", symptoms


def detect(case: CaseModel, from_interim: list[str] | None = None, text: str = "") -> list[str]:
    """The case types, most important first. Never empty: "general" is the fallback."""
    cases = glossary.analysis_profiles()["cases"]
    named = [t for t in (from_interim or []) if t in cases and t != "general"]
    if named:
        return list(dict.fromkeys(named))[:MAX_TYPES]
    documented, symptoms = _haystack(case, text)
    both = f"{documented} {symptoms}"
    injury = any(e.event_type == "injury" for e in case.events) or any(i.is_image for i in case.imaging)
    scored: list[tuple[int, int, str]] = []
    for order, (name, spec) in enumerate(cases.items()):
        sigs = spec.get("signals") or []
        hits = [s for s in sigs if re.search(rf"(?<![a-z]){re.escape(s)}", both)]
        doc_hits = [s for s in sigs if re.search(rf"(?<![a-z]){re.escape(s)}", documented)]
        score = len(set(hits))
        if name == "injury" and injury:
            score += 2
        if name == "infection" and injury and not re.search(r"fever|infection|viral", both):
            score = 0  # an injury with no infection sign is not an infection case
        named_in_records = (
            name in ("long_term", "pregnancy", "heart")
            and bool(doc_hits)
            and any(
                re.search(rf"(?<![a-z]){re.escape(h)}", " ".join(c.name for c in case.conditions).lower())
                for h in doc_hits
            )
        )
        if score >= 2 or named_in_records:
            scored.append((-score, order, name))
    scored.sort()
    types = [n for _, _, n in scored][:MAX_TYPES]
    if not types and {x.key for x in case.symptoms} & _INFECTION_SYMPTOMS:
        return ["infection"]  # fever, cough or loose motions on their own are enough to be an infection case
    return types or ["general"]


def labels(types: list[str]) -> list[dict[str, Any]]:
    cases = glossary.analysis_profiles()["cases"]
    return [{"type": t, "label": glossary.say(cases[t]["label"])} for t in types]


def sections(types: list[str]) -> list[str]:
    """The default view's sections, in order: the leading type's order, then anything only another type adds."""
    cases = glossary.analysis_profiles()["cases"]
    out: list[str] = []
    for t in types:
        for s in cases[t]["sections"]:
            if s not in out:
                out.append(s)
    return out


def matters_most(types: list[str]) -> list[str]:
    cases = glossary.analysis_profiles()["cases"]
    return list(dict.fromkeys(m for t in types for m in cases[t]["matters_most"]))


def question_focus(types: list[str]) -> list[str]:
    cases = glossary.analysis_profiles()["cases"]
    return list(dict.fromkeys(m for t in types for m in cases[t]["question_focus"]))


def charts(types: list[str]) -> list[str]:
    cases = glossary.analysis_profiles()["cases"]
    return list(dict.fromkeys(m for t in types for m in cases[t]["charts"]))


def detect_from_text(text: str) -> list[str]:
    """The case types from plain text alone (the structured case a specialist is given): the same signals, the same
    two-signal rule."""
    low = text.lower()
    cases = glossary.analysis_profiles()["cases"]
    injury = bool(re.search(r"fractur|accident|injur|\bfell\b|\bfall\b", low))
    scored: list[tuple[int, int, str]] = []
    for order, (name, spec) in enumerate(cases.items()):
        hits = {s for s in (spec.get("signals") or []) if re.search(rf"(?<![a-z]){re.escape(s)}", low)}
        score = len(hits) + (2 if name == "injury" and injury else 0)
        if name == "infection" and injury and not re.search(r"fever|infection|viral", low):
            score = 0
        if score >= 2:
            scored.append((-score, order, name))
    scored.sort()
    return [n for _, _, n in scored][:MAX_TYPES] or ["general"]


def prompt_block(text: str) -> str:
    """A short block for a specialist: what kind of case this is and what matters most for it, so its review is focused.
    The Interim Doctor weights the specialists' findings by the same profile."""
    types = detect_from_text(text)
    cases = glossary.analysis_profiles()["cases"]
    lines = [
        f"- {cases[t]['label']['en']}: look first at {', '.join(m.replace('_', ' ') for m in cases[t]['matters_most'])}"
        for t in types
    ]
    return (
        "CASE TYPE (focus your review on what matters most for this kind of case; still report anything important):\n"
        + "\n".join(lines)
    )
