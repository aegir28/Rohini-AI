"""The unfinished-upload sweeper, the alert webhook, and the hook at the end of a run."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx

from app.core.alerts import NoAlerts, WebhookAlerts
from app.db.database import SystemOperation
from app.services.upload_sweeper import BATCH, UploadSweeper
from app.storage.gateway import StorageError

ROOT = Path(__file__).resolve().parents[3]
OWNER, CASE = uuid.uuid4(), uuid.uuid4()


class Rows:
    def __init__(self, rows: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]) -> None:
        self._rows = rows

    def all(self) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
        return self._rows


class Db:
    def __init__(self, batches: list[int]) -> None:
        self.batches, self.log = list(batches), []

    @asynccontextmanager
    async def system_session(self, operation: SystemOperation) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any]) -> Rows:
                db.log.append((operation, str(statement), params))
                n = db.batches.pop(0) if db.batches else 0
                return Rows([(OWNER, CASE, uuid.uuid4()) for _ in range(n)])

        yield Conn()


class Storage:
    def __init__(self, fail: bool = False) -> None:
        self.deleted: list[int] = []
        self.fail = fail

    async def delete_objects(self, paths: list[Any]) -> None:
        if self.fail:
            raise StorageError("boom")
        self.deleted.append(len(paths))


def test_a_pass_removes_rows_and_their_files_on_the_sweep_operation() -> None:
    db, store = Db([3]), Storage()
    sweeper = UploadSweeper(db, store, max_age=timedelta(hours=1))  # type: ignore[arg-type]
    assert asyncio.run(sweeper.sweep_once()) == 3
    assert store.deleted == [3]
    op, sql, params = db.log[0]
    assert op is SystemOperation.UPLOAD_SWEEP and "documents_sweep_stale" in sql
    assert params["age"] == timedelta(hours=1)


def test_a_full_batch_is_followed_by_another_until_it_is_short() -> None:
    db, store = Db([BATCH, BATCH, 5]), Storage()
    assert asyncio.run(UploadSweeper(db, store).sweep_once()) == 2 * BATCH + 5  # type: ignore[arg-type]
    assert len(db.log) == 3


def test_a_storage_failure_is_survived_and_nothing_found_is_zero() -> None:
    assert asyncio.run(UploadSweeper(Db([2]), Storage(fail=True)).sweep_once()) == 2  # type: ignore[arg-type]
    assert asyncio.run(UploadSweeper(Db([]), Storage()).sweep_once()) == 0  # type: ignore[arg-type]


def test_the_loop_survives_a_database_error_and_reports_it_by_type() -> None:
    errors: list[str] = []

    class Broken:
        @asynccontextmanager
        async def system_session(self, operation: SystemOperation) -> Any:
            raise RuntimeError("secret detail that must not travel")
            yield

    async def main() -> None:
        async def on_error(code: str) -> None:
            errors.append(code)

        stop = asyncio.Event()
        sweeper = UploadSweeper(Broken(), None, interval_seconds=0.01, on_error=on_error)  # type: ignore[arg-type]
        task = asyncio.create_task(sweeper.run_forever(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, 1)

    asyncio.run(main())
    assert errors and set(errors) == {"RuntimeError"}


# ── alerts ───────────────────────────────────────────────────────────────────────────────────────
def webhook(clock: list[float], status: int = 200) -> tuple[WebhookAlerts, list[dict[str, Any]]]:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.append(json.loads(request.content))
        return httpx.Response(status)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return WebhookAlerts("https://hooks.example/x", http, clock=lambda: clock[0], cooldown=300), seen


def test_an_alert_carries_only_safe_keys_and_is_sent_once_per_cooldown() -> None:
    clock = [0.0]
    alerts, seen = webhook(clock)

    async def go() -> list[bool]:
        a = await alerts.send("run_failed", {"run": "r1", "patient_name": "Asha Rao", "status": "failed"})
        b = await alerts.send("run_failed", {"run": "r2"})
        clock[0] = 301
        c = await alerts.send("run_failed", {"run": "r3"})
        return [a, b, c]

    assert asyncio.run(go()) == [True, False, True]
    text = seen[0]["text"]
    assert "run=r1" in text and "status=failed" in text and "Asha" not in text and "patient_name" not in text
    assert len(seen) == 2


def test_a_dead_webhook_never_raises() -> None:
    alerts, _ = webhook([0.0], status=500)
    assert asyncio.run(alerts.send("x")) is False
    assert asyncio.run(NoAlerts().send("x")) is False


# ── the hook at the end of a run ─────────────────────────────────────────────────────────────────
def test_the_service_calls_the_ended_hook_and_a_broken_hook_cannot_fail_a_run() -> None:
    from app.orchestration.service import OrchestrationService

    calls: list[str] = []

    async def good(run: Any, status: str) -> None:
        calls.append(status)

    async def bad(run: Any, status: str) -> None:
        raise RuntimeError("nope")

    svc = OrchestrationService.__new__(OrchestrationService)
    svc._ended = None  # type: ignore[attr-defined]
    run = type("R", (), {"id": uuid.uuid4()})()
    asyncio.run(svc._tell_ended(run, "failed"))  # no hook: nothing happens
    svc.set_ended_hook(good)
    asyncio.run(svc._tell_ended(run, "failed"))
    svc.set_ended_hook(bad)
    asyncio.run(svc._tell_ended(run, "complete"))  # swallowed
    assert calls == ["failed"]


def test_the_migration_is_additive_and_has_a_rollback_and_a_test() -> None:
    sql = (ROOT / "supabase/migrations/20261111000001_stale_upload_sweep.sql").read_text()
    assert "pending_upload" in sql and "interval '15 minutes'" in sql and "grant execute" in sql
    assert "drop " not in sql.lower().replace("-- ", "")
    assert (ROOT / "supabase/rollback/20261111000001_stale_upload_sweep.down.sql").exists()
    assert (ROOT / "supabase/tests/database/31_stale_upload_sweep.test.sql").exists()
