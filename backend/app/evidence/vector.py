"""Vector retrieval over the curated reference library.

* `InMemoryVectorRetriever` ranks the library by cosine similarity in process (tests, demos, fallback).
* `PgVectorRetriever` asks Postgres (pgvector) through the SECURITY DEFINER `search_reference_chunks`, on
  the system path. Only a query vector leaves the process: no text, no person, no case id.
* `sync_library` loads the library into `reference_chunks` through `upsert_reference_chunk` (idempotent).

Both return `EvidenceItem`s of origin `external_reference`, best first, ranks 1..n, at most `k`. A query with
no usable words returns nothing rather than a meaningless nearest neighbour.
"""

from collections.abc import Sequence

from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.evidence.contracts import EvidenceItem, RetrievalQuery, RetrievedEvidence
from app.evidence.embedding import MIN_SIMILARITY, Embedder, cosine, is_zero
from app.evidence.library import Library, Passage, chunk_id, passages
from app.schemas.common import ExternalSource


def _literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.8g}" for v in vector) + "]"


def _item(source: ExternalSource) -> EvidenceItem:
    return EvidenceItem(id=source.id, origin="external_reference", external_source=source)


class InMemoryVectorRetriever:
    def __init__(self, embedder: Embedder, library: Library) -> None:
        self._embedder = embedder
        self._passages: list[Passage] = passages(library)
        self._vectors = embedder.embed([p.external.snippet for p in self._passages])

    async def retrieve(self, query: RetrievalQuery) -> list[RetrievedEvidence]:
        if query.origin == "patient_document":
            return []
        (q,) = self._embedder.embed([query.text])
        if is_zero(q):
            return []
        scored = [
            (cosine(q, v), p)
            for p, v in zip(self._passages, self._vectors, strict=True)
            if query.scopes is None or p.scope in query.scopes
        ]
        scored = [(s, p) for s, p in scored if s >= MIN_SIMILARITY]
        scored.sort(key=lambda sp: (-sp[0], sp[1].source_id, sp[1].chunk_index))
        return [
            RetrievedEvidence(item=_item(p.external), score=round(s, 6), rank=rank)
            for rank, (s, p) in enumerate(scored[: query.k], start=1)
        ]


class PgVectorRetriever:
    def __init__(self, database: Database, embedder: Embedder) -> None:
        self._database, self._embedder = database, embedder

    async def retrieve(self, query: RetrievalQuery) -> list[RetrievedEvidence]:
        if query.origin == "patient_document":
            return []
        (q,) = self._embedder.embed([query.text])
        if is_zero(q):
            return []
        # ONE read-only statement: no BEGIN/COMMIT around it (two round trips fewer per search).
        async with self._database.system_statement(SystemOperation.EVIDENCE_REFERENCE) as connection:
            rows = (
                await connection.execute(
                    text(
                        "select source_id, chunk_index, title, publisher, year, content, distance "
                        "from public.search_reference_chunks("
                        "cast(:q as extensions.vector), :k, cast(:scopes as text[]))"
                    ),
                    {"q": _literal(q), "k": query.k, "scopes": query.scopes},
                )
            ).all()
        out: list[RetrievedEvidence] = []
        for rank, row in enumerate(rows, start=1):
            if 1.0 - row.distance < MIN_SIMILARITY:  # noise, not evidence
                continue
            source = ExternalSource(
                id=chunk_id(row.source_id, row.chunk_index),
                title=row.title,
                publisher=row.publisher,
                year=row.year,
                licence="synthetic-demo",
                section="",
                snippet=row.content,
            )
            out.append(RetrievedEvidence(item=_item(source), score=round(1.0 - row.distance, 6), rank=rank))
        return out


async def sync_library(database: Database, embedder: Embedder, library: Library) -> int:
    """Idempotently loads every passage; returns how many were written."""
    chunks = passages(library)
    vectors = embedder.embed([p.external.snippet for p in chunks])
    async with database.system_session(SystemOperation.EVIDENCE_REFERENCE) as connection:
        for p, v in zip(chunks, vectors, strict=True):
            await connection.execute(
                text(
                    "select public.upsert_reference_chunk(:sid, :idx, :scope, :title, :pub, :year, :content, "
                    ":lib, :model, cast(:vec as extensions.vector))"
                ),
                {
                    "sid": p.source_id,
                    "idx": p.chunk_index,
                    "scope": p.scope,
                    "title": p.external.title,
                    "pub": p.external.publisher,
                    "year": p.external.year,
                    "content": p.external.snippet,
                    "lib": library.library_version,
                    "model": embedder.name,
                    "vec": _literal(v),
                },
            )
    return len(chunks)
