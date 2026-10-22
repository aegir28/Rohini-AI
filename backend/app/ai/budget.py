"""Spend control for the whole prototype, not just one run.

The prototype has a fixed model budget (INR 5,000 at the time of writing, a configuration value). Three
layers cooperate, all in integer micro-USD:

* `RunBudget` (usage.py): a per-run cap, so one runaway case cannot spend the whole budget.
* `LedgerBudgetGuard` (here): a cap on CUMULATIVE spend, read from the `model_usage` ledger, with a reserve
  kept back, alerts as the budget is consumed, and a hard stop. Every call reserves its worst-case cost BEFORE
  it is made (input estimate + the maximum output tokens), so parallel specialist calls cannot overshoot.
  WHERE the reservation lives is a `ReservationStore`: in Postgres (`PostgresReservationStore`, atomic across
  every backend process, the production path) or in this process (`InMemoryReservationStore`, tests and the
  offline demo, where there is one process).
* a per-call cap (`GatewayRequest.max_call_cost_micro_usd`, from the agent's registry entry).

A model whose price is not entered has an unknown cost, and unknown cost cannot be budgeted: while a guard is
active such a call is refused (`budget_unpriced_model`) instead of being waved through.
"""

import asyncio
import itertools
import logging
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.ai.types import GatewayError
from app.ai.usage import AIMetrics, Reservation

logger = logging.getLogger("advisorai.ai")
_MICROS = 1_000_000


def inr_to_micro_usd(inr: Decimal, inr_per_usd: Decimal) -> int:
    """Budget in rupees to integer micro-USD at an explicit, configured exchange rate."""
    if inr_per_usd <= 0:
        raise ValueError("inr_per_usd must be positive")
    return int(inr / inr_per_usd * _MICROS)


def estimate_input_tokens(text: str) -> int:
    """Conservative (over-)estimate: one token per three characters."""
    return max(1, math.ceil(len(text) / 3))


class SpendReader(Protocol):
    async def total_micro_usd(self) -> int:
        """Cumulative recorded spend (priced calls only)."""
        ...


class InMemorySpendReader:
    """Reads an in-memory usage sink (tests and the fake-provider demo)."""

    def __init__(self, sink: "HasTotal") -> None:
        self._sink = sink

    async def total_micro_usd(self) -> int:
        return self._sink.total_cost_micro_usd()


class HasTotal(Protocol):
    def total_cost_micro_usd(self) -> int: ...


class ReservationStore(Protocol):
    async def reserve(self, micro_usd: int, usable_micro_usd: int, ttl_seconds: int) -> Reservation:
        """Check-and-reserve in ONE indivisible step."""
        ...

    async def release(self, token: str) -> None: ...

    async def hold(self, token: str) -> None:
        """Keep this reservation counting until a person reconciles it (it no longer expires)."""
        ...

    async def totals(self) -> tuple[int, int]:
        """(spent, in flight), for status and alerts."""
        ...


class InMemoryReservationStore:
    """Single-process reservations behind an asyncio lock. NOT cross-process: with several workers use
    `PostgresReservationStore` (app/ai/usage.py), whose reservation is atomic in the database."""

    def __init__(self, reader: SpendReader) -> None:
        self._reader = reader
        self._lock = asyncio.Lock()
        self._held: dict[str, int] = {}
        self._ids = itertools.count(1)

    async def reserve(self, micro_usd: int, usable_micro_usd: int, ttl_seconds: int) -> Reservation:
        del ttl_seconds  # in-process reservations cannot outlive the process
        async with self._lock:
            spent = await self._reader.total_micro_usd()
            in_flight = sum(self._held.values())
            if spent + in_flight + micro_usd > usable_micro_usd:
                return Reservation(None, spent, in_flight)
            token = f"mem-{next(self._ids)}"
            self._held[token] = micro_usd
            return Reservation(token, spent, in_flight + micro_usd)

    async def release(self, token: str) -> None:
        self._held.pop(token, None)

    async def hold(self, token: str) -> None:
        # An in-process reservation never expires on its own: holding it means simply not releasing it.
        return None

    async def totals(self) -> tuple[int, int]:
        return await self._reader.total_micro_usd(), sum(self._held.values())


class BudgetGuard(Protocol):
    async def reserve(self, estimated_micro_usd: int | None) -> str:
        """Reserve the worst-case cost of one call. Raises GatewayError when the budget would be exceeded."""
        ...

    async def release(self, reservation: str) -> None: ...

    async def hold(self, reservation: str) -> None:
        """The call's cost could not be recorded: keep the reservation counting; pause new reservations."""
        ...


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    cap_micro_usd: int
    reserve_micro_usd: int
    spent_micro_usd: int
    in_flight_micro_usd: int

    @property
    def usable_micro_usd(self) -> int:
        return self.cap_micro_usd - self.reserve_micro_usd

    @property
    def fraction_used(self) -> float:
        return self.spent_micro_usd / self.usable_micro_usd if self.usable_micro_usd else 1.0


class LedgerBudgetGuard:
    def __init__(
        self,
        cap_micro_usd: int,
        reader: SpendReader | None = None,
        *,
        store: ReservationStore | None = None,
        reserve_fraction: float = 0.10,
        alert_fractions: tuple[float, ...] = (0.5, 0.8, 0.95),
        reservation_ttl_seconds: int = 1800,
        metrics: AIMetrics | None = None,
        ledger_cooldown_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if cap_micro_usd <= 0 or not 0 <= reserve_fraction < 1:
            raise ValueError("a positive cap and a reserve fraction in [0, 1) are required")
        if store is None:
            if reader is None:
                raise ValueError("a spend reader or a reservation store is required")
            store = InMemoryReservationStore(reader)
        self._cap = cap_micro_usd
        self._reserve = int(cap_micro_usd * reserve_fraction)
        self._store = store
        self._alerts = sorted(alert_fractions)
        self._alerted: set[float] = set()
        self._ttl = reservation_ttl_seconds
        self._cooldown = ledger_cooldown_seconds
        self._clock = clock
        self._blocked_until = 0.0
        self._metrics = metrics or AIMetrics()

    async def status(self) -> BudgetStatus:
        spent, in_flight = await self._store.totals()
        return BudgetStatus(self._cap, self._reserve, spent, in_flight)

    async def reserve(self, estimated_micro_usd: int | None) -> str:
        if self._clock() < self._blocked_until:
            # The usage ledger recently failed to record a call: spend may be uncounted, so reserve nothing
            # more until the cooldown ends (fail closed).
            self._metrics.incr("budget_ledger_blocked")
            raise GatewayError("ledger_unavailable")
        if estimated_micro_usd is None:
            self._metrics.incr("budget_unpriced_refused")
            raise GatewayError("budget_unpriced_model")
        if estimated_micro_usd <= 0:
            # A free call needs no reservation, but it is still checked against a spent budget.
            estimated_micro_usd = 1
        usable = self._cap - self._reserve
        outcome = await self._store.reserve(estimated_micro_usd, usable, self._ttl)
        self._alert(
            BudgetStatus(self._cap, self._reserve, outcome.spent_micro_usd, outcome.in_flight_micro_usd)
        )
        if outcome.token is None:
            self._metrics.incr("budget_total_refused")
            logger.warning("model budget stop: the next call would pass the usable budget")
            raise GatewayError("total_budget_exceeded")
        return outcome.token

    async def hold(self, reservation: str) -> None:
        self._blocked_until = self._clock() + self._cooldown
        self._metrics.incr("budget_reservation_held")
        try:
            await self._store.hold(reservation)
        # broad on purpose: a ledger failure must not break the call; the reservation expires by ttl
        except Exception:
            # The reservation row stays until its ttl, and this process refuses new reservations meanwhile.
            logger.critical("budget reservation could not be held; it will expire (ttl)", exc_info=True)

    async def release(self, reservation: str) -> None:
        try:
            await self._store.release(reservation)
        # broad on purpose: a ledger failure must not break the call; the reservation expires by ttl
        except Exception:
            # The reservation expires on its own (ttl); a failed release must not fail a finished call.
            logger.error("budget reservation release failed; it will expire", exc_info=True)

    def _alert(self, status: BudgetStatus) -> None:
        for fraction in self._alerts:
            if status.fraction_used >= fraction and fraction not in self._alerted:
                self._alerted.add(fraction)
                self._metrics.incr(f"budget_alert_{int(fraction * 100)}")
                logger.warning("model budget alert: %d%% of the usable budget is spent", int(fraction * 100))


class DailySpendReader(Protocol):
    async def spent_today_micro_usd(self) -> int:
        """Recorded priced spend since 00:00 UTC today."""
        ...


class DailyCappedGuard:
    """A daily cap on top of any budget guard (the cumulative cap and its atomic reservations stay in force).

    A reservation that would take today's recorded spend past the daily cap is refused
    (`daily_budget_exceeded`) before the inner guard is asked. Today's spend is read from the ledger; unlike
    the cumulative cap this check is not atomic across backend processes, so concurrent calls can overshoot
    a day by at most what is in flight, while the cumulative cap (the hard stop) is never exceeded."""

    def __init__(
        self,
        inner: BudgetGuard,
        reader: DailySpendReader,
        daily_cap_micro_usd: int,
        metrics: AIMetrics | None = None,
    ) -> None:
        if daily_cap_micro_usd <= 0:
            raise ValueError("a positive daily cap is required")
        self._inner = inner
        self._reader = reader
        self._cap = daily_cap_micro_usd
        self._metrics = metrics or AIMetrics()

    async def reserve(self, estimated_micro_usd: int | None) -> str:
        if estimated_micro_usd is not None:
            spent = await self._reader.spent_today_micro_usd()
            if spent + max(estimated_micro_usd, 1) > self._cap:
                self._metrics.incr("budget_daily_refused")
                logger.warning("model budget stop: the next call would pass today's cap")
                raise GatewayError("daily_budget_exceeded")
        return await self._inner.reserve(estimated_micro_usd)

    async def release(self, reservation: str) -> None:
        await self._inner.release(reservation)

    async def hold(self, reservation: str) -> None:
        await self._inner.hold(reservation)
