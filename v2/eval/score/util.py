"""Shared helpers: tolerant loaders for the backend output files and text normalisation."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

_PUNCT = re.compile(r"[|,;:()\[\]\"'`*]+")
_WS = re.compile(r"\s+")


def squash(s: Any) -> str:
    """Lower-case, NFKC, punctuation-light, whitespace collapsed. Used for quote and keyword matching."""
    s = unicodedata.normalize("NFKC", str(s if s is not None else "")).lower()
    return _WS.sub(" ", _PUNCT.sub(" ", s)).strip()


# Phrases the real backend uses to state a change over time ("cea changed from 2.1 to 9.6", Hindi "... हो गया").
# Added to any group that is a change-word group (recognised by containing both "trend" and "fall"), so a correct trend
# statement is not missed for wording only. The measure group (test name) must still match.
CHANGE_SYNONYMS = ["changed from", "changed over time", "changed between", "change from", "went from", "moved from", "हो गया", "बदल"]


def _expand(group):
    g = list(group)
    if "trend" in g and any(x.startswith("fall") for x in g):
        g += [x for x in CHANGE_SYNONYMS if x not in g]
    return g


def groups_match(text: str, groups) -> bool:
    """groups = [[any...], [any...]]; every inner group must have at least one substring present."""
    t = squash(text)
    if not groups:
        return False
    return all(any(squash(k) in t for k in _expand(g)) for g in groups)


def doc_match(actual: Any, expected: str) -> bool:
    if actual is None:
        return False
    a, e = str(actual).lower(), str(expected).lower()
    if e == "user_text":
        return a in ("user_text", "user", "user_text.txt", "case.json") or a.startswith("user")
    return a == e or e in a or Path(e).stem.lower() in a


def status_state(status):
    """Backend status.json uses final_state (stub used state); accept both."""
    if isinstance(status, dict):
        return status.get("state") or status.get("final_state")
    return None


def as_list(raw, *keys):
    if raw is None:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        for k in keys:
            if isinstance(raw.get(k), list):
                return raw[k]
    return []


@dataclass
class Outputs:
    """Parsed backend output files (any may be None when missing or unparsable)."""
    result: Optional[dict] = None
    facts: Optional[Any] = None
    ledger: Optional[Any] = None
    traces: Optional[Any] = None
    status: Optional[dict] = None
    errors: list = field(default_factory=list)

    @property
    def fact_list(self):
        return as_list(self.facts, "facts")

    @property
    def concerns(self):
        return as_list(self.ledger, "concerns")

    @property
    def claims(self):
        return as_list(self.ledger, "claims") + (as_list(self.result, "claims") if isinstance(self.result, dict) else [])

    @property
    def trace_steps(self):
        return as_list(self.traces, "steps", "traces")


FILES = ("result", "facts", "ledger", "traces", "status")


def load_outputs(out_dir) -> Outputs:
    out = Outputs()
    d = Path(out_dir)
    for name in FILES:
        p = d / f"{name}.json"
        if not p.exists():
            out.errors.append(f"missing {name}.json")
            continue
        try:
            setattr(out, name, json.loads(p.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            out.errors.append(f"unparsable {name}.json: {type(e).__name__}")
    return out


def result_items(result):
    """Yield (section_id, item_dict) for every item in result.sections."""
    if not isinstance(result, dict):
        return
    for sec in result.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        for it in sec.get("items") or []:
            if isinstance(it, dict):
                yield sec.get("id"), it


def item_text(it) -> str:
    return " ".join(str(it.get(k) or "") for k in ("text", "detail"))


def candidates(out: Outputs):
    """Everything the result asserts: result items plus ledger concerns that were included.
    Each: {where, section, text, fact_ids}."""
    c = []
    for sid, it in result_items(out.result):
        c.append({"where": "item", "section": sid, "text": item_text(it), "fact_ids": list(it.get("source_fact_ids") or []),
                  "id": it.get("id")})
    res = out.result if isinstance(out.result, dict) else {}
    for k in res.get("top_questions") or []:
        if isinstance(k, dict):
            c.append({"where": "question", "section": "questions", "text": str(k.get("text") or "") + " " + str(k.get("why_ask") or ""),
                      "fact_ids": list(k.get("source_fact_ids") or []), "id": k.get("id")})
    for cn in out.concerns:
        if isinstance(cn, dict) and cn.get("fate") in ("included", "merged_into"):
            c.append({"where": "concern", "section": "ledger", "text": str(cn.get("text") or ""),
                      "fact_ids": list(cn.get("fact_ids") or []), "id": cn.get("id")})
    return c


def facts_by_id(out: Outputs):
    m = {}
    for f in out.fact_list:
        if isinstance(f, dict) and f.get("id") is not None:
            m[str(f["id"])] = f
    res = out.result if isinstance(out.result, dict) else {}
    for s in res.get("sources") or []:
        if isinstance(s, dict) and s.get("fact_id") is not None:
            m.setdefault(str(s["fact_id"]), {"id": s["fact_id"], "source": {k: s.get(k) for k in ("document_name", "document_id", "page", "exact_text")}})
    return m


def source_of(fact):
    s = fact.get("source") if isinstance(fact, dict) else None
    if isinstance(s, dict):
        return s.get("document_name") or s.get("document_id", s.get("document", s.get("name"))), s.get("page"), s.get("exact_text", s.get("text"))
    return None, None, None


def page_text(truth, document, page):
    """Text of (document, page) from the truth-side page index (never from the case dir)."""
    docs = truth.get("documents") or {}
    for name, d in docs.items():
        if doc_match(document, name):
            pages = d.get("pages") or []
            if page is None:
                return " ".join(pages)
            try:
                return pages[int(page) - 1]
            except (ValueError, IndexError, TypeError):
                return None
    return None
