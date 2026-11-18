"""The Health Book: everything a person's finished reports say about them, in one place and in date order.

A single report answers "what does this record say?". The Health Book answers what no single report can: how a test
value moved over months, what happened when, which medicines were written down, which tests are still to be done and
which questions have not been asked yet. It is put together from the reports already stored for the person's cases
(row-level security decides which those are), by plain code: no model call and no new reading of any document.

It shows results only. No source ids, no step names, nothing about how a review was made, and never a judgement or
advice: a line says what a record says and where a number sits against the laboratory's PRINTED range, and points to
the doctor for what it means."""

import re
from dataclasses import dataclass, field
from typing import Any

from app.casemodel.trends import LANGS, person_trends

MAX_HISTORY = 60
MAX_MEDICINES = 40
MAX_TESTS = 20
MAX_CASES_TO_ASK = 12
MAX_TO_COLLECT = 15
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
# The lane names the reports use for dated items, as fixed keys the app translates.
_LANE = {
    "Events": "event",
    "Imaging": "imaging",
    "Tests and notes": "test",
    "Medicines": "medicine",
    "Symptoms": "symptom",
}


@dataclass(slots=True)
class ReportIn:
    """One finished report of one case: what the Health Book needs from it."""

    case_id: str
    title: str
    updated: str  # ISO date of the case's last change
    report: dict[str, Any]
    # (text, status) of each question of that review, with the person's own status laid over it
    questions: list[tuple[str, str]] = field(default_factory=list)


def _text(value: Any, lang: str) -> str:
    """A report line in the asked language (the reports hold each line in the four registers)."""
    if isinstance(value, dict):
        for key in (lang, "simple", "en"):
            found = value.get(key)
            if isinstance(found, str) and found.strip():
                return found.strip()
        return ""
    return value.strip() if isinstance(value, str) else ""


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().casefold())


def history(reports: list[ReportIn]) -> list[dict[str, Any]]:
    """Every dated item of every report, newest first, each once."""
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, Any]] = []
    for r in reports:
        for spec in r.report.get("visuals") or []:
            if spec.get("type") != "swimlane_timeline":
                continue
            for item in (spec.get("data") or {}).get("items") or []:
                date, label = item.get("date"), item.get("label")
                if (
                    not isinstance(date, str)
                    or not _DATE.match(date)
                    or not isinstance(label, str)
                    or not label.strip()
                ):
                    continue
                key = (date[:10], _norm(label))
                if key in seen:
                    continue
                seen.add(key)
                out.append(
                    {
                        "date": date[:10],
                        "label": label.strip(),
                        "kind": _LANE.get(str(item.get("lane")), "event"),
                        "case_id": r.case_id,
                    }
                )
    out.sort(key=lambda i: i["date"], reverse=True)
    return out[:MAX_HISTORY]


def medicines(reports: list[ReportIn], lang: str) -> list[dict[str, Any]]:
    """The medicines the records name, each once, from the newest report that names it. This is what was WRITTEN in a
    record on a date; it does not say a medicine is being taken now."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for r in reports:  # newest first
        for m in r.report.get("medicines") or []:
            name = _text(m.get("text"), lang)
            key = _norm(_text(m.get("text"), "en") or name)
            if not name or key in seen:
                continue
            seen.add(key)
            row: dict[str, Any] = {"name": name, "case_id": r.case_id, "seen_on": r.updated}
            if isinstance(m.get("frequency"), str) and m["frequency"].strip():
                row["frequency"] = m["frequency"].strip()
            out.append(row)
    return out[:MAX_MEDICINES]


def pending_tests(reports: list[ReportIn], lang: str) -> list[dict[str, Any]]:
    """Tests a record asked for that no record shows as done, each once, from the newest report that lists it."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for r in reports:
        for t in r.report.get("tests") or []:
            if t.get("status") != "not_done":
                continue
            text = _text(t.get("text"), lang)
            key = _norm(_text(t.get("text"), "en") or text)
            if not text or key in seen:
                continue
            seen.add(key)
            out.append({"text": text, "case_id": r.case_id})
    return out[:MAX_TESTS]


def to_collect(reports: list[ReportIn], lang: str) -> list[dict[str, Any]]:
    """Records worth asking a hospital or lab for, from every case, each wording once (newest case first). Built by
    `app.casemodel.requests` at report time; this only reads the report's own `record_requests` field."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for r in reports:
        for item in r.report.get("record_requests") or []:
            text = _text(item.get("text"), lang)
            key = _norm(_text(item.get("text"), "en") or text)
            if not text or key in seen:
                continue
            seen.add(key)
            out.append({"text": text, "kind": item.get("kind", "result"), "case_id": r.case_id})
    return out[:MAX_TO_COLLECT]


def to_ask(reports: list[ReportIn]) -> list[dict[str, Any]]:
    """Per case: how many of its questions the person has not asked yet (cases with none are left out)."""
    out = []
    for r in reports:
        open_ = sum(1 for _, status in r.questions if status == "not_asked")
        if open_:
            out.append({"case_id": r.case_id, "title": r.title, "open": open_, "total": len(r.questions)})
    return out[:MAX_CASES_TO_ASK]


def build(reports: list[ReportIn], lang: str = "en") -> dict[str, Any]:
    """`reports` newest first. The whole book in `lang` (English when the language is not one of the three)."""
    lang = lang if lang in LANGS else "en"
    dates = sorted(r.updated for r in reports if _DATE.match(r.updated))
    return {
        "reports_used": len(reports),
        "since": dates[0][:10] if dates else None,
        "trends": person_trends([(r.case_id, r.report) for r in reports], lang),
        "history": history(reports),
        "medicines": medicines(reports, lang),
        "pending_tests": pending_tests(reports, lang),
        "to_ask": to_ask(reports),
        "to_collect": to_collect(reports, lang),
    }
