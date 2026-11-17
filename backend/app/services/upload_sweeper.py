"""Clean up uploads that were started and never finished.

A person asks for an upload link and closes the app: a `pending_upload` row (and perhaps half a file in
private
storage) would stay for ever. Every `interval` seconds this asks the database to delete
`pending_upload` rows older
than `max_age` (the function never goes below 15 minutes, so a slow upload is never cut off) and then
deletes the
storage objects for the rows it removed. Only unfinished uploads are touched. A failure is logged by
type and the
next pass tries again; it never stops the app."""

import asyncio
import contextlib
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta

from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.storage.gateway import StorageError, StorageGateway, StoragePath

logger = logging.getLogger("advisorai.uploads")

BATCH = 200


class UploadSweeper:
    def __init__(
        self,
        database: Database,
        storage: StorageGateway | None,
        *,
        max_age: timedelta = timedelta(hours=2),
        interval_seconds: float = 900.0,
        on_error: Callable[[str], Awaitable[object]] | None = None,
    ) -> None:
        self._db, self._storage = database, storage
        self._max_age, self._interval, self._on_error = max_age, interval_seconds, on_error

    async def sweep_once(self) -> int:
        """One pass. Returns how many unfinished uploads were removed (looping while a full batch comes
        back)."""
        removed = 0
        while True:
            async with self._db.system_session(SystemOperation.UPLOAD_SWEEP) as conn:
                rows = (
                    await conn.execute(
                        text(
                            "select owner_user_id, case_id, document_id "
                            "from public.documents_sweep_stale(:age, :n)"
                        ),
                        {"age": self._max_age, "n": BATCH},
                    )
                ).all()
            paths = [StoragePath(_uuid(o), _uuid(c), _uuid(d)) for o, c, d in rows]
            if paths and self._storage is not None:
                try:
                    await self._storage.delete_objects(paths)
                except StorageError as exc:
                    # the rows are gone, so the objects are orphans; they hold nothing a person can reach
                    logger.warning("sweep_storage_error count=%d error=%s", len(paths), type(exc).__name__)
            removed += len(paths)
            if len(paths) < BATCH:
                return removed

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                removed = await self.sweep_once()
                if removed:
                    logger.info("upload_sweep removed=%d", removed)
            # broad on purpose: the loop must outlive any single failure; logged by type only
            except Exception as exc:
                logger.error("upload_sweep_error error=%s", type(exc).__name__)
                if self._on_error is not None:
                    await self._on_error(type(exc).__name__)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval)


def _uuid(value: object) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
