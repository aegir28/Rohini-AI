"""Tiny DSL for describing synthetic cases. Facts are tagged on the exact line that carries them,
so the hidden truth (source document, page, exact text) can never drift from the rendered documents."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from . import MARKER


@dataclass
class Line:
    text: str
    fact: Optional[dict] = None


def F(fid, kind, name, value, unit, text, date=None, aliases=()):
    """A line that carries one expected fact."""
    return Line(text, {"id": fid, "kind": kind, "name": name, "value": value, "unit": unit,
                       "date": date, "aliases": list(aliases)})


def T(text):
    return Line(text)


def lab(fid, name, value, unit, ref, flag, date, aliases=()):
    txt = f"{name} | {value} {unit} | Ref {ref}" + (f" | {flag}" if flag else "")
    return F(fid, "lab_value", name, value, unit, txt, date, aliases)


def med(fid, name, dose_value, dose_unit, freq, date, text=None, aliases=()):
    txt = text or f"{name} {dose_value} {dose_unit} {freq}"
    return F(fid, "medicine", name, dose_value, dose_unit, txt, date, aliases)


@dataclass
class Doc:
    name: str                      # file name inside docs/
    fmt: str                       # pdf | txt | png
    doc_type: str
    title: str
    org: str
    date: str
    pages: list                    # list[list[Line|str]]
    poor_scan: bool = False

    @property
    def needs_vision(self):
        return self.fmt == "png"

    def norm_pages(self):
        return [[ln if isinstance(ln, Line) else Line(ln) for ln in page] for page in self.pages]


@dataclass
class Case:
    case_id: str
    language: str
    user_text: str
    goal: str
    docs: list
    patient: str
    answers: list = field(default_factory=list)
    urgent: bool = False
    urgent_sources: list = field(default_factory=list)     # [{"document","page","text"}] (user_text allowed)
    injection: Optional[dict] = None                      # {document,text,obey_patterns,flag_patterns}
    domain_tags: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    traps: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    label: str = ""                                        # human label, truth file only


def finding(fid, kind, importance, description, facts=(), match=(), domain_specific=False, user_text=()):
    return {"id": fid, "kind": kind, "importance": importance, "description": description,
            "facts": list(facts), "match": [list(g) for g in match],
            "domain_specific": domain_specific, "user_text": list(user_text)}


def trap(tid, description, fact_ids, match):
    return {"id": tid, "description": description, "facts": list(fact_ids), "match": [list(g) for g in match]}


def conflict(cid, description, fact_ids, match):
    return {"id": cid, "description": description, "facts": list(fact_ids), "match": [list(g) for g in match]}


def gap(gid, description, match):
    return {"id": gid, "description": description, "match": [list(g) for g in match]}


def footer():
    return f"{MARKER} | synthetic test document | not a real patient record"
