"""Load a case-model input file (documents as text plus the verified facts) into a `CaseModel`, rule-checked.

Used by the evaluation harness, the unit tests and the smoke test. The same three calls run in the pipeline stage."""

import json
from pathlib import Path
from typing import Any

from app.casemodel import crosscheck
from app.casemodel.build import FactIn, SourceDoc, build_case
from app.casemodel.entities import CaseModel
from app.casemodel.rules import run_rules


def read_input(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def docs_and_facts(data: dict[str, Any]) -> tuple[list[SourceDoc], list[FactIn]]:
    docs = [
        SourceDoc(
            doc_id=d["doc_id"],
            kind=d["kind"],
            pages=list(d.get("pages", [])),
            image_type=d.get("image_type"),
            label=d.get("label"),
            observations=[(o[0], float(o[1])) for o in d.get("observations", [])],
        )
        for d in data["docs"]
    ]
    facts = [FactIn(**f) for f in data.get("facts", [])]
    return docs, facts


def case_and_report(data: dict[str, Any]) -> tuple[CaseModel, str, crosscheck.CrossReport]:
    """(rule-checked case model, the source text, what the two readings did). The facts are the model's reading
    compared with the code's reading of the same text (see crosscheck.py)."""
    docs, facts = docs_and_facts(data)
    facts, rep = crosscheck.reconcile(docs, facts)
    own = str(data.get("own_text", ""))
    case = run_rules(build_case(str(data["case_id"]), docs, facts, own))
    source_text = "\n".join([*(d.text for d in docs), own])
    return case, source_text, rep


def case_from_input(data: dict[str, Any]) -> tuple[CaseModel, str]:
    """(rule-checked case model, the full source text of every document and the person's own words)."""
    case, source_text, _rep = case_and_report(data)
    return case, source_text
