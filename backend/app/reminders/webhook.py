"""Delivery-status and STOP webhook (skeleton). The provider calls us; we verify the signature
BEFORE reading the body.

The body shape here is a normalised one: {"events": [{"type": "status", "message_id": "...",
"status": "delivered", "error_code": null} | {"type": "inbound", "from": "+91...", "text": "STOP"}]}.
Each real provider's payload (Meta's `entry/changes` format, the SMS gateway's report format) needs a
small adapter to this shape once they are chosen. Signature: hex HMAC-SHA256 of the raw body, header
value `sha256=<hex>` (the scheme Meta uses; verify for the SMS gateway). Nothing in a payload is logged."""

import hashlib
import hmac
import json
import logging
from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, Request
from pydantic import SecretStr
from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.reminders.messages import is_stop

logger = logging.getLogger("advisorai.reminders")

STATUSES = frozenset({"sent", "delivered", "read", "failed"})
MAX_BODY_BYTES = 256 * 1024


class InvalidSignatureError(Exception):
    pass


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def verify_signature(secret: str, body: bytes, header: str | None) -> bool:
    if not secret or not header:
        return False
    return hmac.compare_digest(sign(secret, body), header.strip())


@dataclass
class WebhookResult:
    status_updates: int = 0
    opt_outs: int = 0
    ignored: int = 0


class ReminderWebhook:
    def __init__(self, database: Database, secret: SecretStr) -> None:
        self._db, self._secret = database, secret

    async def handle(self, provider: str, body: bytes, signature: str | None) -> WebhookResult:
        if not verify_signature(self._secret.get_secret_value(), body, signature):
            raise InvalidSignatureError
        try:
            events = json.loads(body).get("events", [])
        except (ValueError, AttributeError):
            return WebhookResult(ignored=1)
        result = WebhookResult()
        for event in events if isinstance(events, list) else []:
            if not isinstance(event, dict):
                result.ignored += 1
                continue
            inbound_text = event.get("text")
            if event.get("type") == "status" and event.get("status") in STATUSES and event.get("message_id"):
                async with self._db.system_session(SystemOperation.REMINDER_CHANNEL) as conn:
                    await conn.execute(
                        text("select public.reminder_delivery_status_update(:p, :m, :s, :e)"),
                        {
                            "p": provider,
                            "m": str(event["message_id"]),
                            "s": event["status"],
                            "e": event.get("error_code"),
                        },
                    )
                result.status_updates += 1
            elif (
                event.get("type") == "inbound"
                and isinstance(inbound_text, str)
                and is_stop(inbound_text)
                and event.get("from")
            ):
                async with self._db.system_session(SystemOperation.REMINDER_CHANNEL) as conn:
                    await conn.execute(
                        text("select public.reminder_opt_out_by_phone(:n)"), {"n": str(event["from"])}
                    )
                result.opt_outs += 1
            else:
                result.ignored += 1
        logger.info(
            "reminder_webhook provider=%s status=%d stop=%d ignored=%d",
            provider,
            result.status_updates,
            result.opt_outs,
            result.ignored,
        )
        return result


def webhook_router(webhook: ReminderWebhook) -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.post("/webhooks/reminders/{provider}")
    async def receive(provider: str, request: Request) -> dict[str, bool]:
        if provider not in {"sms"}:
            raise HTTPException(404)
        body = await request.body()
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413)
        try:
            await webhook.handle(provider, body, request.headers.get("x-signature-256"))
        except InvalidSignatureError:
            raise HTTPException(401) from None
        return {"ok": True}

    return router
