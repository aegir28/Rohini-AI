"""Which nearby doctor suits a report best: plain word matching, no model call.

The report already names the kind of specialist to see (`case_report.specialist.who`, from the rule packs and
the Interim Doctor) and its case types (`profile.types`). A partner's specialty is free text typed by our team
("Cardiology", "Cardiologist", "Heart specialist"). Both are reduced to one key per field of medicine. A
partner whose key matches is the best match, a general physician is a sound second choice for anything, and
every other partner in the radius still follows, nearest first."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any, Literal

# Field key -> word stems that point to it. Order matters only for readability; a text may hit several fields.
_FIELDS: dict[str, tuple[str, ...]] = {
    "cardiology": ("cardi", "heart"),
    "neurology": ("neurolog", "brain", "nerve", "stroke", "epilep"),
    "neurosurgery": ("neurosurg", "spine surg", "spinal surg"),
    "orthopedics": ("ortho", "bone", "joint", "fracture", "sports med", "spine"),
    "dermatology": ("derma", "skin"),
    "gastroenterology": ("gastro", "stomach", "digest", "hepat", "liver", "gi surg"),
    "nephrology": ("nephro", "kidney", "renal"),
    "urology": ("urolog", "prostate"),
    "pulmonology": ("pulmo", "chest phys", "lung", "respirat", "tb "),
    "endocrinology": ("endocrin", "diabet", "thyroid", "hormone"),
    "oncology": ("onco", "cancer", "tumou", "tumor"),
    "gynecology": ("gyn", "obstet", "women", "pregnan", "fertility", "reproductive"),
    "pediatrics": ("paed", "pedia", "child", "neonat"),
    "ent": ("ent ", "ear", "nose", "throat", "otolaryng"),
    "ophthalmology": ("ophthal", "eye", "retina"),
    "psychiatry": ("psychi", "psycholog", "mental"),
    "hematology": ("hemato", "haemato", "blood disorder"),
    "rheumatology": ("rheumat", "arthritis"),
    "dentistry": ("dent", "oral"),
    "infectious_disease": ("infectio",),
    "surgery": ("general surg", "surgeon", "laparoscop"),
}
# A general physician or family doctor can see anyone first.
_GENERAL = ("general phys", "general medicine", "family", "physician", "internal medicine", "gp", "mbbs")
# Case types of the report (casemodel profiles) -> the field that usually leads.
_CASE_TYPE_FIELD = {  # registry/case_types.yaml; general, infection, long_term and post_surgery lead nowhere
    "heart": "cardiology",
    "child": "pediatrics",
    "injury": "orthopedics",
    "mental_health": "psychiatry",
    "pregnancy": "gynecology",
    "skin": "dermatology",
}

Match = Literal["best", "general", "other"]


def _norm(text: str) -> str:
    return " " + re.sub(r"[^a-z]+", " ", text.lower()).strip() + " "


def fields_of(text: str) -> set[str]:
    t = _norm(text)
    return {key for key, stems in _FIELDS.items() if any(f" {s}" in t for s in stems)}


def is_general(text: str) -> bool:
    t = _norm(text)
    return any(f" {g}" in t for g in _GENERAL)


def wanted_from_report(case_report: dict[str, Any] | None) -> tuple[list[str], set[str]]:
    """The specialists the report suggests (as written, for display) and the fields they belong to."""
    report = case_report if isinstance(case_report, dict) else {}
    names: list[str] = []
    fields: set[str] = set()
    specialist = report.get("specialist")
    for item in (specialist.get("who") if isinstance(specialist, dict) else None) or []:
        who = item.get("who") if isinstance(item, dict) else None
        if not isinstance(who, str) or not who.strip():
            continue
        hit = fields_of(who)
        if hit:
            fields |= hit
            if who not in names:
                names.append(who)
    profile = report.get("profile")
    for case_type in (profile.get("types") if isinstance(profile, dict) else None) or []:
        field = _CASE_TYPE_FIELD.get(str(case_type))
        if field:
            fields.add(field)
    return names[:3], fields


def classify(specialty: str | None, kind: str | None, wanted: set[str]) -> Match:
    text = f"{specialty or ''}"
    if wanted and fields_of(text) & wanted:
        return "best"
    if is_general(text) or (not specialty and kind in ("clinic", "doctor")):
        return "general"
    return "other"


_ORDER = {"best": 0, "general": 1, "other": 2}


def rank(rows: Iterable[Any], wanted: set[str]) -> list[tuple[Any, Match]]:
    """Best match first, then general physicians, then the rest; within each, featured first, then nearest.

    A paid (featured) placement never lifts a partner above a better clinical match."""
    scored = [(r, classify(getattr(r, "specialty", None), getattr(r, "kind", None), wanted)) for r in rows]
    scored.sort(key=lambda x: (_ORDER[x[1]], not bool(getattr(x[0], "featured", False)), x[0].distance_km))
    return scored


__all__ = ["classify", "fields_of", "is_general", "rank", "wanted_from_report"]
