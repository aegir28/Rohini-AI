"""The journey builder's shared state: the facts, the nodes added so far, and the helpers every section uses."""

import re
from collections.abc import Sequence

from app.docintel.normalize import NormalizedFact
from app.orchestration.image_evidence import ImageEvidence
from app.orchestration.journey_models import (
    S_MEDICINES,
    S_RECORDS,
    S_SUMMARY,
    S_SYMPTOMS,
    S_TESTS,
    JourneyNode,
    Priority,
)
from app.orchestration.journey_support import (
    _INTERPRETIVE,
    JourneyInputs,
    MedCard,
    TestRow,
    _content_words,
    covered_by,
    ev,
    similar,
)
from app.orchestration.own_description import is_own_description
from app.schemas.case import Medication


class BuilderBase:
    """State and small helpers every section of the journey builder shares."""

    def __init__(self, inp: JourneyInputs) -> None:
        self.inp = inp
        self.ctx = inp.context
        self.case = inp.context.case
        self.images: dict[str, ImageEvidence] = {e.doc_id: e for e in inp.images}
        # What an image appears to show is kept apart from what a document states: it has its own entries, so it is
        # not mixed into the records, the tests or the medicines.
        self.img_facts = [
            f
            for f in self.ctx.facts
            if f.verified and f.doc_id in self.images and f.category == "imaging_finding"
        ]
        image_fact_ids = {f.fact_id for f in self.img_facts}
        self.facts: dict[str, NormalizedFact] = {
            f.fact_id: f for f in self.ctx.facts if f.verified and f.fact_id not in image_fact_ids
        }
        self.own = [f for f in self.facts.values() if is_own_description(f.doc_id)]
        self.rec = [f for f in self.facts.values() if not is_own_description(f.doc_id)]
        self.nodes: list[JourneyNode] = []
        self.ids: set[str] = set()
        self.issues: list[tuple[Priority, str, str, list[str]]] = []  # priority, text, why, derived_from
        self.symptoms = [f for f in self.facts.values() if f.category == "symptom"]
        self.conditions = [f for f in self.facts.values() if f.category in ("diagnosis", "condition")]
        self.removed = set(inp.removed_claims)
        self.reports = list(inp.reports)
        self.med_cards: list[MedCard] = []
        self.test_rows: list[TestRow] = []
        self.present_tests: set[str] = set()
        self.symptom_groups: list[str] = []
        self.dropped_image_claims = 0
        self._dropped_image_texts: set[str] = set()
        self._key_finding_ids: set[str] = set()

    def _restated_record_node(self, statement: str, *, strict: bool) -> JourneyNode | None:
        """The records-section entry that already says all of `statement`, if it only restates a record fact.
        A sentence that interprets ("suggests", "may", "risk", "important") is a finding, never a restatement."""
        if _INTERPRETIVE.search(statement):
            return None
        pool = [
            n
            for n in self.nodes
            if n.section in (S_SUMMARY, S_RECORDS, S_MEDICINES, S_TESTS, S_SYMPTOMS)
            and n.kind == "patient_fact"
        ]
        if not covered_by(statement, [n.text for n in pool], 0.9 if strict else 0.75):
            return None
        words = _content_words(statement)
        return max(pool, key=lambda n: len(words & _content_words(n.text)), default=None)

    def drop_image_claim(self, text: str) -> None:
        """Count a sentence about an image that was left out (the same sentence reaching us twice counts once)."""
        key = " ".join(text.lower().split())
        if key not in self._dropped_image_texts:
            self._dropped_image_texts.add(key)
            self.dropped_image_claims += 1

    # node plumbing
    def add(self, node: JourneyNode) -> JourneyNode:
        if node.id not in self.ids:
            self.ids.add(node.id)
            self.nodes.append(node)
        return node

    def issue(self, priority: Priority, text: str, why: str, derived: Sequence[str]) -> None:
        if not any(similar(text, t) for _, t, _, _ in self.issues):
            self.issues.append((priority, text, why, list(dict.fromkeys(derived))))

    def nodes_ids_for_prescribed(self) -> list[str]:
        return [
            ev(f.fact_id)
            for f in self.facts.values()
            if f.category == "treatment_history"
            and re.search(r"prescri|medicine|tablet|medication", f.label, re.I)
        ]

    def _says_prescribed(self) -> bool:
        """The records or the person's own words say medicines were prescribed (whether or not they are named)."""
        return any(
            f.category == "treatment_history"
            and re.search(r"prescri|medicine|tablet|medication", f.label, re.I)
            for f in self.facts.values()
        )

    def _medication_facts(self) -> list[tuple[Medication, NormalizedFact]]:
        out = []
        for m in self.case.medications:
            f = self.facts.get(m.fact_ref)
            if f is not None:
                out.append((m, f))
        return out
