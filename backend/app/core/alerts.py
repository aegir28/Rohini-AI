"""Alerts to the team when something breaks in production, so a failure is not found by a user first.

One optional webhook (`ADVISORAI_ALERT_WEBHOOK_URL`). The body is `{"text": "..."}`, which Slack,
Discord-compatible
relays, Google Chat and Microsoft Teams connectors all accept. An alert carries only a kind, a run id
and a short
code: never a name, an email, a document, a case title or any medical text. The same kind is sent at most once
every `cooldown` seconds, so a bad hour is one message, not five hundred. A failure to send is logged
by type and
never reaches the caller: an alert is a courtesy and can never fail a run."""

import logging
import time
from collections.abc import Callable, Mapping
from typing import Protocol

import httpx

logger = logging.getLogger("advisorai.alerts")

COOLDOWN_SECONDS = 300.0
_SAFE_KEYS = frozenset({"run", "stage", "code", "reason", "count", "status", "job"})


class Alerts(Protocol):
    async def send(self, kind: str, detail: Mapping[str, str | int] | None = None) -> bool: ...


def _line(kind: str, detail: Mapping[str, str | int] | None) -> str:
    parts = [f"{k}={str(v)[:80]}" for k, v in sorted((detail or {}).items()) if k in _SAFE_KEYS]
    return "Rohini AI alert: " + kind + (" (" + ", ".join(parts) + ")" if parts else "")


class WebhookAlerts:
    def __init__(
        self,
        url: str,
        http: httpx.AsyncClient,
        *,
        clock: Callable[[], float] = time.monotonic,
        cooldown: float = COOLDOWN_SECONDS,
    ) -> None:
        self._url, self._http, self._clock, self._cooldown = url, http, clock, cooldown
        self._last: dict[str, float] = {}

    async def send(self, kind: str, detail: Mapping[str, str | int] | None = None) -> bool:
        now = self._clock()
        last = self._last.get(kind)
        if last is not None and now - last < self._cooldown:
            return False
        self._last[kind] = now
        try:
            response = await self._http.post(self._url, json={"text": _line(kind, detail)}, timeout=8.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("alert_send_failed kind=%s error=%s", kind, type(exc).__name__)
            return False
        return True


class NoAlerts:
    async def send(self, kind: str, detail: Mapping[str, str | int] | None = None) -> bool:
        return False
