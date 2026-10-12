"""A request limiter for the provider: a sliding-window requests-per-minute limit and an optional cap on
requests in flight. Both are configuration (`ADVISORAI_AI_PROVIDER_REQUESTS_PER_MINUTE`,
`ADVISORAI_AI_MAX_CONCURRENT_REQUESTS`), never a provider-specific constant in code: the provider's real
limit is something the operator knows and enters.

Every provider HTTP attempt takes one slot, retries included, so a retry storm cannot exceed the
configured rate. A caller that has to wait simply waits (it is bounded by the caller's own deadline);
nothing is dropped or skipped, which is how 51 specialists still all run, only in more waves. The
limiter is per process: with more than one backend instance, give each instance its share of the
provider's limit."""

import asyncio
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

WINDOW_S = 60.0


class RequestLimiter:
    def __init__(
        self,
        requests_per_minute: int = 0,
        max_concurrent: int = 0,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if requests_per_minute < 0 or max_concurrent < 0:
            raise ValueError("limits must be zero (off) or positive")
        self._rpm = requests_per_minute
        self._clock = clock
        self._sleep = sleep
        self._starts: deque[float] = deque()
        self._lock = asyncio.Lock()
        self._slots = asyncio.Semaphore(max_concurrent) if max_concurrent else None
        self.waited_s = 0.0  # total time callers spent waiting (observability)
        self._blocked_until = 0.0  # a provider "slow down" (HTTP 429): no new request starts before this time

    @property
    def enabled(self) -> bool:
        return bool(self._rpm) or self._slots is not None

    def cool_down(self, seconds: float) -> None:
        """The provider said to slow down: hold every new request for `seconds` (never shortens an earlier
        hold). Requests already in flight finish; the callers that wait here would have hit the limit."""
        if seconds > 0:
            self._blocked_until = max(self._blocked_until, self._clock() + seconds)

    async def _wait_cooldown(self) -> None:
        while (wait := self._blocked_until - self._clock()) > 0:
            self.waited_s += wait
            await self._sleep(wait)

    async def _take_rate_slot(self) -> None:
        if not self._rpm:
            return
        async with self._lock:  # one waiter at a time keeps the window exact and the order fair
            while True:
                now = self._clock()
                while self._starts and now - self._starts[0] >= WINDOW_S:
                    self._starts.popleft()
                if len(self._starts) < self._rpm:
                    self._starts.append(now)
                    return
                wait = WINDOW_S - (now - self._starts[0])
                self.waited_s += wait
                await self._sleep(wait)

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[None]:
        """Hold for the duration of one provider request."""
        if self._slots is not None:
            await self._slots.acquire()
        try:
            await self._wait_cooldown()
            await self._take_rate_slot()
            yield
        finally:
            if self._slots is not None:
                self._slots.release()
