"""The curated reference library in real pgvector: load it (idempotently), search it, and prove the same query gives the
same passages as the in-process retriever. No patient data is involved or stored."""

from collections.abc import AsyncIterator

import pytest
from pydantic import SecretStr
from sqlalchemy import text as sql_text

from app.db.database import Database, SystemOperation, create_engine
from app.evidence.contracts import RetrievalQuery
from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library
from app.evidence.vector import InMemoryVectorRetriever, PgVectorRetriever, sync_library

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


@pytest.fixture
async def db(system_database_url: SecretStr) -> AsyncIterator[Database]:
    database = Database(create_engine(system_database_url), create_engine(system_database_url))
    yield database
    await database.dispose()


async def test_the_library_loads_idempotently_and_is_searchable(db: Database) -> None:
    library, embedder = load_library(), HashingEmbedder()
    first = await sync_library(db, embedder, library)
    # A fresh database writes every passage; one where an earlier test (or start-up) already loaded this library
    # version writes nothing. Either way a second sync is a no-op and the whole library is then in the table.
    assert first == 0 or first >= 10
    assert await sync_library(db, embedder, library) == 0
    async with db.system_session(SystemOperation.EVIDENCE_REFERENCE) as connection:
        loaded = (
            await connection.execute(
                sql_text("select public.reference_chunks_loaded(:lib, :model)"),
                {"lib": library.library_version, "model": embedder.name},
            )
        ).scalar_one()
    assert int(loaded) >= 10
    out = await PgVectorRetriever(db, embedder).retrieve(
        RetrievalQuery(text="creatinine eGFR kidney function")
    )
    assert out
    assert out[0].item.external_source is not None
    assert out[0].item.external_source.id.startswith("ref_kidney_function_basics")
    assert out[0].rank == 1 and out[0].item.origin == "external_reference"


async def test_pgvector_and_in_process_retrieval_agree(db: Database) -> None:
    library, embedder = load_library(), HashingEmbedder()
    await sync_library(db, embedder, library)
    pg, mem = PgVectorRetriever(db, embedder), InMemoryVectorRetriever(embedder, library)
    for text in ("hemoglobin low blood count", "knee mri meniscus tear", "medicine list interaction kidney"):
        q = RetrievalQuery(text=text, k=3)
        a = [r.item.id for r in await pg.retrieve(q)]
        b = [r.item.id for r in await mem.retrieve(q)]
        assert a == b, text


async def test_scope_filter_and_noise_floor_apply_in_the_database(db: Database) -> None:
    embedder = HashingEmbedder()
    await sync_library(db, embedder, load_library())
    pg = PgVectorRetriever(db, embedder)
    scoped = await pg.retrieve(
        RetrievalQuery(text="kidney medicine list", k=10, scopes=["medication_basics"])
    )
    assert scoped
    assert all(
        r.item.id.split("#")[0] in {s.id for s in load_library().sources if s.scope == "medication_basics"}
        for r in scoped
    )
    assert await pg.retrieve(RetrievalQuery(text="zzzz qqqq xxxx")) == []
