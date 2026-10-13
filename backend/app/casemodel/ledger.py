"""The Fact Ledger: one entry for every fact of a case, with where it came from and whether it is verified.

Every lab value, medicine, symptom, written diagnosis, imaging finding, event and code-made finding (a gap, a
discrepancy) is one entry: the value and unit, the normalised value and unit, the document, page and exact quote, who
produced it (extraction, a code rule, the person, a model reading an image), a verification status and a confidence.

* verified     the exact quote is in the document (or in the person's own words), it was read with enough confidence,
               and it does not clash with another entry. Only verified entries may stand behind a sentence of the report.
* unverified   the quote cannot be found, or only a model looking at an image said it (shown, if at all, with an
               "AI observation" label, never as a plain fact).
* conflicting  two entries of one test on one date disagree.
* unreadable   the two readings disagree, or the reading confidence is too low.

Pure code. `enforce` removes a report sentence whose every source is not verified and logs it for the administrator."""

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from app.casemodel import registries
from app.casemodel.entities import UNREADABLE, CaseModel, Entity
from app.casemodel.labs import per_ul
from app.casemodel.quality import Fix

Status = Literal["verified", "unverified", "conflicting", "unreadable"]
LOW_CONFIDENCE = 0.5
# Sections whose items are plain statements of fact: each item must stand on at least one verified ledger entry.
FACT_SECTIONS = ("in_short", "symptoms", "rx_lines", "prescription_cards", "test_cards", "conditions")


@dataclass
class LedgerEntry:
    id: str  # the entity id
    kind: str  # lab | medicine | symptom | diagnosis | imaging | event | procedure | gap | discrepancy | document
    label: str
    value: str | None
    unit: str | None
    norm_value: float | None
    norm_unit: str | None
    doc_id: str | None
    page: int | None
    quote: str | None
    producer: str  # extraction | code_rule | person | vision_model | specialist:<id> | interim_doctor
    status: Status
    confidence: float
    fact_id: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v not in (None, {}, [])}


@dataclass
class Ledger:
    entries: dict[str, LedgerEntry] = field(default_factory=dict)

    def get(self, entity_id: str) -> LedgerEntry | None:
        return self.entries.get(entity_id)

    def by_fact_id(self) -> dict[str, LedgerEntry]:
        return {e.fact_id: e for e in self.entries.values() if e.fact_id}

    def verified(self, entity_id: str) -> bool:
        e = self.entries.get(entity_id)
        return e is not None and e.status == "verified"

    def dump(self) -> list[dict[str, Any]]:
        return [e.as_dict() for e in self.entries.values()]

    @staticmethod
    def load(rows: list[dict[str, Any]]) -> "Ledger":
        led = Ledger()
        for r in rows:
            e = LedgerEntry(
                id=r["id"],
                kind=r.get("kind", "event"),
                label=r.get("label", ""),
                value=r.get("value"),
                unit=r.get("unit"),
                norm_value=r.get("norm_value"),
                norm_unit=r.get("norm_unit"),
                doc_id=r.get("doc_id"),
                page=r.get("page"),
                quote=r.get("quote"),
                producer=r.get("producer", "extraction"),
                status=r.get("status", "unverified"),
                confidence=float(r.get("confidence", 0.0)),
                fact_id=r.get("fact_id"),
                detail=r.get("detail") or {},
            )
            led.entries[e.id] = e
        return led

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for e in self.entries.values():
            out[e.status] = out.get(e.status, 0) + 1
        return out


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _quote_in(quote: str | None, source: str) -> bool:
    """The quote (or its first 40 letters and digits) is in the source text, ignoring spacing and punctuation."""
    if not quote:
        return False
    q, s = _squash(quote), _squash(source)
    return bool(q) and (q in s or q[:40] in s)


def _normalised(e: Entity) -> tuple[float | None, str | None]:
    """The value in a canonical unit (counts per microlitre, otherwise the registry unit), or (None, None)."""
    name = getattr(e, "name", "")
    val = getattr(e, "value_num", None)
    unit = getattr(e, "unit", None)
    if val is None:
        return None, None
    ul = per_ul(val, unit)
    if ul is not None:
        return ul, "per µL"
    key = registries.lab_analyte(name)
    if key:
        conv = registries.convert(key, val, unit)
        if conv is not None:
            return conv, str(registries.lab_ranges()["analytes"][key]["unit"])
    return val, unit


def build_ledger(case: CaseModel, source_text: str, own_text: str = "") -> Ledger:
    """The ledger of a case. `source_text` is the text of every document, `own_text` the person's own words."""
    led = Ledger()
    clashes = {e for d in case.discrepancies if d.rule_id == "R12" for e in d.related}
    for e in case.entities():
        kind = {
            "Observation": "lab",
            "MedicationStatement": "medicine",
            "Symptom": "symptom",
            "Condition": "diagnosis",
            "ImagingStudy": "imaging",
            "Event": "event",
            "Procedure": "procedure",
            "Gap": "gap",
            "Discrepancy": "discrepancy",
            "Document": "document",
            "AuthenticityFlag": "document",
        }.get(e.kind, "event")
        label = getattr(e, "name", None) or getattr(e, "label", None) or getattr(e, "text", None) or e.kind
        value = getattr(e, "value", None) if e.kind == "Observation" else getattr(e, "dose", None)
        unit = getattr(e, "unit", None)
        norm_v, norm_u = _normalised(e) if e.kind == "Observation" else (None, None)
        user = e.source == "user_reported"
        producer = (
            "person"
            if user
            else "vision_model"
            if e.source == "ai_observed"
            else "code_rule"
            if e.source == "derived" or kind in ("gap", "discrepancy")
            else "extraction"
        )
        haystack = own_text if user else source_text
        if e.source == "ai_observed":
            status: Status = "unverified"  # a model looking at a picture: shown only with its own label
        elif e.kind in ("Gap", "Discrepancy") or e.source == "derived":
            status = "verified"  # made by a code rule from other entries
        elif (e.kind == "Observation" and getattr(e, "unreadable", False)) or (
            e.kind == "MedicationStatement" and getattr(e, "name", "") == UNREADABLE
        ):
            status = "unreadable"
        elif e.id in clashes:
            status = "conflicting"
        elif e.confidence < LOW_CONFIDENCE and e.kind != "Document":
            status = "unreadable"
        elif (
            e.kind == "Document"
            or not (haystack.strip() or e.quote)
            or _quote_in(e.quote, haystack)
            or _quote_in(e.quote, source_text + " " + own_text)
        ):
            status = "verified"
        else:
            status = "unverified"
        led.entries[e.id] = LedgerEntry(
            id=e.id,
            kind=kind,
            label=str(label),
            value=None if value is None else str(value),
            unit=unit,
            norm_value=norm_v,
            norm_unit=norm_u,
            doc_id=e.doc_id,
            page=e.page,
            quote=e.quote,
            producer=producer,
            status=status,
            confidence=e.confidence,
            fact_id=e.fact_id,
            detail={
                "range": getattr(e, "reference_range", None),
                "range_source": getattr(e, "range_source", None),
            }
            if e.kind == "Observation"
            else {},
        )
    return led


def _evidence_ids(item: Any) -> list[str]:
    return [str(x) for x in item.get("evidence", [])] if isinstance(item, dict) else []


def enforce(report: dict[str, Any], led: Ledger) -> list[Fix]:
    """Remove a fact statement whose every source entry is unverified, conflicting or unreadable."""
    fixes: list[Fix] = []
    for section in FACT_SECTIONS:
        items = report.get(section)
        if not isinstance(items, list):
            continue
        kept = []
        for item in items:
            known = [k for i in _evidence_ids(item) if (k := led.get(i)) is not None]
            if known and not any(k.status == "verified" for k in known):
                fixes.append(
                    Fix("unverified_fact_removed", section, "no verified ledger entry behind the statement")
                )
                continue
            kept.append(item)
        report[section] = kept
    # test cards sit in groups
    for g in report.get("test_cards") or []:
        keep = []
        for t in g.get("tests", []):
            known = [k for i in t.get("evidence", []) if (k := led.get(i)) is not None]
            if known and not any(k.status == "verified" for k in known):
                fixes.append(
                    Fix("unverified_fact_removed", "test_cards", "no verified ledger entry behind the result")
                )
                continue
            keep.append(t)
        g["tests"] = keep
    return fixes


def admin_summary(led: Ledger) -> list[dict[str, Any]]:
    """Counts only, for the administrator's quality log (never the text of any entry)."""
    return [{"kind": "ledger", "entries": len(led.entries), **led.counts()}]
