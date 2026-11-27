"""Per-caller rate limits on calls that cost money or can be abused: failed sign-ins, uploads, chat, payments.

A sliding window kept in memory (one backend instance; a second would need a shared store).

Who is counted:
* a request with a bearer token that VERIFIES is counted against the token's subject (the user id), so a new
  sign-in or refresh does not give a new allowance;
* anything else (no token, a token that does not verify, a forged one) is counted against the client address,
  so rotating or inventing an `Authorization` header never gives a fresh allowance either.

The client address is the socket peer (`scope["client"]`), which uvicorn already rewrites from
`X-Forwarded-For` when started with `--proxy-headers --forwarded-allow-ips=<proxy range>` (Render: see
company/engineering/abuse-and-monitoring.md). A client-supplied `X-Forwarded-For` is never read unless
`trusted_proxy_hops` is set, and then only the entry that many hops from the RIGHT (the one the platform's own
proxy appended), never the left-most, client-written one. Over the limit the answer is 429 with `Retry-After`;
nothing about the request is logged."""

import re
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.auth.verifier import AuthError, AuthUnavailableError, JwtVerifier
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
    Rule("webhook", "POST", re.compile(rf"^{API}/payments/google-play/clinic-rtdn$"), 120, 60),
    Rule("analysis", "POST", re.compile(rf"^{API}/cases/[^/]+/(analysis|runs).*$"), 10, 60),
    # The one unauthenticated route: a doctor opening a shared case, or leaving a rating. Keyed by address
    # (no bearer token exists here), tighter than GENERAL, even though a token's own entropy already makes
    # guessing infeasible; this only slows down scraping and noisy logs.
    Rule("shared", "GET", re.compile(rf"^{API}/shared/[^/]+$"), 30, 60),
    Rule("shared", "POST", re.compile(rf"^{API}/shared/[^/]+/feedback$"), 10, 60),
    # A partner code is short; this slows down guessing it by brute force.
    Rule("partner_code", "POST", re.compile(rf"^{API}/partners/(check|redeem)$"), 10, 60),
    # Nearby search has no model cost but still hits the database on every map/location change.
    Rule("partner_nearby", "GET", re.compile(rf"^{API}/partners/nearby$"), 30, 60),
    Rule("partner_lead", "POST", re.compile(rf"^{API}/partners/[^/]+/lead$"), 30, 60),
    Rule("partner_report", "POST", re.compile(rf"^{API}/partners/[^/]+/report$"), 10, 60),
    # A clinic code is short and a scan is human-speed: slow down guessing codes, and sending in bulk.
    Rule("clinic_lookup", "GET", re.compile(rf"^{API}/clinic/lookup$"), 20, 60),
    Rule("clinic_slots", "GET", re.compile(rf"^{API}/clinic/slots$"), 20, 60),
    Rule("clinic_send", "POST", re.compile(rf"^{API}/clinic/send$"), 10, 60),
    # Asking for an appointment writes to a clinic's inbox, and applying to register creates work for a
    # person: both slow.
    Rule("appointment_request", "POST", re.compile(rf"^{API}/appointments$"), 6, 60),
    Rule(
        "appointment_decide", "POST", re.compile(rf"^{API}/clinic/[^/]+/appointments/[^/]+/decision$"), 30, 60
    ),
    Rule("clinic_apply", "POST", re.compile(rf"^{API}/clinic/apply$"), 3, 60),
    # Visit Flow v2: a booking request writes to a clinic's inbox; slot lists hit the database; the clinic's
    # actions and invites
    # are human-speed; revoking and cancelling are rare.
    Rule("visit_request", "POST", re.compile(rf"^{API}/visit/bookings$"), 6, 60),
    Rule("visit_slots", "GET", re.compile(rf"^{API}/visit/slots$"), 30, 60),
    Rule(
        "visit_clinic_act",
        "POST",
        re.compile(
            rf"^{API}/clinic/[^/]+/visit/bookings/[^/]+/(confirm|decline|propose|cancel|attendance|block)$"
        ),
        60,
        60,
    ),
    Rule(
        "visit_patient_act",
        "POST",
        re.compile(rf"^{API}/visit/(bookings/[^/]+/(cancel|respond|reschedule)|shares/[^/]+/revoke)$"),
        20,
        60,
    ),
    Rule("visit_invite", "POST", re.compile(rf"^{API}/clinic/[^/]+/invites$"), 10, 60),
)
AUTH_FAILURES = Rule("auth_failure", "*", re.compile(".*"), 20, 60)  # failed sign-ins per address
# Applied IN ADDITION to the rule above. A person (or a script) cannot make more than GENERAL calls a
# minute to any route, and cannot start more than the daily number of analyses or uploads, whatever
# the per-minute rules say.
GENERAL = Rule("api", "*", re.compile(rf"^{API}/(?!health).*$"), 240, 60)
DAILY: tuple[Rule, ...] = (
    Rule("analysis_day", "POST", re.compile(rf"^{API}/cases/[^/]+/(analysis|runs)$"), 40, 86_400),
    Rule("upload_day", "POST", re.compile(rf"^{API}/cases/[^/]+/documents/upload-url$"), 300, 86_400),
    Rule("chat_day", "POST", re.compile(rf"^{API}/cases/[^/]+/chat$"), 400, 86_400),
)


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


def client_address(headers: Headers, scope: Scope, trusted_proxy_hops: int = 0) -> str:
    """The real client address. With no trusted hops the socket peer (already corrected by uvicorn for a
    configured proxy range). With N trusted hops, the entry N from the right of X-Forwarded-For: the part
    of the header written by our own proxies, which the client cannot forge."""
    client = scope.get("client")
    peer = client[0] if client else "unknown"
    if trusted_proxy_hops > 0:
        parts = [p.strip() for p in headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(parts) >= trusted_proxy_hops:
            return parts[-trusted_proxy_hops][:64]
    return peer


async def _subject(headers: Headers, verifier: JwtVerifier | None) -> str | None:
    """The verified user id behind a bearer token, or None (no token, no verifier, or a token that fails)."""
    auth = headers.get("authorization", "")
    scheme, _, token = auth.partition(" ")
    if verifier is None or scheme.lower() != "bearer" or not token.strip():
        return None
    try:
        return "user:" + str((await verifier.verify(token.strip())).sub)
    except (AuthError, AuthUnavailableError):
        return None


def _applicable(method: str, path: str) -> list[Rule]:
    """The rules this request counts against: its own per-minute rule, any daily caps, and the general one."""
    found = [r for r in RULES if r.method == method and r.path.match(path)][:1]
    found += [r for r in DAILY if r.method == method and r.path.match(path)]
    if GENERAL.path.match(path):
        found.append(GENERAL)
    return found


class RateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        window: SlidingWindow | None = None,
        enabled: bool = True,
        verifier: JwtVerifier | None = None,
        trusted_proxy_hops: int = 0,
    ) -> None:
        self.app, self.window, self.enabled = app, window or SlidingWindow(), enabled
        self.verifier, self.hops = verifier, trusted_proxy_hops

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        address = client_address(headers, scope, self.hops)
        who = await _subject(headers, self.verifier) or "ip:" + address
        method, path = scope["method"], scope["path"]
        wait = self.window.over(AUTH_FAILURES.bucket, address, AUTH_FAILURES.limit, AUTH_FAILURES.window_s)
        applicable = _applicable(method, path)
        if wait is None:
            # Check every applicable rule first and count the request only if none is over, so a refused call
            # never uses up the allowance of the others.
            for rule in applicable:
                wait = self.window.over(rule.bucket, who, rule.limit, rule.window_s)
                if wait is not None:
                    break
            else:
                for rule in applicable:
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
