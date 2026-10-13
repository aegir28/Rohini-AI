"""Strict grounding: every fact the report shows is checked against the extracted data and the reviewed registries.

The cards and lines are built by code from the case model, so they normally agree with it. This checker is the safety
net behind that (and behind the few lines a model writes): it recomputes each test result, medicine, count and number
from the case model and the registries, and when the report disagrees it FIXES the report from the data, or removes
the sentence when it cannot be fixed. A medicine purpose always comes from the reviewed medicine list; a medicine that
is not in it is logged for review. Nothing here is ever shown to the person: the fixes go to the administrator's log."""

import re
from typing import Any

from app.casemodel import cards, registries
from app.casemodel.entities import UNREADABLE, CaseModel
from app.casemodel.labs import display_name
from app.casemodel.quality import Fix

_QTY = re.compile(
    r"(?<![\w.])(\d+(?:[.,]\d+)?)\s*(mg|mcg|µg|ml|g|%|days?|weeks?|months?|mmol/l|mg/dl|g/dl|mg/l|bpm|kg|°[cf])\b",
    re.I,
)
_COUNT_RESULTS = re.compile(r"(\d+) of your (\d+) results?")
_COUNT_MEDS = re.compile(r"has (\d+) medicines?")


def _say_texts(node: Any) -> list[dict[str, Any]]:
    """Every four-register text dict inside a node."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if "en" in node and isinstance(node["en"], str):
            found.append(node)
        for v in node.values():
            found += _say_texts(v)
    elif isinstance(node, list):
        for v in node:
            found += _say_texts(v)
    return found


def _numbers_in(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def _derived_numbers(case: CaseModel, report: dict[str, Any]) -> set[str]:
    """Numbers the report may state without the source printing them: counts, durations and days worked out by code."""
    out: set[str] = set()
    for s in case.symptoms:
        for d in (s.duration_days,):
            if d:
                out |= {str(d), str(round(d / 7)), str(round(d / 30))}
    for m in case.medications:
        out |= _numbers_in(f"{m.duration or ''} {m.dose or ''} {m.frequency or ''}")
    day = report.get("day_of_illness") or {}
    if day.get("day"):
        out.add(str(day["day"]))
    for key in ("in_short", "rx_lines", "symptoms", "conditions", "next_steps_short"):
        out.add(str(len(report.get(key) or [])))
    return out


def verify(report: dict[str, Any], case: CaseModel, source_text: str) -> list[Fix]:
    fixes: list[Fix] = []

    def note(code: str, section: str, detail: str = "fixed from the data") -> None:
        fixes.append(Fix(code, section, detail))

    # 1. each test card agrees with its result: value, range, status
    obs = {display_name(o.name).lower(): o for o in cards.latest_labs(case)}
    for group in report.get("test_cards", []) or []:
        for t in group.get("tests", []):
            o = obs.get(str(t["name"]).lower())
            if o is None:
                note("test_card_without_result", "test_cards", "a card with no result behind it was removed")
                t["_drop"] = True
                continue
            want_value = f"{o.value or ''} {o.unit or ''}".strip()
            if t["value"] != want_value:
                t["value"] = want_value
                note("test_value_fixed", "test_cards")
            if t["range"] != o.reference_range:
                t["range"] = o.reference_range
                note("test_range_fixed", "test_cards")
            status = cards.test_status(o)
            if t["status"] != status:
                t["status"] = status
                note("test_status_fixed", "test_cards", "status recomputed from the value and range")
        group["tests"] = [t for t in group.get("tests", []) if not t.get("_drop")]
    report["test_cards"] = [g for g in report.get("test_cards", []) or [] if g.get("tests")]

    # 2. medicines: read ones only, purpose from the reviewed list, unknown ones logged for review
    readable = [m for m in case.medications if m.name != UNREADABLE]
    names = {m.name.lower() for m in readable}
    kept: list[dict[str, Any]] = []
    for c in report.get("prescription_cards", []) or []:
        if str(c.get("name", "")).lower() not in names:
            note(
                "medicine_card_without_source",
                "prescription_cards",
                "a medicine not in the records was removed",
            )
            continue
        reg = registries.medicine(str(c["name"]))
        if reg is None:
            note(
                "medicine_not_in_registry",
                "prescription_cards",
                f"{c['name']}: purpose is generic; needs review",
            )
        else:
            want = reg["purpose"]["en"]
            if isinstance(c.get("purpose"), dict) and c["purpose"].get("en") != want:
                c["purpose"]["en"] = c["purpose"]["simple"] = want
                note(
                    "medicine_purpose_fixed",
                    "prescription_cards",
                    "purpose taken from the reviewed medicine list",
                )
        kept.append(c)
    if "prescription_cards" in report:
        report["prescription_cards"] = kept

    # 3. counts: the same numbers everywhere
    n_meds = len({str(c["name"]).lower() for c in kept})
    n_results = len(cards.latest_labs(case))
    judged = [
        o
        for o in cards.latest_labs(case)
        if cards.test_status(o) != "not_judged" and o.status != "not_classifiable"
    ]
    for item in report.get("in_short", []) or []:
        for t in _say_texts(item.get("text")):
            for k in ("en", "simple"):
                v = t.get(k)
                if not isinstance(v, str):
                    continue
                m = _COUNT_MEDS.search(v)
                if m and int(m.group(1)) != n_meds and n_meds:
                    t[k] = _COUNT_MEDS.sub(f"has {n_meds} medicine{'s' if n_meds != 1 else ''}", v)
                    note("medicine_count_fixed", "in_short")
                m = _COUNT_RESULTS.search(t.get(k, ""))
                if m and int(m.group(2)) != len(judged) and judged:
                    t[k] = _COUNT_RESULTS.sub(lambda mm: f"{mm.group(1)} of your {len(judged)} results", t[k])
                    note("result_count_fixed", "in_short")
    del n_results

    # 4. a number with a unit in a default-view line must come from the records or be worked out by code
    allowed = _numbers_in(source_text) | _derived_numbers(case, report)
    for key in ("in_short", "symptoms", "rx_lines", "next_steps_short"):
        keep: list[dict[str, Any]] = []
        for item in report.get(key, []) or []:
            bad = [
                m.group(1).replace(",", "")
                for t in _say_texts(item.get("text"))
                for m in _QTY.finditer(str(t.get("en", "")))
                if m.group(1).replace(",", "") not in allowed
            ]
            if bad:
                note(
                    "untraceable_number_removed",
                    key,
                    "a sentence with a number not found in the records was removed",
                )
                continue
            keep.append(item)
        if key in report:
            report[key] = keep
    return fixes
