"""Hard spending cap. Reserve worst-case cost BEFORE every paid call; refuse if spent+reserved > cap.

Money is kept as integer nano-USD so arithmetic is exact. The ledger file is shared between processes (flock).
Luna prices (per 1M tokens): input $0.10, cached input $0.01, output $0.50  => nano-USD per token: 100 / 10 / 500.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

try:  # POSIX
    import fcntl

    def _lock(f) -> None:
        fcntl.flock(f, fcntl.LOCK_EX)

    def _unlock(f) -> None:
        fcntl.flock(f, fcntl.LOCK_UN)
except ImportError:  # Windows: lock one byte of the lock file (same cross-process effect)
    import msvcrt

    def _lock(f) -> None:
        f.seek(0)
        while True:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                time.sleep(0.02)

    def _unlock(f) -> None:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

NANO = 1_000_000_000
PRICE_IN_NANO = 100      # $0.10 / 1M tokens
PRICE_CACHED_NANO = 10   # $0.01 / 1M tokens
PRICE_OUT_NANO = 500     # $0.50 / 1M tokens
HARD_CAP_USD = 15.00
HARD_CAP_NANO = int(HARD_CAP_USD * NANO)
IMAGE_TOKEN_ESTIMATE = 3000  # conservative per image

DEFAULT_LEDGER = Path(__file__).resolve().parents[1] / "budget" / "ledger.json"


class BudgetExhausted(Exception):
    code = "budget_exhausted"


class PaidCallsNotAllowed(Exception):
    code = "paid_not_allowed"


def usd_to_nano(usd: float) -> int:
    return int(round(usd * NANO))


def nano_to_usd(n: int) -> float:
    return n / NANO


def estimate_input_tokens(text_bytes: int, n_images: int = 0) -> int:
    # worst case: 1 token per 2 UTF-8 bytes (real text is ~4 bytes; Devanagari ~3 bytes/char), plus overhead and images
    return math.ceil(text_bytes / 2) + 200 + n_images * IMAGE_TOKEN_ESTIMATE


def worst_case_nano(input_tokens: int, max_output_tokens: int) -> int:
    return input_tokens * PRICE_IN_NANO + max_output_tokens * PRICE_OUT_NANO


def actual_nano(input_tokens: int, cached_tokens: int, output_tokens: int) -> int:
    cached = min(cached_tokens, input_tokens)
    return (input_tokens - cached) * PRICE_IN_NANO + cached * PRICE_CACHED_NANO + output_tokens * PRICE_OUT_NANO


class BudgetGuard:
    """Persistent cap (ledger file) plus an in-memory per-run cap."""

    def __init__(self, ledger_path: str | Path | None = None, cap_usd: float = HARD_CAP_USD,
                 run_budget_usd: float | None = None) -> None:
        self.path = Path(ledger_path or os.environ.get("ROHINI_BUDGET_LEDGER") or DEFAULT_LEDGER)
        # The cap can be lowered for tests/runs but never raised above the hard cap.
        self.cap_nano = min(usd_to_nano(cap_usd), HARD_CAP_NANO)
        self.run_cap_nano = usd_to_nano(run_budget_usd) if run_budget_usd is not None else None
        self.run_spent_nano = 0
        self.run_reserved: dict[str, int] = {}
        self._tlock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    # ---- file access under lock
    @contextmanager
    def _locked(self) -> Iterator[dict]:
        lock_path = self.path.with_suffix(".lock")
        with open(lock_path, "a+") as lf:
            _lock(lf)
            try:
                if self.path.exists() and self.path.stat().st_size > 0:
                    state = json.loads(self.path.read_text(encoding="utf-8"))
                else:
                    state = {"spent_nano": 0, "reserved": {}, "calls": 0, "cap_usd": HARD_CAP_USD}
                yield state
                tmp = self.path.with_suffix(".tmp")
                tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
                os.replace(tmp, self.path)
            finally:
                _unlock(lf)

    def status(self) -> dict:
        with self._locked() as st:
            reserved = sum(st["reserved"].values())
            return {"spent_usd": nano_to_usd(st["spent_nano"]), "reserved_usd": nano_to_usd(reserved),
                    "cap_usd": nano_to_usd(self.cap_nano), "calls": st["calls"],
                    "run_spent_usd": nano_to_usd(self.run_spent_nano)}

    def reserve(self, worst_case: int) -> str:
        """Reserve BEFORE the call. Raises BudgetExhausted if spent + reserved + worst_case > cap."""
        with self._tlock, self._locked() as st:
            total = st["spent_nano"] + sum(st["reserved"].values()) + worst_case
            if total > self.cap_nano:
                raise BudgetExhausted("total cap would be exceeded")
            if self.run_cap_nano is not None:
                run_total = self.run_spent_nano + sum(self.run_reserved.values()) + worst_case
                if run_total > self.run_cap_nano:
                    raise BudgetExhausted("per-run budget would be exceeded")
            rid = uuid.uuid4().hex
            st["reserved"][rid] = worst_case
            self.run_reserved[rid] = worst_case
            return rid

    def commit(self, rid: str, actual: int) -> None:
        """Record the true actual cost (never hidden; if it ever exceeded the reservation, the overrun is booked)."""
        with self._tlock, self._locked() as st:
            st["reserved"].pop(rid, 0)
            self.run_reserved.pop(rid, None)
            charge = actual
            st["spent_nano"] += charge
            st["calls"] += 1
            self.run_spent_nano += charge

    def release(self, rid: str) -> None:
        """Call definitely did not happen / was not billed."""
        with self._tlock, self._locked() as st:
            st["reserved"].pop(rid, None)
            self.run_reserved.pop(rid, None)

    def commit_worst_case(self, rid: str) -> None:
        """Ambiguous outcome (e.g. timeout after sending): charge the whole reservation."""
        with self._tlock, self._locked() as st:
            reserved = st["reserved"].pop(rid, 0)
            self.run_reserved.pop(rid, None)
            st["spent_nano"] += reserved
            st["calls"] += 1
            self.run_spent_nano += reserved


def paid_allowed(env: dict[str, str] | None = None) -> bool:
    return (env if env is not None else os.environ).get("ROHINI_ALLOW_PAID") == "1"


def now() -> float:
    return time.time()
