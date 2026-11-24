"""The day-before reminder: "You have an appointment tomorrow."

Every `interval` seconds, and ONLY between 17:00 and 20:00 India time, this asks the database which confirmed
appointments are for tomorrow and not yet reminded, and sends each patient one push notice. The notice is
generic: no name, no clinic, no time, nothing about health. Each appointment is marked as reminded BEFORE
its notice goes out, also when the patient has no phone registered, so a reminder is sent at most once even
if a pass stops half way. A failure is logged by type and the next pass tries again; it never stops the app.
(One backend instance is assumed. Two instances running a pass at the same moment could both read the same
list.)"""

import asyncio
import contextlib
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.push.service import REMINDER_BODY, PushService
from app.reminders.dispatcher import ReminderDispatcher

logger = logging.getLogger("advisorai.appointments")

# India has no daylight saving, so a fixed offset is exact.
IST = timezone(timedelta(hours=5, minutes=30))
WINDOW_START_HOUR, WINDOW_END_HOUR = 17, 20  # 17:00 up to, not including, 20:00


def in_reminder_window(now: datetime) -> bool:
    return WINDOW_START_HOUR <= now.astimezone(IST).hour < WINDOW_END_HOUR


class AppointmentReminders:
    def __init__(
        self,
        database: Database,
        push: PushService,
        *,
        interval_seconds: float = 1800.0,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_error: Callable[[str], Awaitable[object]] | None = None,
        dispatcher: ReminderDispatcher | None = None,
    ) -> None:
        # `dispatcher` is the optional SMS channel (flag off: None, and only the push below is used).
        self._db, self._push, self._dispatcher = database, push, dispatcher
        self._interval, self._clock, self._on_error = interval_seconds, clock, on_error

    async def remind_once(self) -> int:
        """One pass. Returns how many appointments were marked and notified (0 outside the window)."""
        if not in_reminder_window(self._clock()):
            return 0
        async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
            due = (
                (
                    await conn.execute(
                        text("select id, patient_user_id from public.appointment_reminders_due()")
                    )
                )
                .mappings()
                .all()
            )
        done = 0
        for row in due:
            request_id, patient = row["id"], row["patient_user_id"]
            async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
                await conn.execute(text("select public.appointment_reminder_mark(:i)"), {"i": request_id})
            done += 1
            if self._dispatcher is not None:
                try:
                    outcome = await self._dispatcher.dispatch(_uuid(request_id), _uuid(patient))
                except (
                    Exception
                ) as exc:  # already marked, so no repeat; the push is not tried after an unknown failure
                    logger.warning("appointment_reminder_channel_failed error=%s", type(exc).__name__)
                    continue
                if not outcome.use_push_instead:
                    continue  # sent (or deliberately not sent): this patient's one reminder is settled
            try:
                await self._push.notify_owner(_uuid(patient), REMINDER_BODY, {"kind": "appointment_reminder"})
            except Exception as exc:  # one phone failing must not stop the rest; already marked, so no repeat
                logger.warning("appointment_reminder_send_failed error=%s", type(exc).__name__)
        return done

    async def run_forever(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                sent = await self.remind_once()
                if sent:
                    logger.info("appointment_reminders sent=%d", sent)
            # broad on purpose: the loop must outlive any single failure; logged by type only
            except Exception as exc:
                logger.error("appointment_reminders_error error=%s", type(exc).__name__)
                if self._on_error is not None:
                    await self._on_error(type(exc).__name__)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=self._interval)


def _uuid(value: object) -> uuid.UUID:
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
