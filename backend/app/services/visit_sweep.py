"""The Visit Flow v2 sweep: every `interval` seconds it expires bookings nobody answered in time (the patient
and every clinic member get an in-app notice, written by the database in the same transaction), pushes the
notices that are waiting (only if push is on), and once a day removes old notices and expired patient
details. A failure is logged by type only and the next pass tries again; it never stops the app. The
database skips rows another pass already holds, so a second backend instance cannot expire a booking twice."""

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from app.services.visit import VisitService

logger = logging.getLogger("advisorai.visit")


class VisitSweep:
    def __init__(
        self,
        service: VisitService,
        *,
        interval_seconds: float = 300.0,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_error: Callable[[str], Awaitable[object]] | None = None,
    ) -> None:
        self._service, self._interval, self._clock, self._on_error = (
            service,
            interval_seconds,
            clock,
            on_error,
        )
        self._last_housekeeping: datetime | None = None

    async def run_once(self) -> int:
        """One pass. Returns how many bookings expired."""
        expired = await self._service.sweep_once()
        now = self._clock()
        if self._last_housekeeping is None or now - self._last_housekeeping >= timedelta(days=1):
            await self._service.housekeeping()
            self._last_housekeeping = now
        return expired

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                expired = await self.run_once()
                if expired:
                    logger.info("visit_sweep expired=%d", expired)
            # broad on purpose: the loop must outlive any single failure; logged by type only
            except Exception as exc:
                logger.error("visit_sweep_error error=%s", type(exc).__name__)
                if self._on_error is not None:
                    await self._on_error(type(exc).__name__)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval)
