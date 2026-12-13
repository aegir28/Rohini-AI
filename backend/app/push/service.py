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


# Appointment notices carry no name, no clinic, no date and nothing about health: only that something needs
# a look.
REQUEST_BODY = {
    "en": "You have a new appointment request.",
    "hi": "आपके पास नया अपॉइंटमेंट अनुरोध है।",
    "hinglish": "Aapke paas naya appointment request hai.",
}
ANSWER_BODY = {
    "en": "Your appointment request has an answer.",
    "hi": "आपके अपॉइंटमेंट अनुरोध का जवाब आ गया है।",
    "hinglish": "Aapke appointment request ka jawab aa gaya hai.",
}


# To the clinic once it confirms an appointment that carries a case. Nothing about the patient or health.
BRIEF_BODY = {
    "en": "A patient brief is ready for a confirmed appointment.",
    "hi": "पक्के अपॉइंटमेंट के लिए मरीज़ का सार तैयार है।",
    "hinglish": "Confirmed appointment ke liye patient brief taiyaar hai.",
}


REMINDER_BODY = {
    "en": "You have an appointment tomorrow.",
    "hi": "कल आपका अपॉइंटमेंट है।",
    "hinglish": "Kal aapka appointment hai.",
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
        return await self.notify_owner(owner, BODY, {"kind": "summary_ready", "case_id": str(case_id)})

    async def notify_owner(self, owner: uuid.UUID, bodies: dict[str, str], data: dict[str, str]) -> int:
        """Send one notice (in each phone's language) to every phone of this account. Returns how many were
        reached. Dead tokens are forgotten."""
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
            result = await self._gateway.send(token, TITLE, bodies.get(locale, bodies["en"]), data)
            if result == "sent":
                reached += 1
            elif result == "invalid_token":
                async with self._db.system_session(SystemOperation.PUSH) as conn:
                    await conn.execute(text("select public.push_device_forget(:token)"), {"token": token})
        return reached
