"""The Completeness Map: every verified, important fact of the case has a place in the report.

For each verified ledger entry that matters (an abnormal or ordinary result, a medicine, a symptom, a diagnosis a
document states, an imaging study, a follow-up instruction, a red-flag symptom) the map says where the report shows
it: `default` (the simple view), `details` (inside "Show how Rohini AI checked this") or `missing`.

A report with a missing item fails the check. `repair` puts the item back from the ledger (one plain note line with the
source) and logs it for the administrator. Entries that are not verified are not facts and are never required. Pure code."""

import re
from dataclasses import dataclass
from typing import Any

from app.casemodel import cards
from app.casemodel.entities import UNREADABLE, CaseModel
from app.casemodel.guard import find_red_flags
from app.casemodel.labs import display_name
from app.casemodel.ledger import Ledger
from app.casemodel.quality import Fix

Where = str  # default | details | missing


@dataclass(frozen=True)
class MapItem:
    id: str
    kind: str
    label: str
    where: Where


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _words(s: str) -> list[str]:
    return [w for w in _norm(s).split() if len(w) > 3]


def build_map(report: dict[str, Any], case: CaseModel, led: Ledger) -> list[MapItem]:
    from app.casemodel.regress import visible_text

    def has(needle: str, hay: str) -> bool:
        return f" {needle} " in f" {hay} "  # whole words only ("alt" is not "salt")

    text = _norm(
        " ".join(
            visible_text(
                {
                    k: v
                    for k, v in report.items()
                    if k not in ("evidence_map", "quality_log", "labels", "ledger")
                }
            )
        )
    )
    default_text = _norm(
        " ".join(
            visible_text(
                {
                    k: report.get(k)
                    for k in (
                        "in_short",
                        "symptoms",
                        "rx_lines",
                        "tests_short",
                        "next_steps_short",
                        "conditions",
                        "urgent",
                    )
                }
            )
        )
    )
    card_names = {_norm(t["name"]) for g in report.get("test_cards") or [] for t in g.get("tests", [])}
    short_names = {
        _norm(a["text"]["en"].split(":")[0]) for a in (report.get("tests_short") or {}).get("attention", [])
    }
    med_names = {_norm(c["name"]) for c in report.get("prescription_cards") or []}
    sym_keys = {i.get("key") for i in report.get("symptoms") or []}
    items: list[MapItem] = []

    def add(eid: str, kind: str, label: str, where: Where) -> None:
        items.append(MapItem(eid, kind, label, where))

    for o in cards.latest_labs(case):
        if not led.verified(o.id):
            continue
        n = _norm(display_name(o.name))
        flagged = cards.test_status(o) not in ("normal", "negative", "not_judged")
        where = (
            "default"
            if n in short_names or (flagged and has(n, default_text))
            else "details"
            if n in card_names or has(n, text)
            else "missing"
        )
        add(o.id, "lab", display_name(o.name), where)
    for m in case.medications:
        if m.name == UNREADABLE or not led.verified(m.id):
            continue
        n = _norm(m.name)
        add(
            m.id,
            "medicine",
            m.name,
            "default" if n in med_names else "details" if has(n, text) else "missing",
        )
    for s in case.symptoms:
        if not led.verified(s.id):
            continue
        add(
            s.id,
            "symptom",
            s.name,
            "default" if s.key in sym_keys else "details" if has(_norm(s.name), text) else "missing",
        )
    for c in case.conditions:
        if c.source == "explicit" and c.certainty == "documented" and led.verified(c.id):
            add(c.id, "diagnosis", c.name, "details" if has(_norm(c.name), text) else "missing")
    for st in case.imaging:
        if led.verified(st.id) or st.source == "explicit":
            add(
                st.id,
                "imaging",
                st.modality,
                "details" if has(_norm(st.modality), text) or "x ray" in text else "missing",
            )
    for ev in case.events:
        blob = f"{ev.label} {ev.quote or ''}"
        if (
            ev.event_type == "treatment"
            and re.search(r"follow[- ]?up|review (?:in|after|on)", blob, re.I)
            and led.verified(ev.id)
        ):
            ws = _words(ev.label)[:4]
            hit = bool(ws) and sum(w in text for w in ws) >= max(1, len(ws) // 2)
            add(ev.id, "follow_up", ev.label[:60], "details" if hit else "missing")
    for rid in find_red_flags(case):
        u = report.get("urgent") or {}
        shown = bool(u.get("show")) and u.get("level", "emergency") == "emergency"
        add(rid, "red_flag", "warning sign", "default" if shown else "missing")
    return items


def missing(items: list[MapItem]) -> list[MapItem]:
    return [i for i in items if i.where == "missing"]


def repair(report: dict[str, Any], case: CaseModel, led: Ledger) -> list[Fix]:
    """Put each missing item back as one plain line from the ledger, with its source. The report is not shown without it."""
    fixes: list[Fix] = []
    notes = report.setdefault("notes", [])
    for item in missing(build_map(report, case, led)):
        e = led.get(item.id)
        if e is None:
            continue
        if item.kind == "red_flag":
            from app.casemodel.i18n import EMERGENCY

            report["urgent"] = {
                "show": True,
                "level": "emergency",
                "text": dict(EMERGENCY),
                "evidence": [item.id],
            }
        else:
            what = f"{e.label} {e.value or ''} {e.unit or ''}".strip()
            line = f"Also in your records: {what}."
            notes.append(
                {
                    "text": {"en": line, "simple": line, "hi": line, "hinglish": line, "translated": False},
                    "evidence": [item.id],
                    "badge": None,
                    "note": f"n_missing_{item.id}",
                }
            )
        fixes.append(
            Fix(
                "completeness_restored",
                item.kind,
                "a verified fact was missing from the report and was put back",
            )
        )
    return fixes
