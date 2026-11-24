"""Reminder channel: consent, one send per appointment, daily cap, quiet hours, cost ledger, STOP, webhook signature,
and that the stubs make no network call. Phone numbers are obviously fake. No provider is contacted."""

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.reminders.dispatcher import Outcome, ReminderDispatcher, in_quiet_hours
from app.reminders.messages import REMINDER_TEXT, TEMPLATE_KEY, is_stop, reminder_text
from app.reminders.providers import (
    FakeProvider,
    OutboundReminder,
    ProviderNotConfiguredError,
    ProviderRejectedError,
    SmsProvider,
)
from app.reminders.webhook import InvalidSignatureError, ReminderWebhook, sign, verify_signature
from app.services.appointment_reminders import AppointmentReminders
from tests.unit.test_clinic_api import Rows

PATIENT = uuid.UUID("11111111-1111-4111-8111-111111111111")
REQ_A = uuid.UUID("77777777-7777-4777-8777-777777777777")
REQ_B = uuid.UUID("88888888-8888-4888-8888-888888888888")
PHONE = "+919999900001"  # obviously fake
EVENING = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)  # 17:30 India time
NIGHT = datetime(2026, 11, 20, 16, 0, tzinfo=UTC)  # 21:30 India time
EARLY = datetime(2026, 11, 20, 2, 0, tzinfo=UTC)  # 07:30 India time


class ChannelDb:
    """A fake database with the state the real functions keep: one delivery per appointment, a per-day cap."""

    def __init__(self, *, consenting: bool = True, channel: str = "sms", locale: str = "en") -> None:
        self.target = {"channel": channel, "phone": PHONE, "locale": locale} if consenting else None
        self.claimed: set[uuid.UUID] = set()
        self.ledger: list[tuple[str, int]] = []
        self.results: list[tuple[str, str | None, str | None]] = []
        self.calls: list[str] = []
        self.cap_used = 0
        self.statements: list[tuple[str, dict[str, Any]]] = []

    @asynccontextmanager
    async def system_session(self, operation: Any) -> Any:
        db = self

        class Conn:
            async def execute(self, statement: Any, params: dict[str, Any] | None = None) -> Rows:
                sql, p = str(statement), params or {}
                db.statements.append((sql, p))
                if "reminder_target_for" in sql:
                    db.calls.append("target")
                    return Rows([db.target] if db.target else [])
                if "reminder_delivery_claim" in sql:
                    db.calls.append("claim")
                    if p["a"] in db.claimed:
                        return Rows([{"outcome": "duplicate", "delivery_id": None}])
                    if db.cap_used >= p["cap"]:
                        return Rows([{"outcome": "cap", "delivery_id": None}])
                    db.claimed.add(p["a"])
                    db.cap_used += 1
                    db.ledger.append((p["c"], p["cost"]))
                    return Rows([{"outcome": "claimed", "delivery_id": uuid.uuid4()}])
                if "reminder_delivery_result" in sql:
                    db.results.append((p["s"], p["m"], p["e"]))
                    return Rows([{"_scalar": None}])
                if "appointment_reminders_due" in sql:
                    return Rows(
                        [{"id": REQ_A, "patient_user_id": PATIENT}, {"id": REQ_B, "patient_user_id": PATIENT}]
                    )
                if "appointment_reminder_mark" in sql:
                    return Rows([{"_scalar": None}])
                if "reminder_delivery_status_update" in sql or "reminder_opt_out_by_phone" in sql:
                    return Rows([{"_scalar": None}])
                raise AssertionError(f"unexpected statement: {sql}")

        yield Conn()


def _dispatcher(
    db: ChannelDb, provider: Any = None, *, cap: int = 100, now: datetime = EVENING
) -> ReminderDispatcher:
    providers = {"sms": provider or FakeProvider("sms")}
    return ReminderDispatcher(
        db,  # type: ignore[arg-type]
        providers,
        daily_cap=cap,
        cost_paise={"sms": 24},
        clock=lambda: now,
    )


def run(coro: Any) -> Any:
    return asyncio.run(coro)


# --- text ---------------------------------------------------------------------------------------------------------
def test_the_texts_carry_no_name_number_or_health_word() -> None:
    assert set(REMINDER_TEXT) == {"en", "hi"}
    for body in REMINDER_TEXT.values():
        assert not any(ch.isdigit() for ch in body), "no time, date or number"
        assert "{" not in body and "%s" not in body, "no variable slots"
        lowered = body.lower()
        for word in ("doctor", "dr.", "clinic", "hospital", "report", "diagnos", "medicine", "treatment"):
            assert word not in lowered
        assert "STOP" in body, "the opt-out instruction is in the message"
    assert reminder_text("hi") == REMINDER_TEXT["hi"] and reminder_text("anything") == REMINDER_TEXT["en"]


def test_approved_english_text_is_pinned() -> None:
    # A change needs re-approval by Meta and re-registration of the DLT template.
    assert (
        REMINDER_TEXT["en"]
        == "Reminder: you have an appointment tomorrow. To stop these reminders reply STOP. - Rohini AI"
    )


@pytest.mark.parametrize("word", ["STOP", " stop ", "Stop.", "unsubscribe", "बंद"])
def test_stop_words(word: str) -> None:
    assert is_stop(word)


@pytest.mark.parametrize("word", ["stop it please", "thanks", "", "yes"])
def test_other_words_are_not_stop(word: str) -> None:
    assert not is_stop(word)


# --- quiet hours --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("hour_utc", "minute", "quiet"),
    [(3, 29, True), (3, 30, False), (14, 29, False), (14, 30, True), (16, 0, True), (2, 0, True)],
)
def test_quiet_hours_are_before_9_and_from_20_india_time(hour_utc: int, minute: int, quiet: bool) -> None:
    assert in_quiet_hours(datetime(2026, 11, 20, hour_utc, minute, tzinfo=UTC)) is quiet


@pytest.mark.parametrize("now", [NIGHT, EARLY])
def test_nothing_is_sent_or_read_in_quiet_hours(now: datetime) -> None:
    db, provider = ChannelDb(), FakeProvider("sms")
    assert run(_dispatcher(db, provider, now=now).dispatch(REQ_A, PATIENT)) is Outcome.QUIET_HOURS
    assert provider.sent == [] and db.calls == []


# --- consent, once only, cap, cost ----------------------------------------------------------------------------------
def test_no_consent_means_no_external_message_and_no_claim() -> None:
    db, provider = ChannelDb(consenting=False), FakeProvider("sms")
    outcome = run(_dispatcher(db, provider).dispatch(REQ_A, PATIENT))
    assert outcome is Outcome.NO_CONSENT and outcome.use_push_instead
    assert provider.sent == [] and db.claimed == set()


def test_a_consenting_patient_gets_the_fixed_text_once_with_a_cost_row() -> None:
    db, provider = ChannelDb(locale="hi"), FakeProvider("sms")
    d = _dispatcher(db, provider)
    assert run(d.dispatch(REQ_A, PATIENT)) is Outcome.SENT
    assert len(provider.sent) == 1
    sent = provider.sent[0]
    assert sent.to_phone == PHONE and sent.text == REMINDER_TEXT["hi"]
    assert db.ledger == [("sms", 24)], "one ledger row, with the estimated cost"
    assert db.results == [("sent", "fake-1", None)]


def test_a_second_dispatch_for_the_same_appointment_sends_nothing() -> None:
    db, provider = ChannelDb(), FakeProvider("sms")
    d = _dispatcher(db, provider)
    assert run(d.dispatch(REQ_A, PATIENT)) is Outcome.SENT
    again = run(d.dispatch(REQ_A, PATIENT))
    assert again is Outcome.DUPLICATE and not again.use_push_instead
    assert len(provider.sent) == 1 and len(db.ledger) == 1


def test_the_daily_cap_stops_further_sends_and_falls_back_to_push() -> None:
    db, provider = ChannelDb(), FakeProvider("sms")
    d = _dispatcher(db, provider, cap=1)
    assert run(d.dispatch(REQ_A, PATIENT)) is Outcome.SENT
    capped = run(d.dispatch(REQ_B, PATIENT))
    assert capped is Outcome.CAP and capped.use_push_instead
    assert len(provider.sent) == 1


def test_an_unknown_failure_is_recorded_and_never_retried_or_pushed() -> None:
    db, provider = ChannelDb(), FakeProvider("sms", fail_with=RuntimeError("timeout"))
    d = _dispatcher(db, provider)
    outcome = run(d.dispatch(REQ_A, PATIENT))
    assert outcome is Outcome.FAILED and not outcome.use_push_instead
    assert db.results == [("failed", None, "RuntimeError")]
    assert run(d.dispatch(REQ_A, PATIENT)) is Outcome.DUPLICATE


def test_a_definite_rejection_allows_the_push_fallback() -> None:
    db, provider = ChannelDb(), FakeProvider("sms", fail_with=ProviderRejectedError("sms"))
    outcome = run(_dispatcher(db, provider).dispatch(REQ_A, PATIENT))
    assert outcome is Outcome.REJECTED and outcome.use_push_instead


def test_no_provider_for_the_chosen_channel_falls_back() -> None:
    db = ChannelDb()
    d = ReminderDispatcher(db, {}, daily_cap=5, cost_paise={}, clock=lambda: EVENING)  # type: ignore[arg-type]
    assert run(d.dispatch(REQ_A, PATIENT)) is Outcome.NO_PROVIDER
    assert db.claimed == set()


# --- the existing job: flag off changes nothing; flag on settles each patient once -------------------------------------
class StubPush:
    def __init__(self) -> None:
        self.sent = 0

    async def notify_owner(self, owner: uuid.UUID, bodies: dict[str, str], data: dict[str, str]) -> int:
        self.sent += 1
        return 1


def test_job_without_dispatcher_uses_push_only() -> None:
    db, push = ChannelDb(), StubPush()
    job = AppointmentReminders(db, push, clock=lambda: EVENING)  # type: ignore[arg-type]
    assert run(job.remind_once()) == 2 and push.sent == 2 and db.claimed == set()


def test_job_with_dispatcher_sends_one_external_reminder_and_no_push_to_a_consenting_patient() -> None:
    db, push, provider = ChannelDb(), StubPush(), FakeProvider("sms")
    job = AppointmentReminders(db, push, clock=lambda: EVENING, dispatcher=_dispatcher(db, provider))  # type: ignore[arg-type]
    assert run(job.remind_once()) == 2
    assert len(provider.sent) == 2 and push.sent == 0  # two different appointments, one message each


def test_job_with_dispatcher_falls_back_to_push_for_a_patient_who_did_not_consent() -> None:
    db, push, provider = ChannelDb(consenting=False), StubPush(), FakeProvider("sms")
    job = AppointmentReminders(db, push, clock=lambda: EVENING, dispatcher=_dispatcher(db, provider))  # type: ignore[arg-type]
    assert run(job.remind_once()) == 2 and push.sent == 2 and provider.sent == []


# --- stubs: no network, no sending without configuration ----------------------------------------------------------------
MESSAGE = OutboundReminder(to_phone=PHONE, text=REMINDER_TEXT["en"], locale="en", idempotency_key="k")


@pytest.mark.parametrize("provider", [SmsProvider()])
def test_stub_providers_refuse_without_configuration(provider: Any) -> None:
    with pytest.raises(ProviderNotConfiguredError):
        run(provider.send(MESSAGE))


def test_stub_providers_refuse_with_credentials_but_no_transport() -> None:
    with pytest.raises(ProviderNotConfiguredError):
        run(SmsProvider(api_key=SecretStr("fake-key"), sender_id="FAKEID").send(MESSAGE))


def test_sms_payload_carries_the_fixed_text_and_dlt_ids_only() -> None:
    provider = SmsProvider(sender_id="FAKEID", dlt_entity_id="E1", dlt_template_ids={"en": "T1", "hi": "T2"})
    payload = provider.build_payload(MESSAGE)
    assert payload["message"] == REMINDER_TEXT["en"] and payload["to"] == PHONE
    assert payload["dlt_template_id"] == "T1" and payload["template_key"] == TEMPLATE_KEY
    hindi = OutboundReminder(to_phone=PHONE, text=REMINDER_TEXT["hi"], locale="hi", idempotency_key="k")
    assert provider.build_payload(hindi)["dlt_template_id"] == "T2"


def test_a_wired_fake_transport_is_the_only_way_anything_leaves() -> None:
    seen: list[dict[str, Any]] = []

    async def transport(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        seen.append(body)
        return {"message_id": "sms.FAKE"}

    result = run(
        SmsProvider(api_key=SecretStr("fake"), sender_id="FAKEID", transport=transport).send(MESSAGE)
    )
    assert result.provider_message_id == "sms.FAKE" and len(seen) == 1


def test_everything_is_off_by_default() -> None:
    s = Settings(_env_file=None)
    assert s.reminder_channel_enabled is False and s.reminder_provider == "off"
    assert s.reminder_webhook_secret is None and s.reminder_sms_api_key is None


# --- webhook ------------------------------------------------------------------------------------------------------
SECRET = "test-webhook-secret"  # not a real secret


def _hook(db: ChannelDb) -> ReminderWebhook:
    return ReminderWebhook(db, SecretStr(SECRET))  # type: ignore[arg-type]


def test_signature_verification() -> None:
    body = b'{"events": []}'
    assert verify_signature(SECRET, body, sign(SECRET, body))
    assert not verify_signature(SECRET, body, sign("other", body))
    assert not verify_signature(SECRET, body + b" ", sign(SECRET, body))
    assert not verify_signature(SECRET, body, None) and not verify_signature(SECRET, body, "")
    assert not verify_signature("", body, sign("", body)), "an empty secret never verifies"


def test_a_bad_signature_touches_nothing() -> None:
    db = ChannelDb()
    with pytest.raises(InvalidSignatureError):
        run(
            _hook(db).handle(
                "sms",
                b'{"events": [{"type": "inbound", "from": "+919999900001", "text": "STOP"}]}',
                "sha256=00",
            )
        )
    assert db.statements == []


def test_status_and_stop_events_are_applied() -> None:
    db = ChannelDb()
    body = json.dumps(
        {
            "events": [
                {"type": "status", "message_id": "m1", "status": "delivered"},
                {"type": "status", "message_id": "m2", "status": "weird"},
                {"type": "inbound", "from": PHONE, "text": "stop"},
                {"type": "inbound", "from": PHONE, "text": "hello"},
                "junk",
            ]
        }
    ).encode()
    result = run(_hook(db).handle("sms", body, sign(SECRET, body)))
    assert (result.status_updates, result.opt_outs, result.ignored) == (1, 1, 3)
    assert any("reminder_opt_out_by_phone" in sql and p == {"n": PHONE} for sql, p in db.statements)


def test_a_malformed_signed_body_is_ignored_not_an_error() -> None:
    db = ChannelDb()
    body = b"not json"
    assert run(_hook(db).handle("sms", body, sign(SECRET, body))).ignored == 1
