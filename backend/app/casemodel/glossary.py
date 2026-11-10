"""The reviewed registries: registry/explanations.yaml (plain-language glossary), registry/abbreviations.yaml and
registry/analysis_profiles.yaml. Loaded once, validated, and read through small helpers. The model never writes these
lines; it writes only the case-specific ones."""

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.casemodel.i18n import Say
from app.core.yamlfast import safe_load

REGISTRY = Path(__file__).resolve().parents[3] / "registry"
_SECTIONS_WITH_PATTERNS = ("symptoms", "tests", "medicines")


class RegistryError(Exception):
    """registry_invalid. The message is a fixed code."""


def _load(name: str) -> dict[str, Any]:
    try:
        data = safe_load((REGISTRY / name).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RegistryError(f"registry_invalid:{name}") from exc
    if not isinstance(data, dict):
        raise RegistryError(f"registry_invalid:{name}")
    return data


def say(entry: Any) -> Say:
    """A `{en, hi, hinglish}` entry as the four registers (`simple` is the plain English, which is already simple)."""
    if isinstance(entry, str):
        return {"en": entry, "simple": entry, "hi": entry, "hinglish": entry}
    en = str(entry["en"])
    return {
        "en": en,
        "simple": str(entry.get("simple", en)),
        "hi": str(entry.get("hi", en)),
        "hinglish": str(entry.get("hinglish", en)),
    }


@lru_cache(maxsize=1)
def explanations() -> dict[str, Any]:
    data = _load("explanations.yaml")
    for section in _SECTIONS_WITH_PATTERNS:
        for key, entry in data[section].items():
            try:
                entry["_rx"] = [re.compile(p, re.I) for p in entry["patterns"]]
            except (re.error, KeyError, TypeError) as exc:
                raise RegistryError(f"registry_invalid:{section}.{key}") from exc
    return data


@lru_cache(maxsize=1)
def abbreviations() -> dict[str, Any]:
    return _load("abbreviations.yaml")


@lru_cache(maxsize=1)
def analysis_profiles() -> dict[str, Any]:
    return _load("analysis_profiles.yaml")


def match(section: str, text: str) -> str | None:
    """The key of the first glossary entry (symptom, test or medicine) whose patterns match `text`."""
    for key, entry in explanations()[section].items():
        if any(rx.search(text) for rx in entry["_rx"]):
            return str(key)
    return None


def all_matches(section: str, text: str) -> list[str]:
    return [str(k) for k, e in explanations()[section].items() if any(rx.search(text) for rx in e["_rx"])]


def group_title(group: str) -> Say:
    groups = explanations()["groups"]
    return say(groups.get(group) or groups["other"])


def expand_terms(text: str) -> str:
    """Short forms inside a line written out in plain words ("URTI" -> "infection of the nose and throat")."""
    terms = abbreviations()["terms"]
    out = text
    for abbr, spec in sorted(terms.items(), key=lambda kv: -len(kv[0])):
        if spec["kind"] in ("dose", "form"):
            continue
        out = re.sub(rf"(?<![\w/]){re.escape(abbr)}(?![\w/])", spec["meaning"], out, flags=re.I)
    return out


def plain_dose(code: str) -> str | None:
    """ "BD" / "1-0-1" / "TDS" in words: "twice a day"."""
    key = code.strip().lower()
    spec = abbreviations()["terms"].get(key)
    if spec and spec["kind"] == "dose":
        return str(spec["meaning"])
    m = re.fullmatch(r"([0-4])\s*-\s*([0-4])\s*-\s*([0-4])(?:\s*-\s*([0-4]))?", key)
    if m:
        parts = [int(x) for x in m.groups() if x is not None]
        n = sum(1 for p in parts if p)
        when = {
            3: ("in the morning", "in the afternoon", "at night"),
            4: ("in the morning", "at noon", "in the evening", "at night"),
        }.get(len(parts), ())
        slots = [w for w, p in zip(when, parts, strict=False) if p]
        if n == 0:
            return None
        times = {1: "once a day", 2: "twice a day", 3: "three times a day", 4: "four times a day"}.get(
            n, f"{n} times a day"
        )
        return f"{times} ({', '.join(slots)})" if slots else times
    return None
