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


REMINDER_BODY = {
    "en": "You have an appointment tomorrow.",
    "hi": "कल आपका अपॉइंटमेंट है।",
    "hinglish": "Kal aapka appointment hai.",
}


# Visit Flow v2: one distinct line per kind of event. Fixed words only: no name, no clinic, no date or time,
# nothing about health.
# (Hindi and Hinglish lines need a native-speaker read before launch.)
VISIT_BODIES: dict[str, dict[str, str]] = {
    "new_request": REQUEST_BODY,
    "confirmed": {
        "en": "Your appointment is confirmed.",
        "hi": "आपका अपॉइंटमेंट कन्फर्म हो गया है।",
        "hinglish": "Aapka appointment confirm ho gaya hai.",
    },
    "declined": {
        "en": "Your appointment request was declined.",
        "hi": "आपका अपॉइंटमेंट अनुरोध स्वीकार नहीं हुआ।",
        "hinglish": "Aapka appointment request accept nahi hua.",
    },
    "proposed_other_time": {
        "en": "The clinic suggested another time for you.",
        "hi": "क्लिनिक ने आपके लिए दूसरा समय सुझाया है।",
        "hinglish": "Clinic ne aapke liye doosra time suggest kiya hai.",
    },
    "cancelled_by_clinic": {
        "en": "Your appointment was cancelled by the clinic.",
        "hi": "क्लिनिक ने आपका अपॉइंटमेंट रद्द कर दिया है।",
        "hinglish": "Clinic ne aapka appointment cancel kar diya hai.",
    },
    "cancelled_by_patient": {
        "en": "A booking was cancelled by the patient.",
        "hi": "एक बुकिंग मरीज़ ने रद्द कर दी है।",
        "hinglish": "Ek booking patient ne cancel kar di hai.",
    },
    "expired": {
        "en": "An appointment request expired without an answer.",
        "hi": "एक अपॉइंटमेंट अनुरोध बिना जवाब के समाप्त हो गया।",
        "hinglish": "Ek appointment request bina jawab ke expire ho gaya.",
    },
    "proposal_accepted": {
        "en": "The new time was accepted.",
        "hi": "नया समय मंज़ूर कर लिया गया है।",
        "hinglish": "Naya time accept kar liya gaya hai.",
    },
    "proposal_declined": {
        "en": "The new time was declined.",
        "hi": "नया समय मंज़ूर नहीं किया गया।",
        "hinglish": "Naya time accept nahi kiya gaya.",
    },
    "rescheduled": {
        "en": "A patient asked to change their appointment time.",
        "hi": "एक मरीज़ ने अपने अपॉइंटमेंट का समय बदलने को कहा है।",
        "hinglish": "Ek patient ne apne appointment ka time badalne ko kaha hai.",
    },
    "share_revoked": {
        "en": "A patient stopped sharing their summary with you.",
        "hi": "एक मरीज़ ने आपके साथ अपना सार साझा करना बंद कर दिया है।",
        "hinglish": "Ek patient ne aapke saath apna saar share karna band kar diya hai.",
    },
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

    async def notify_pending_notices(self, limit: int = 200) -> int:
        """Send a push for each recent in-app notice not yet pushed (Visit Flow v2), then mark them pushed.

        The text is the fixed line for the notice type; the data carries only the type and the
        deep-link ids. With push off (no gateway) nothing is read or marked, and a notice stays
        in the in-app inbox, the primary path. Returns how many phones were reached."""
        if self._gateway is None:
            return 0
        async with self._db.system_session(SystemOperation.VISIT) as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            "select id, user_id, type, target_kind, target_id "
                            "from public.notices_push_pending(:n)"
                        ),
                        {"n": limit},
                    )
                )
                .mappings()
                .all()
            )
        reached, done = 0, []
        for row in rows:
            bodies = VISIT_BODIES.get(str(row["type"]))
            done.append(row["id"])
            if bodies is None:
                continue
            data = {"kind": "visit_notice", "type": str(row["type"]), "target_kind": str(row["target_kind"])}
            if row["target_id"] is not None:
                data["target_id"] = str(row["target_id"])
            try:
                reached += await self.notify_owner(row["user_id"], bodies, data)
            except (
                Exception
            ) as exc:  # one phone failing must not stop the rest; the in-app notice already exists
                logger.warning("visit_notice_push_failed error=%s", type(exc).__name__)
        if done:
            async with self._db.system_session(SystemOperation.VISIT) as conn:
                await conn.execute(
                    text("select public.notices_mark_pushed(cast(:ids as uuid[]))"), {"ids": done}
                )
        return reached
