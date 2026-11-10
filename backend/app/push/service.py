"""Registering phones, and telling them a summary is ready."""

import logging
import uuid

from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.db.database import Database, SystemOperation
from app.push.fcm import PushGateway

logger = logging.getLogger("advisorai.push")

LOCALES = ("en", "hi", "hinglish")
TITLE = "Rohini AI"
# The words of the notice, and only these: no name, no case title, no result, nothing about health.
BODY = {
    "en": "Your summary is ready.",
    "hi": "आपका सार तैयार है।",
    "hinglish": "Aapka saar taiyaar hai.",
}


class PushService:
    def __init__(self, database: Database, gateway: PushGateway | None) -> None:
        self._db = database
        self._gateway = gateway

    async def register(self, user: CurrentUser, token: str, locale: str) -> None:
        async with self._db.user_session(user) as conn:
            await conn.execute(
                text("select public.push_device_register(:token, :locale)"),
                {"token": token, "locale": locale if locale in LOCALES else "en"},
            )

    async def unregister(self, user: CurrentUser, token: str) -> None:
        async with self._db.user_session(user) as conn:
            await conn.execute(text("select public.push_device_unregister(:token)"), {"token": token})

    async def notify_summary_ready(self, owner: uuid.UUID, case_id: uuid.UUID) -> int:
        """Tell every phone of this account. Returns how many were reached. A notice is a courtesy, and
        the summary is already saved."""
        if self._gateway is None:
            return 0
        async with self._db.system_session(SystemOperation.PUSH) as conn:
            rows = (
                await conn.execute(
                    text("select token, locale from public.push_devices_for_owner(:owner)"), {"owner": owner}
                )
            ).all()
        reached = 0
        for token, locale in rows:
            result = await self._gateway.send(
                token, TITLE, BODY.get(locale, BODY["en"]), {"kind": "summary_ready", "case_id": str(case_id)}
            )
            if result == "sent":
                reached += 1
            elif result == "invalid_token":
                async with self._db.system_session(SystemOperation.PUSH) as conn:
                    await conn.execute(text("select public.push_device_forget(:token)"), {"token": token})
        return reached
