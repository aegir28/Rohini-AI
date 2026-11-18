"""Starting the backend must never block on the reference library. It loads nothing when every passage of this library version
and embedding model is already there, and loads under a database lock so two instances overlapping during a deploy cannot
collide (the crash loop of 2026-11-18)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from app.db.database import SystemOperation
from app.evidence.embedding import HashingEmbedder
from app.evidence.library import load_library, passages
from app.evidence.vector import sync_library

pytestmark = pytest.mark.anyio


class Scalar:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one(self) -> Any:
        return self._value


class FakeDb:
    def __init__(self, *, loaded: int, lock: bool) -> None:
        self.loaded, self.lock = loaded, lock
        self.statements: list[str] = []

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> AsyncIterator[Any]:
        assert operation is SystemOperation.EVIDENCE_REFERENCE
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Scalar:
                sql = str(statement)
                db.statements.append(sql)
                if "reference_chunks_loaded" in sql:
                    return Scalar(db.loaded)
                if "reference_sync_try_lock" in sql:
                    return Scalar(db.lock)
                return Scalar(None)

        yield Conn()


async def test_nothing_is_written_when_the_library_is_already_loaded() -> None:
    library = load_library()
    db = FakeDb(loaded=len(passages(library)), lock=True)
    assert await sync_library(db, HashingEmbedder(), library) == 0  # type: ignore[arg-type]
    assert (
        len(db.statements) == 1 and "reference_chunks_loaded" in db.statements[0]
    )  # one cheap question, no lock, no writes


async def test_an_instance_that_does_not_get_the_lock_writes_nothing_and_carries_on() -> None:
    library = load_library()
    db = FakeDb(loaded=0, lock=False)
    assert await sync_library(db, HashingEmbedder(), library) == 0  # type: ignore[arg-type]
    assert not any("upsert_reference_chunk" in s for s in db.statements)


async def test_a_missing_or_new_library_is_loaded_under_the_lock() -> None:
    library = load_library()
    expected = len(passages(library))
    db = FakeDb(loaded=expected - 1, lock=True)
    assert await sync_library(db, HashingEmbedder(), library) == expected  # type: ignore[arg-type]
    writes = [s for s in db.statements if "upsert_reference_chunk" in s]
    assert len(writes) == expected
    assert db.statements.index(
        next(s for s in db.statements if "reference_sync_try_lock" in s)
    ) < db.statements.index(writes[0])
