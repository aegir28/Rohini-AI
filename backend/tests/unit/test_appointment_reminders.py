"""The day-before reminder: only 17:00-20:00 India time, one generic notice, marked before it is sent, and a
failure never stops the loop."""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest

from app.push.service import REMINDER_BODY
from app.services.appointment_reminders import AppointmentReminders, in_reminder_window
from tests.unit.test_clinic_api import FakeDb

PATIENT = uuid.UUID("11111111-1111-4111-8111-111111111111")
REQ_A = uuid.UUID("77777777-7777-4777-8777-777777777777")
REQ_B = uuid.UUID("88888888-8888-4888-8888-888888888888")
# 17:30 India time is 12:00 UTC.
EVENING = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
MORNING = datetime(2026, 11, 20, 4, 0, tzinfo=UTC)  # 09:30 India time


class StubPush:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[tuple[uuid.UUID, dict[str, str], dict[str, str]]] = []
        self._fail = fail

    async def notify_owner(self, owner: uuid.UUID, bodies: dict[str, str], data: dict[str, str]) -> int:
        if self._fail:
            raise RuntimeError("fcm down")
        self.sent.append((owner, bodies, data))
        return 1


class RecordingDb(FakeDb):
    """A fake database that also counts how often a reminder was marked."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.marks = 0

    def _conn(self) -> Any:
        conn = super()._conn()
        outer = self
        execute = conn.execute

        async def counting(statement: Any, params: dict[str, Any] | None = None) -> Any:
            if "appointment_reminder_mark" in str(statement):
                outer.marks += 1
            return await execute(statement, params)

        conn.execute = counting
        return conn


def _db() -> RecordingDb:
    return RecordingDb(
        answers={
            "appointment_reminders_due": [
                {"id": REQ_A, "patient_user_id": PATIENT},
                {"id": REQ_B, "patient_user_id": PATIENT},
            ],
            "appointment_reminder_mark": [{"_scalar": None}],
        }
    )


@pytest.mark.parametrize(
    ("hour_utc", "minute", "expected"),
    [(11, 29, False), (11, 30, True), (13, 0, True), (14, 29, True), (14, 30, False), (4, 0, False)],
)
def test_the_window_is_17_to_20_india_time(hour_utc: int, minute: int, expected: bool) -> None:
    assert in_reminder_window(datetime(2026, 11, 20, hour_utc, minute, tzinfo=UTC)) is expected


def test_nothing_is_read_or_sent_outside_the_window() -> None:
    db, push = RecordingDb(), StubPush()  # no answers configured: touching the database would fail the test
    reminders = AppointmentReminders(db, push, clock=lambda: MORNING)  # type: ignore[arg-type]
    assert asyncio.run(reminders.remind_once()) == 0 and push.sent == []


def test_each_due_appointment_gets_one_generic_notice_and_is_marked() -> None:
    db, push = _db(), StubPush()
    reminders = AppointmentReminders(db, push, clock=lambda: EVENING)  # type: ignore[arg-type]
    assert asyncio.run(reminders.remind_once()) == 2
    assert db.marks == 2 and len(push.sent) == 2
    owner, bodies, data = push.sent[0]
    assert owner == PATIENT and bodies is REMINDER_BODY and data == {"kind": "appointment_reminder"}
    assert REMINDER_BODY["en"] == "You have an appointment tomorrow."
    assert set(REMINDER_BODY) == {"en", "hi", "hinglish"}


def test_a_failing_notice_is_still_marked_so_it_never_repeats() -> None:
    db, push = _db(), StubPush(fail=True)
    reminders = AppointmentReminders(db, push, clock=lambda: EVENING)  # type: ignore[arg-type]
    assert asyncio.run(reminders.remind_once()) == 2
    assert db.marks == 2 and push.sent == []


def test_the_loop_survives_a_database_failure_and_reports_it() -> None:
    db = FakeDb(fail={"appointment_reminders_due": "connection lost"})
    errors: list[str] = []

    async def on_error(code: str) -> None:
        errors.append(code)

    reminders = AppointmentReminders(
        db,  # type: ignore[arg-type]
        StubPush(),  # type: ignore[arg-type]
        interval_seconds=0.01,
        clock=lambda: EVENING,
        on_error=on_error,
    )

    async def go() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(reminders.run_forever(stop))
        await asyncio.sleep(0.05)
        stop.set()
        await task

    asyncio.run(go())
    assert errors and errors[0] == "DBAPIError"
