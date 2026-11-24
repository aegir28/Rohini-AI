"""Confirmed Case File: the short list of key facts a doctor is asked to confirm, from the FROZEN case report.

Pure and deterministic: no model, no network, no database. A fact is a line the report already shows, in the
report's own words ("as written"): a medicine as printed, a condition or allergy the RECORDS state (never the
ranked list of possibilities the report may carry), a result that needs attention, a date. Nothing here
interprets a record, adds a possible condition or says anything about treatment.

The key of a fact is a short hash of its kind and text, so the same report always yields the same keys and a
doctor's tap is tied to what was shown, not to a position in a list.
"""

import hashlib
import re
from typing import Any

MAX_FACTS = 40
_MAX_RESULTS = 8
_MAX_LABEL = 300
# Conditions the report only SUSPECTS are not facts from the records: never offered for confirmation.
_RECORDED = {"documented", "reported"}


def _en(text: Any) -> str:
    if isinstance(text, dict):
        value = text.get("en") or text.get("simple") or ""
        return str(value)
    return str(text) if isinstance(text, str) else ""


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:_MAX_LABEL]


def fact_key(kind: str, label: str) -> str:
    norm = re.sub(r"\s+", " ", label).strip().lower()
    return f"{kind}_{hashlib.sha256(f'{kind}|{norm}'.encode()).hexdigest()[:10]}"


def derive_facts(report: dict[str, Any]) -> list[dict[str, str]]:
    """The key facts of `report` as [{key, kind, label}], in reading order, with no duplicates."""
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(kind: str, label: str) -> None:
        label = _clean(label)
        if not label:
            return
        key = fact_key(kind, label)
        if key in seen or len(out) >= MAX_FACTS:
            return
        seen.add(key)
        out.append({"key": key, "kind": kind, "label": label})

    for card in report.get("prescription_cards") or []:
        if not isinstance(card, dict):
            continue
        parts = [str(card.get("name") or ""), str(card.get("dose") or ""), str(card.get("form") or "")]
        add("medicine", " ".join(p for p in parts if p))

    for area in report.get("findings_by_area") or []:
        for item in (area or {}).get("items") or []:
            if not isinstance(item, dict) or item.get("kind") != "condition":
                continue
            if item.get("certainty") not in _RECORDED:
                continue
            text = _en(item.get("text"))
            add("allergy" if "allerg" in text.lower() else "condition", text)

    results: list[tuple[bool, str]] = []
    for group in report.get("test_cards") or []:
        for test in (group or {}).get("tests") or []:
            if not isinstance(test, dict) or not test.get("name"):
                continue
            label = f"{test['name']} {test.get('value') or ''}".strip()
            if test.get("range"):
                label += f" ({test['range']})"
            if test.get("date"):
                label += f", {test['date']}"
            results.append((test.get("colour") in {"amber", "red"}, label))
    needing = [label for flagged, label in results if flagged]
    for label in (needing or [label for _, label in results])[: _MAX_RESULTS if needing else 4]:
        add("result", label)

    prescription = report.get("prescription")
    if isinstance(prescription, dict):
        if prescription.get("date"):
            add("date", str(prescription["date"]))
        follow_up = prescription.get("follow_up")
        if isinstance(follow_up, dict) and follow_up.get("date"):
            add("date", str(follow_up["date"]))
    return out
