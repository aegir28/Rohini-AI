"""Per-caller rate limits on calls that cost money or can be abused: failed sign-ins, uploads, chat, payments.

A sliding window kept in memory (one backend instance; a second would need a shared store). The caller is the
bearer token's hash when there is one, otherwise the client address. Over the limit the answer is 429 with
`Retry-After`; nothing about the request is logged."""

import hashlib
import re
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response
from app.schemas.errors import ErrorCode


@dataclass(frozen=True, slots=True)
class Rule:
    bucket: str
    method: str
    path: re.Pattern[str]
    limit: int
    window_s: float


API = "/api/v1"
RULES: tuple[Rule, ...] = (
    Rule("upload", "POST", re.compile(rf"^{API}/cases/[^/]+/documents/(upload-url|[^/]+/complete)$"), 30, 60),
    Rule("chat", "POST", re.compile(rf"^{API}/cases/[^/]+/chat(/.*)?$"), 20, 60),
    Rule("payment", "POST", re.compile(rf"^{API}/credits/(orders|confirm|play/confirm)$"), 10, 60),
    Rule("webhook", "POST", re.compile(rf"^{API}/payments/google-play/voided-check$"), 30, 60),
    Rule("webhook", "POST", re.compile(rf"^{API}/payments/razorpay/webhook$"), 120, 60),
    Rule("analysis", "POST", re.compile(rf"^{API}/cases/[^/]+/(analysis|runs).*$"), 10, 60),
)
AUTH_FAILURES = Rule("auth_failure", "*", re.compile(".*"), 20, 60)  # failed sign-ins per address


class SlidingWindow:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._clock = clock

    def _trim(self, key: tuple[str, str], window_s: float) -> deque[float]:
        q, now = self._hits[key], self._clock()
        while q and now - q[0] >= window_s:
            q.popleft()
        return q

    def over(self, bucket: str, caller: str, limit: int, window_s: float) -> float | None:
        """Seconds to wait when `caller` has already used `limit` in the window, else None."""
        q = self._trim((bucket, caller), window_s)
        return None if len(q) < limit else max(1.0, window_s - (self._clock() - q[0]))

    def hit(self, bucket: str, caller: str, window_s: float) -> None:
        self._trim((bucket, caller), window_s).append(self._clock())

    def sweep(self) -> None:
        for key in [k for k, q in self._hits.items() if not q]:
            del self._hits[key]


def _caller(headers: Headers, scope: Scope) -> tuple[str, str]:
    auth = headers.get("authorization")
    forwarded = headers.get("x-forwarded-for", "").split(",")[0].strip()
    client = scope.get("client")
    address = forwarded or (client[0] if client else "unknown")
    token = hashlib.sha256(auth.encode()).hexdigest()[:16] if auth else address
    return token, address


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, *, window: SlidingWindow | None = None, enabled: bool = True) -> None:
        self.app, self.window, self.enabled = app, window or SlidingWindow(), enabled

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        who, address = _caller(headers, scope)
        method, path = scope["method"], scope["path"]
        wait = self.window.over(AUTH_FAILURES.bucket, address, AUTH_FAILURES.limit, AUTH_FAILURES.window_s)
        rule = next((r for r in RULES if r.method == method and r.path.match(path)), None)
        if wait is None and rule is not None:
            wait = self.window.over(rule.bucket, who, rule.limit, rule.window_s)
            if wait is None:
                self.window.hit(rule.bucket, who, rule.window_s)
        if wait is not None:
            response = error_response(
                429,
                ErrorCode.HTTP_ERROR,
                "Too many requests. Please wait a moment and try again.",
                headers={"Retry-After": str(int(wait))},
            )
            await response(scope, receive, send)
            return

        async def watch(message: Message) -> None:
            if message["type"] == "http.response.start" and message["status"] == 401:
                self.window.hit(AUTH_FAILURES.bucket, address, AUTH_FAILURES.window_s)
            await send(message)

        await self.app(scope, receive, watch)
