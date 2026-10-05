"""The evidence index: how a specialist (or a test) asks "which facts, pages and events are relevant?".

Today it is deterministic filtering over normalised facts. It is an INTERFACE first: `EvidenceIndex` takes an
`EvidenceQuery` and returns an `EvidenceResult`, so a semantic (embedding) index can later answer the same
query without changing what a specialist asks for or receives. Nothing here ranks by meaning, and only facts
whose trail was verified against their page are returned unless the caller explicitly asks otherwise.
"""

import re
from collections.abc import Sequence
from typing import Annotated, Protocol

from pydantic import Field

from app.docintel.contracts import FactCategory
from app.docintel.normalize import FactConflict, NormalizedFact
from app.docintel.timeline import Timeline, TimelineEvent, build_timeline
from app.schemas.common import Id, PageNumber, WireModel

# Query facets other code uses by name; each is just a set of fact categories (no specialty is named here).
FACETS: dict[str, frozenset[str]] = {
    "medications": frozenset({"medication"}),
    "labs": frozenset({"lab_result"}),
    "imaging": frozenset({"imaging_finding"}),
    "pathology": frozenset({"pathology_finding"}),
    "symptoms": frozenset({"symptom"}),
    "diagnoses": frozenset({"diagnosis", "condition"}),
    "procedures": frozenset({"procedure", "surgery"}),
    "history": frozenset({"history", "treatment_history", "hospitalization", "encounter"}),
    "allergies": frozenset({"allergy"}),
    "vitals": frozenset({"vital_sign", "measurement"}),
    "recommendations": frozenset({"recommendation"}),
}
_WORD = re.compile(r"[a-z0-9]+")


class EvidenceQuery(WireModel):
    categories: list[FactCategory] = Field(default_factory=list)  # empty: any category
    doc_ids: list[Id] = Field(default_factory=list)  # empty: any document
    terms: list[str] = Field(default_factory=list)  # every term must appear in the fact's own words
    date_from: str | None = None  # ISO day; facts whose date range overlaps [date_from, date_to]
    date_to: str | None = None
    include_undated: bool = True
    verified_only: bool = True
    limit: Annotated[int, Field(ge=1, le=500)] = 200


class PageRef(WireModel):
    doc_id: Id
    page: PageNumber
    fact_ids: list[Id]


class EvidenceResult(WireModel):
    facts: list[NormalizedFact]
    pages: list[PageRef]  # the documents and pages those facts come from, in document/page order
    truncated: bool


class EvidenceIndex(Protocol):
    """Implemented today by `StructuredEvidenceIndex`; a semantic index can implement the same method."""

    async def query(self, query: EvidenceQuery) -> EvidenceResult: ...


def _text(f: NormalizedFact) -> set[str]:
    parts = [f.label, f.snippet, f.value or "", f.unit or ""]
    if f.detail is not None:
        parts += [str(v) for v in f.detail.model_dump(exclude_none=True).values() if isinstance(v, str)]
    return set(_WORD.findall(" ".join(parts).casefold()))


def _overlaps(f: NormalizedFact, lo: str | None, hi: str | None) -> bool:
    if not f.date.known:
        return False
    start, end = f.date.start or "", f.date.end or f.date.start or ""
    return (lo is None or end >= lo) and (hi is None or start <= hi)


class StructuredEvidenceIndex:
    def __init__(self, facts: Sequence[NormalizedFact], conflicts: Sequence[FactConflict] = ()) -> None:
        self._facts = list(facts)
        self._conflicts = list(conflicts)
        self._by_id = {f.fact_id: f for f in self._facts}

    async def query(self, query: EvidenceQuery) -> EvidenceResult:
        return self.run(query)

    def run(self, query: EvidenceQuery) -> EvidenceResult:
        wanted = {w for t in query.terms for w in _WORD.findall(t.casefold())}
        dated_filter = query.date_from is not None or query.date_to is not None
        hits: list[NormalizedFact] = []
        for f in self._facts:
            if query.verified_only and not f.verified:
                continue
            if query.categories and f.category not in query.categories:
                continue
            if query.doc_ids and f.doc_id not in query.doc_ids:
                continue
            if wanted and not wanted <= _text(f):
                continue
            if dated_filter and not (
                _overlaps(f, query.date_from, query.date_to) or (query.include_undated and not f.date.known)
            ):
                continue
            hits.append(f)
        hits.sort(key=lambda f: (f.doc_id, f.page, f.fact_id))
        truncated = len(hits) > query.limit
        hits = hits[: query.limit]
        pages: dict[tuple[str, int], list[str]] = {}
        for f in hits:
            pages.setdefault((f.doc_id, f.page), []).append(f.fact_id)
        return EvidenceResult(
            facts=hits,
            pages=[PageRef(doc_id=d, page=p, fact_ids=ids) for (d, p), ids in pages.items()],
            truncated=truncated,
        )

    # ── the named questions a specialist asks ──
    def facet(self, name: str, **filters: object) -> EvidenceResult:
        return self.run(EvidenceQuery(categories=sorted(FACETS[name]), **filters))  # type: ignore[arg-type]

    def medications(self) -> EvidenceResult:
        return self.facet("medications")

    def labs(self) -> EvidenceResult:
        return self.facet("labs")

    def imaging(self) -> EvidenceResult:
        return self.facet("imaging")

    def pathology(self) -> EvidenceResult:
        return self.facet("pathology")

    def fact(self, fact_id: str) -> NormalizedFact | None:
        return self._by_id.get(fact_id)

    def conflicts_for(self, fact_ids: Sequence[str]) -> list[FactConflict]:
        ids = set(fact_ids)
        return [c for c in self._conflicts if ids & set(c.fact_ids)]

    def timeline(self, fact_ids: Sequence[str] | None = None) -> Timeline:
        """The timeline of the verified facts (all, or only `fact_ids`); events keep their fact ids."""
        keep = None if fact_ids is None else set(fact_ids)
        facts = [f for f in self._facts if f.verified and (keep is None or f.fact_id in keep)]
        return build_timeline(facts, self._conflicts)

    def timeline_events(self, fact_ids: Sequence[str]) -> list[TimelineEvent]:
        t = self.timeline(fact_ids)
        return [*t.events, *t.undated]

    def trace(self, fact_id: str) -> tuple[str, int, str] | None:
        """fact -> (document id, page, quoted snippet): where a finding that cites this fact comes from."""
        f = self._by_id.get(fact_id)
        return None if f is None else (f.doc_id, f.page, f.snippet)
