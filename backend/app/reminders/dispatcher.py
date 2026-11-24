"""The reminder dispatcher: one external reminder per appointment, only to a patient who agreed, by day.

Order of every send (each step can stop it, and none repeats):
  1. quiet hours: nothing is sent before 09:00 or from 20:00 India time (the job's window is 17:00-20:00).
  2. consent: the patient must have chosen SMS in the app, with a number, and not said STOP.
  3. claim: the database claims the appointment's single delivery row under the clinic's daily cap and
     writes the cost ledger row, BEFORE the provider is called. A second claim for the same appointment
     is refused, so a retry, a second pass or a second instance cannot send twice. If the provider then
     fails, there is no automatic retry.
  4. send, then record the provider's answer.
The text is the fixed template in `messages.py`. Nothing here logs a phone number or a text."""

import logging
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta, timezone
from enum import StrEnum
from typing import Any

from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.reminders.messages import reminder_text
from app.reminders.providers import OutboundReminder, ProviderRejectedError, ReminderProvider

logger = logging.getLogger("advisorai.reminders")

IST = timezone(timedelta(hours=5, minutes=30))
QUIET_BEFORE_HOUR, QUIET_FROM_HOUR = 9, 20  # sends allowed 09:00 up to, not including, 20:00 India time


def in_quiet_hours(now: datetime) -> bool:
    return not (QUIET_BEFORE_HOUR <= now.astimezone(IST).hour < QUIET_FROM_HOUR)


class Outcome(StrEnum):
    SENT = "sent"
    QUIET_HOURS = "quiet_hours"
    NO_CONSENT = "no_consent"  # use the in-app push instead
    NO_PROVIDER = "no_provider"  # the patient's channel has no provider configured
    DUPLICATE = "duplicate"  # already claimed: send nothing at all
    CAP = "cap"  # clinic's daily cap reached: use the in-app push instead
    NOT_DUE = "not_due"
    REJECTED = "rejected"  # provider definitely refused: the in-app push may be used instead
    FAILED = "failed"  # unknown failure: it may have been sent, so nothing further is sent

    @property
    def use_push_instead(self) -> bool:
        return self in {Outcome.NO_CONSENT, Outcome.NO_PROVIDER, Outcome.CAP, Outcome.REJECTED}


class ReminderDispatcher:
    def __init__(
        self,
        database: Database,
        providers: Mapping[str, ReminderProvider],
        *,
        daily_cap: int,
        cost_paise: Mapping[str, int],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._db, self._providers = database, providers
        self._cap, self._cost, self._clock = daily_cap, cost_paise, clock

    async def dispatch(self, appointment_id: uuid.UUID, patient_user_id: uuid.UUID) -> Outcome:
        if in_quiet_hours(self._clock()):
            return Outcome.QUIET_HOURS
        async with self._db.system_session(SystemOperation.REMINDER_CHANNEL) as conn:
            target = (
                (
                    await conn.execute(
                        text("select channel, phone, locale from public.reminder_target_for(:p)"),
                        {"p": patient_user_id},
                    )
                )
                .mappings()
                .first()
            )
        if target is None:
            return Outcome.NO_CONSENT
        channel = str(target["channel"])
        provider = self._providers.get(channel)
        if provider is None:
            return Outcome.NO_PROVIDER
        async with self._db.system_session(SystemOperation.REMINDER_CHANNEL) as conn:
            claim: Any = (
                (
                    await conn.execute(
                        text(
                            "select outcome, delivery_id "
                            "from public.reminder_delivery_claim(:a, :c, :p, :cap, :cost)"
                        ),
                        {
                            "a": appointment_id,
                            "c": channel,
                            "p": provider.name,
                            "cap": self._cap,
                            "cost": self._cost.get(channel, 0),
                        },
                    )
                )
                .mappings()
                .first()
            )
        outcome = str(claim["outcome"]) if claim is not None else "not_due"
        if outcome != "claimed":
            return {"duplicate": Outcome.DUPLICATE, "cap": Outcome.CAP}.get(outcome, Outcome.NOT_DUE)
        delivery_id = claim["delivery_id"]
        message = OutboundReminder(
            to_phone=str(target["phone"]),
            text=reminder_text(str(target["locale"])),
            locale=str(target["locale"]),
            idempotency_key=str(delivery_id),
        )
        try:
            result = await provider.send(message)
        except ProviderRejectedError:
            await self._record(delivery_id, "failed", None, "rejected")
            return Outcome.REJECTED
        except Exception as exc:  # unknown: may have been sent; log by type only, never retry
            logger.warning("reminder_send_failed channel=%s error=%s", channel, type(exc).__name__)
            await self._record(delivery_id, "failed", None, type(exc).__name__)
            return Outcome.FAILED
        await self._record(delivery_id, "sent", result.provider_message_id, None)
        return Outcome.SENT

    async def _record(
        self, delivery_id: object, status: str, message_id: str | None, error: str | None
    ) -> None:
        try:
            async with self._db.system_session(SystemOperation.REMINDER_CHANNEL) as conn:
                await conn.execute(
                    text("select public.reminder_delivery_result(:d, :s, :m, :e)"),
                    {"d": delivery_id, "s": status, "m": message_id, "e": error},
                )
        except Exception as exc:  # the row stays 'claimed': still counted, never resent
            logger.warning("reminder_result_not_recorded error=%s", type(exc).__name__)
