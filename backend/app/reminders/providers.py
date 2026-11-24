"""Provider-agnostic sending. A provider turns one fixed reminder into one message at one phone number.

* `FakeProvider` records sends in memory (tests). `LogProvider` logs the fact of a send by type only,
  never the number or the text (dry runs).
* `SmsProvider` is a STUB: it builds the request body, but makes no network
  call. Without credentials AND a wired transport they refuse to send (`ProviderNotConfiguredError`).
  No HTTP client is imported here.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from pydantic import SecretStr

from app.reminders.messages import TEMPLATE_KEY

logger = logging.getLogger("advisorai.reminders")

Channel = Literal["sms"]


class ProviderNotConfiguredError(Exception):
    """Credentials or transport are missing: nothing was sent."""


class ProviderRejectedError(Exception):
    """The provider definitely did not accept the message (so nothing was sent and a fallback is safe)."""


@dataclass(frozen=True)
class OutboundReminder:
    to_phone: str
    text: str
    locale: str
    idempotency_key: str  # the delivery id: pass it to the provider where it supports one


@dataclass(frozen=True)
class SendResult:
    provider_message_id: str | None


class ReminderProvider(Protocol):
    name: str
    channel: Channel

    async def send(self, message: OutboundReminder) -> SendResult: ...


@dataclass
class FakeProvider:
    channel: Channel = "sms"
    name: str = "fake"
    fail_with: Exception | None = None
    sent: list[OutboundReminder] = field(default_factory=list)

    async def send(self, message: OutboundReminder) -> SendResult:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(message)
        return SendResult(provider_message_id=f"fake-{len(self.sent)}")


@dataclass
class LogProvider:
    channel: Channel = "sms"
    name: str = "log"

    async def send(self, message: OutboundReminder) -> SendResult:
        logger.info("reminder_dry_run channel=%s locale=%s", self.channel, message.locale)
        return SendResult(provider_message_id=None)


# A transport is the one place a network call would live. It is injected, never created here.
Transport = Callable[[str, dict[str, str], dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass
class SmsProvider:
    """Transactional SMS through a DLT-registered gateway. STUB: the gateway is not chosen yet (founder
    decision), so the request shape here is generic and must be replaced by the chosen gateway's."""

    api_key: SecretStr | None = None
    sender_id: str | None = None
    # DLT ids the founder receives at registration: the principal entity and the approved content template.
    dlt_entity_id: str | None = None
    dlt_template_ids: dict[str, str] = field(default_factory=dict)  # locale -> template id
    transport: Transport | None = None
    channel: Channel = "sms"
    name: str = "sms"

    def build_payload(self, message: OutboundReminder) -> dict[str, Any]:
        return {
            "sender": self.sender_id,
            "to": message.to_phone,
            "message": message.text,
            "template_key": TEMPLATE_KEY,
            "dlt_entity_id": self.dlt_entity_id,
            "dlt_template_id": self.dlt_template_ids.get("hi" if message.locale == "hi" else "en"),
        }

    async def send(self, message: OutboundReminder) -> SendResult:
        if self.api_key is None or not self.sender_id or self.transport is None:
            raise ProviderNotConfiguredError("sms")
        response = await self.transport(
            # placeholder host: never resolvable until a gateway is chosen
            "https://sms-gateway.invalid/send",
            {"Authorization": f"Bearer {self.api_key.get_secret_value()}"},
            self.build_payload(message),
        )
        message_id = response.get("message_id")
        if not message_id:
            raise ProviderRejectedError("sms")
        return SendResult(provider_message_id=str(message_id))
