"""Fewer database round trips per stage, with the same results.

The backend (Singapore) talks to the database (Tokyo): every round trip costs about 90 ms. Two rules keep the number
small and are pinned here:
* a call that sends ONE statement runs without BEGIN/COMMIT (`Database.system_statement`);
* a stage's "running" mark is written while the stage works, but never AFTER the step's end is written.
"""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from sqlalchemy import text

from app.db.database import Database, SystemOperation, SystemPathUnavailableError

pytestmark = pytest.mark.anyio


class FakeResult:
    def scalar(self) -> str:
        return "app_system"


class FakeConnection:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    async def execution_options(self, **options: Any) -> "FakeConnection":
        self.log.append(f"options:{options.get('isolation_level')}")
        return self

    def begin(self) -> "FakeBegin":
        self.log.append("BEGIN")
        return FakeBegin(self.log)

    async def execute(self, statement: Any) -> FakeResult:
        self.log.append("execute")
        return FakeResult()

    async def __aenter__(self) -> "FakeConnection":
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.log.append("release")


class FakeBegin:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *exc: object) -> None:
        self.log.append("COMMIT")


class FakeEngine:
    def __init__(self) -> None:
        self.log: list[str] = []

    def connect(self) -> FakeConnection:
        return FakeConnection(self.log)


async def test_a_single_statement_call_has_no_transaction_around_it() -> None:
    engine = FakeEngine()
    db = Database(engine=object(), system_engine=engine)  # type: ignore[arg-type]
    async with db.system_statement(SystemOperation.ORCHESTRATION) as conn:
        await conn.execute(text("select 1"))
    assert "BEGIN" not in engine.log and "COMMIT" not in engine.log
    assert "options:AUTOCOMMIT" in engine.log


async def test_a_call_that_needs_a_transaction_still_gets_one() -> None:
    engine = FakeEngine()
    db = Database(engine=object(), system_engine=engine)  # type: ignore[arg-type]
    async with db.system_session(SystemOperation.ORCHESTRATION):
        pass
    assert engine.log.index("BEGIN") < engine.log.index("COMMIT")


async def test_the_one_statement_path_is_as_guarded_as_the_transaction_path() -> None:
    db = Database(engine=object())  # type: ignore[arg-type]
    with pytest.raises(SystemPathUnavailableError):
        async with db.system_statement(SystemOperation.ORCHESTRATION):
            pass
    with pytest.raises(TypeError):
        async with db.system_statement("anything"):  # type: ignore[arg-type]
            pass


async def test_a_running_mark_never_lands_after_the_end_of_the_step() -> None:
    from tests.orch_support import make_rig  # the same rig the orchestration tests use

    rig = await make_rig()
    store = rig.store
    order: list[tuple[str, str]] = []
    original = store.set_step

    async def slow_set_step(run_id: Any, stage_id: str, status: str, **kw: Any) -> None:
        if status == "running":
            await asyncio.sleep(0.05)  # the "running" write is the slow one
        order.append((stage_id, status))
        await original(run_id, stage_id, status, **kw)

    store.set_step = slow_set_step  # type: ignore[method-assign]
    await rig.service.begin(rig.run_id)
    await rig.service.run_stage(rig.run_id, "intake_safety")
    seen = [status for stage, status in order if stage == "intake_safety"]
    assert seen.index("running") < seen.index("done")


class _StoredRow:
    """Stands in for the `returning` row of the insert: it echoes back what the insert was given."""

    def __init__(self, params: dict[str, Any]) -> None:
        self.params = params

    def mappings(self) -> "_StoredRow":
        return self

    def first(self) -> dict[str, Any]:
        p = self.params
        return {
            "kind": p["k"],
            "key": p["key"],
            "schema_version": p["sv"],
            "status": p["st"],
            "reason_code": p["rc"],
            "payload": json.loads(p["p"]),
        }


class _RecordingConnection:
    def __init__(self, sent: list[dict[str, Any]]) -> None:
        self.sent = sent

    async def execute(self, statement: Any, params: dict[str, Any]) -> _StoredRow:
        self.sent.append(params)
        return _StoredRow(params)


class _RecordingDatabase:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    @asynccontextmanager
    async def system_statement(self, operation: SystemOperation) -> AsyncIterator[_RecordingConnection]:
        yield _RecordingConnection(self.sent)


async def test_a_specialist_with_nothing_to_review_is_saved_as_unavailable_with_its_reason_code() -> None:
    from app.orchestration.store import PostgresOrchestrationStore

    db = _RecordingDatabase()
    store = PostgresOrchestrationStore(db)  # type: ignore[arg-type]
    artifact, inserted = await store.put_artifact(
        uuid.uuid4(),
        "specialist_report",
        "medication_safety",
        "v1",
        "skipped",
        {"status": "skipped"},
        "no_signal",
    )
    # The column only accepts ok / unavailable / failed, so "skipped" must never reach the database.
    assert db.sent[0]["st"] == "unavailable"
    assert db.sent[0]["rc"] == "no_signal"
    assert (artifact.status, artifact.reason_code, inserted) == ("unavailable", "no_signal", True)
    assert artifact.payload["status"] == "skipped"  # the payload keeps what readers use
