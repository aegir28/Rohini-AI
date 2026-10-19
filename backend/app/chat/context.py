"""The ONLY material the chat may answer from: one case's report (case_report.v3), its Fact Ledger, and the person's own
review of their printed prescription lines. Everything is read in the caller's user session, so row-level security is the
access control. Prescription MARKS are never included: they are observations on a page, not facts about a person.

`build_context` is pure (testable without a database); `load_context` reads the artifacts.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.auth.dependencies import CurrentUser

MAX_LINES_PER_SECTION: Final = 10
MAX_LINE_CHARS: Final = 240
MAX_LEDGER_FACTS: Final = 40
_REGISTERS = (
    "simple",
    "en",
)  # the plainest English wording; the model writes the reply in the person's language
_PROSE_KEYS = (
    "text",
    "title",
    "summary",
    "name",
    "dose",
    "how_short",
    "purpose",
    "until",
    "form",
    "value",
    "range",
    "status_word",
    "why",
    "label",
    "normal_line",
    "headline",
    "note",
)
# Where each report key belongs, in the words of the section a reply names.
_SECTION_KEYS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    ("in_short", ("in_short",)),
    ("symptoms", ("symptoms",)),
    ("conditions", ("conditions", "conditions_note")),
    ("prescription", ("prescription_cards", "rx_lines")),
    ("tests", ("test_cards", "tests_short")),
    ("next_steps", ("next_steps_short", "next_steps")),
    ("urgent_help", ("seek_help",)),
    ("gaps", ("gaps",)),
    ("questions", ("questions",)),
)
_KIND_SECTION: Final[dict[str, str]] = {
    "medicine": "prescription",
    "lab": "tests",
    "symptom": "symptoms",
    "imaging": "tests",
    "diagnosis": "in_short",
    "procedure": "in_short",
    "event": "in_short",
    "gap": "gaps",
}


@dataclass(frozen=True, slots=True)
class CaseContext:
    # section id -> short plain lines of what the report says there
    sections: dict[str, list[str]] = field(default_factory=dict)
    # verified Fact Ledger facts: (section, "label: value unit")
    facts: list[tuple[str, str]] = field(default_factory=list)
    # printed prescription lines the person confirmed or corrected
    reviewed_lines: list[str] = field(default_factory=list)
    # plain English names of the medicines, symptoms and conditions (used to find the right background passages)
    terms: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.sections and not self.facts

    def render(self) -> str:
        """The text the model sees. Plain headed lists; ids are the section ids the reply must name."""
        out: list[str] = []
        for section, lines in self.sections.items():
            out.append(f"[{section}]")
            out += [f"- {line}" for line in lines]
        if self.facts:
            out.append("[fact_ledger] (verified facts read from the person's documents)")
            out += [f"- ({section}) {line}" for section, line in self.facts]
        if self.reviewed_lines:
            out.append("[prescription_check] (printed prescription lines the person confirmed or corrected)")
            out += [f"- {line}" for line in self.reviewed_lines]
        return "\n".join(out)


def _plain(value: Any) -> str | None:
    """A register dict ({en, simple, hi, hinglish}) or a string as one short English line."""
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, dict):
        for register in _REGISTERS:
            v = value.get(register)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return None


def _collect(value: Any, out: list[str], depth: int = 0) -> None:
    if depth > 4 or len(out) >= MAX_LINES_PER_SECTION * 3:
        return
    if isinstance(value, list):
        for item in value:
            _collect(item, out, depth + 1)
    elif isinstance(value, dict):
        direct = _plain(value)
        if direct is not None and not any(k in value for k in ("name", "tests", "current", "second")):
            out.append(direct)
            return
        parts: list[str] = []
        for key in _PROSE_KEYS:
            if key in value:
                piece = _plain(value[key])
                if piece and piece not in parts:
                    parts.append(piece)
        if parts:
            out.append(": ".join(parts[:2]) + (" - " + " ".join(parts[2:]) if len(parts) > 2 else ""))
        for key in ("tests", "attention", "current", "second", "items"):
            if key in value and isinstance(value[key], list):
                _collect(value[key], out, depth + 1)
    elif isinstance(value, str) and value.strip():
        out.append(value.strip())


def _lines(value: Any) -> list[str]:
    raw: list[str] = []
    _collect(value, raw)
    seen: dict[str, None] = {}
    for line in raw:
        seen.setdefault(" ".join(line.split())[:MAX_LINE_CHARS], None)
    return list(seen)[:MAX_LINES_PER_SECTION]


def _fact_line(entry: dict[str, Any]) -> str | None:
    label = str(entry.get("label") or "").strip()
    if not label or entry.get("kind") == "document":
        return None
    value = " ".join(str(entry[k]) for k in ("value", "unit") if entry.get(k))
    return f"{label}: {value}".strip(": ") if value else label


def build_context(
    report: dict[str, Any] | None,
    ledger: list[dict[str, Any]] | None = None,
    reviewed_lines: list[str] | None = None,
) -> CaseContext:
    sections: dict[str, list[str]] = {}
    for section, keys in _SECTION_KEYS:
        lines: list[str] = []
        for key in keys:
            if report and key in report:
                lines += _lines(report[key])
        if section == "urgent_help" and report and isinstance(report.get("urgent"), dict):
            lines = [*_lines(report["urgent"].get("text")), *lines]
        if lines:
            sections[section] = list(dict.fromkeys(lines))[:MAX_LINES_PER_SECTION]
    facts: list[tuple[str, str]] = []
    for entry in ledger or []:
        if entry.get("status") != "verified":
            continue
        line = _fact_line(entry)
        if line:
            facts.append((_KIND_SECTION.get(str(entry.get("kind")), "in_short"), line[:MAX_LINE_CHARS]))
        if len(facts) >= MAX_LEDGER_FACTS:
            break
    terms: list[str] = []
    for entry in ledger or []:
        if entry.get("kind") in ("medicine", "symptom", "diagnosis") and entry.get("label"):
            terms.append(str(entry["label"]))
    for line in (sections.get("conditions") or [])[:3]:
        terms.append(line.split(":")[0])
    return CaseContext(
        sections=sections,
        facts=facts,
        reviewed_lines=[r[:MAX_LINE_CHARS] for r in (reviewed_lines or [])][:10],
        terms=list(dict.fromkeys(terms))[:12],
    )


async def load_context(conn: AsyncConnection, user: CurrentUser, case_id: Any) -> CaseContext | None:
    """The newest finished report of the caller's case, or None when there is none yet."""
    row = (
        await conn.execute(
            text(
                "select run_id, payload from public.analysis_artifacts where case_id = :c and owner_user_id = :o"
                " and kind = 'case_report' order by created_at desc limit 1"
            ),
            {"c": case_id, "o": user.user_id},
        )
    ).first()
    if row is None:
        return None
    payload = row[1] if isinstance(row[1], dict) else json.loads(row[1])
    ledger_row = (
        await conn.execute(
            text(
                "select payload from public.analysis_artifacts where run_id = :r and owner_user_id = :o"
                " and kind = 'fact_ledger' limit 1"
            ),
            {"r": row[0], "o": user.user_id},
        )
    ).first()
    entries: list[dict[str, Any]] = []
    if ledger_row is not None:
        body = ledger_row[0] if isinstance(ledger_row[0], dict) else json.loads(ledger_row[0])
        entries = [e for e in body.get("entries", []) if isinstance(e, dict)]
    return build_context(payload, entries, [])
