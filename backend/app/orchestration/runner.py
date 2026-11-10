"""The in-process runner: the analysis is driven by the backend itself instead of one n8n call per stage.

Why: every stage was a separate round trip (backend -> n8n cloud -> backend, a signed HTTP call each, plus a database
round trip) that cost 6-8 seconds even for stages that make no model call, about 100 seconds per run on a free instance;
n8n reported "Success" whenever the HTTP call returned 200 even when the stage had failed; and the run had no deadline of
its own. The stage graph (registry/workflows.yaml), the stage handlers and every check are the SAME code n8n called; only the
driver changes, and n8n stays available (`ADVISORAI_ORCHESTRATOR=n8n`).

What this adds:
* stages whose dependencies are done run AT THE SAME TIME (the Interim Doctor's independent analysis now runs with the
  specialists, evidence retrieval with routing, the cross-review with the interim review);
* a hard overall deadline: when it passes, every running stage is stopped and the run is finalised from what is complete
  and verified (`OrchestrationService.finalize`), never left hanging;
* every stage has a timeout, every retry loop a maximum count and time;
* a stage that cannot go on (a critical failure) stops the launching of further stages and the run is finalised the same way;
* a watchdog: a run with no progress for `watchdog_stall_seconds` is resumed once from its last good stage, and finalised
  when that does not help, and the administrator can see it (artifact `quality_log` key "watchdog").
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.core.run_context import bind_run
from app.core.tracing import span
from app.orchestration.contracts import OrchestrationStart, StageDescriptor, StageResult
from app.orchestration.service import OrchestrationService, StageError
from app.orchestration.store import OrchestrationStore

logger = logging.getLogger("advisorai.orchestration")
RECOVERY_EVERY_SWEEPS = 10  # about every 3 minutes: failed first reviews get a fresh one


@dataclass(frozen=True)
class RunnerConfig:
    hard_deadline_seconds: float = 300.0  # the absolute end of a run (5 min)
    # Kept for the Interim Doctor's step B, verification, the questions and the report: the specialists are cut off
    # this long before the hard deadline (slow and unrelated ones first), these stages never are.
    protected_reserve_seconds: float = 100.0
    watchdog_stall_seconds: float = 120.0
    watchdog_interval_seconds: float = 20.0
    stage_default_timeout_seconds: float = 120.0


class LocalRunner:
    def __init__(
        self, service: OrchestrationService, store: OrchestrationStore, config: RunnerConfig | None = None
    ) -> None:
        self._svc, self._store, self._cfg = service, store, config or RunnerConfig()
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}
        self._resumed: set[uuid.UUID] = set()
        self._watch: asyncio.Task[None] | None = None
        self._recovery: Callable[[], Awaitable[int]] | None = None
        self._finished: Callable[[uuid.UUID, uuid.UUID], Awaitable[object]] | None = None

    # ── starting ─────────────────────────────────────────────────────────────────────────────────────
    async def start(self, run_id: uuid.UUID, *, resume: bool = False) -> None:
        """Begin driving a run in the background. Returns at once; the person's request is answered immediately."""
        if run_id in self._tasks and not self._tasks[run_id].done():
            return
        task = asyncio.create_task(self._drive(run_id, resume), name=f"run-{run_id}")
        self._tasks[run_id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(run_id, None))

    def active(self) -> set[uuid.UUID]:
        return {r for r, t in self._tasks.items() if not t.done()}

    async def wait(self, run_id: uuid.UUID) -> None:
        task = self._tasks.get(run_id)
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)

    # ── one run ──────────────────────────────────────────────────────────────────────────────────────
    async def _drive(self, run_id: uuid.UUID, resume: bool) -> None:
        bind_run(run_id)
        began = time.monotonic()
        self._svc.set_deadline(
            run_id,
            began + self._cfg.hard_deadline_seconds,
            specialist_cutoff=began
            + self._cfg.hard_deadline_seconds
            - min(self._cfg.protected_reserve_seconds, 0.4 * self._cfg.hard_deadline_seconds),
        )
        reason = "complete"
        try:
            with span("run"):
                async with asyncio.timeout(self._cfg.hard_deadline_seconds):
                    reason = await self._execute(run_id)
        except TimeoutError:
            reason = "deadline_reached"
        except asyncio.CancelledError:
            reason = "run_cancelled_by_watchdog"
        except Exception as exc:  # the driver itself must never be the reason a run hangs
            logger.error("runner_error run=%s error=%s", run_id, type(exc).__name__)
            reason = "runner_error"
        finally:
            try:
                await asyncio.shield(self._end(run_id, reason, time.monotonic() - began))
            # broad on purpose: the driver must never hang or die from one failure; logged by type only
            except Exception as exc:
                logger.error("runner_finish_error run=%s error=%s", run_id, type(exc).__name__)

    async def _end(self, run_id: uuid.UUID, reason: str, seconds: float) -> None:
        run = await self._store.get_run(run_id)
        if run is None or run.status not in ("queued", "running"):
            self._svc.set_deadline(run_id, None)
            return
        logger.info("run_end run=%s reason=%s seconds=%.1f", run_id, reason, seconds)
        if reason == "complete":
            await self._svc.finish(run_id)
        else:
            await self._svc.finalize(run_id, reason)
        await self._tell_finished(run_id)

    def set_finished_hook(self, hook: Callable[[uuid.UUID, uuid.UUID], Awaitable[object]]) -> None:
        """`hook(owner, case_id)` is called after a review ends with a summary (complete, or partial with a report). It is a
        courtesy such as a notification: it can never change or fail the run."""
        self._finished = hook

    async def _tell_finished(self, run_id: uuid.UUID) -> None:
        if self._finished is None:
            return
        try:
            run = await self._store.get_run(run_id)
            if run is not None and run.status in ("complete", "partial"):
                await self._finished(run.owner_user_id, run.case_id)
        # broad on purpose: a notification must never fail or delay a finished run; logged by type only
        except Exception as exc:
            logger.warning("run_finished_hook_error run=%s error=%s", run_id, type(exc).__name__)

    async def _execute(self, run_id: uuid.UUID) -> str:
        begin = await self._svc.begin(run_id)
        flags = dict(begin.flags)
        done_ids = set(begin.completed_stages)
        stages = list(begin.stages)
        events = {s.id: asyncio.Event() for s in stages}
        for sid in done_ids:
            events[sid].set()
        outcome: dict[str, str] = {sid: "done" for sid in done_ids}
        stop = asyncio.Event()
        stop_reason = ""

        async def stage_task(s: StageDescriptor) -> None:
            nonlocal stop_reason
            try:
                if s.id in done_ids:
                    return
                for dep in s.depends_on:
                    await events[dep].wait()
                if stop.is_set():
                    outcome[s.id] = "not_started"
                    return
                if s.when and not flags.get(s.when, False):
                    await self._svc.skip_stage(run_id, s.id, "condition_not_met")
                    outcome[s.id] = "skipped"
                    return
                if any(outcome.get(d) not in ("done", "skipped") for d in s.depends_on):
                    # a dependency did not finish (its stage failed or was never started): this stage cannot run
                    outcome[s.id] = "not_started"
                    return
                result = await self._run(run_id, s)
                flags.update(result.flags)
                outcome[s.id] = "done" if result.status in ("ok", "skipped", "unavailable") else result.status
                if result.status in ("failed", "cancelled"):
                    stop.set()
                    stop_reason = result.code or result.status
            except StageError as exc:
                outcome[s.id] = "failed"
                stop.set()
                stop_reason = exc.code
            finally:
                events[s.id].set()

        await asyncio.gather(*(stage_task(s) for s in stages))
        if stop.is_set():
            logger.warning("run_stopped run=%s reason=%s", run_id, stop_reason)
            return stop_reason or "stage_failed"
        return "complete"

    async def _run(self, run_id: uuid.UUID, s: StageDescriptor) -> StageResult:
        """One stage: with its own timeout and its bounded retries (only for a failure the stage calls retryable)."""
        tries = max(1, int(s.retries) + 1)
        result: StageResult | None = None
        for attempt in range(1, tries + 1):
            # Stages are bounded by the hard deadline; the specialist ITEMS are cut earlier (see _attempt), which ends the
            # fan-out normally instead of failing it.
            left = self._svc.time_left_hard(run_id)
            if left is not None and left <= 1:
                break
            timeout = float(s.timeout_seconds or self._cfg.stage_default_timeout_seconds)
            if left is not None:
                timeout = min(timeout, left)
            try:
                with span("stage", stage=s.id, attempt=attempt):
                    async with asyncio.timeout(timeout):
                        result = await self._attempt(run_id, s)
            except TimeoutError:
                result = await self._svc.record_stage_timeout(run_id, s.id)
            if result.status != "failed" or not result.retryable or attempt == tries:
                break
            await asyncio.sleep(min(float(s.backoff_seconds), 2.0))
        if result is None:
            result = await self._svc.record_stage_timeout(run_id, s.id)
        return result

    async def _attempt(self, run_id: uuid.UUID, s: StageDescriptor) -> StageResult:
        result = await self._svc.run_stage(run_id, s.id)
        if s.kind != "fanout" or result.status == "failed":
            return result
        plan = await self._svc.fanout_plan(run_id, s.id)
        gate = asyncio.Semaphore(plan.max_parallel)

        async def item(item_id: str, timeout_s: int) -> None:
            async with gate:
                left = self._svc.time_left(run_id)
                if left is not None and left <= 2:
                    return  # no time to start another specialist: the collect stage records it as not run
                try:
                    async with asyncio.timeout(float(timeout_s) if left is None else min(timeout_s, left)):
                        await self._svc.run_item(run_id, s.id, item_id)
                except TimeoutError:
                    logger.warning("item_timeout run=%s stage=%s item=%s", run_id, s.id, item_id)
                except StageError as exc:
                    logger.warning("item_error run=%s item=%s code=%s", run_id, item_id, exc.code)
                except Exception as exc:  # one specialist can never stop the others
                    logger.warning("item_failed run=%s item=%s error=%s", run_id, item_id, type(exc).__name__)

        await asyncio.gather(*(item(i.id, i.timeout_s) for i in plan.items))
        return result

    # ── the watchdog ─────────────────────────────────────────────────────────────────────────────────
    def set_recovery(self, recover: Callable[[], Awaitable[int]]) -> None:
        """What the watchdog calls now and then to give a fresh review to people whose last one FAILED."""
        self._recovery = recover

    def start_watchdog(self) -> None:
        if self._watch is None:
            self._watch = asyncio.create_task(self._watchdog(), name="run-watchdog")

    async def stop_watchdog(self) -> None:
        if self._watch is not None:
            self._watch.cancel()
            await asyncio.gather(self._watch, return_exceptions=True)
            self._watch = None

    async def _watchdog(self) -> None:
        sweeps = 0
        while True:
            try:
                await self.sweep()
                if self._recovery is not None and sweeps % RECOVERY_EVERY_SWEEPS == 0:
                    started = await self._recovery()
                    if started:
                        logger.warning("watchdog recovered_failed_runs=%d", started)
            # broad on purpose: the driver must never hang or die from one failure; logged by type only
            except Exception as exc:
                logger.error("watchdog_error error=%s", type(exc).__name__)
            sweeps += 1
            await asyncio.sleep(self._cfg.watchdog_interval_seconds)

    async def sweep(self) -> list[tuple[uuid.UUID, str]]:
        """One pass. Returns what it did, for tests and the log. A run with no progress for the stall time that this
        process is NOT driving (a restart, a sleeping free instance) is resumed once; one it is driving, or that was
        already resumed, is stopped and finalised from what is complete."""
        acted: list[tuple[uuid.UUID, str]] = []
        for run_id, idle, age in await self._store.active_runs():
            over = age > self._cfg.hard_deadline_seconds + self._cfg.watchdog_stall_seconds
            if idle < self._cfg.watchdog_stall_seconds and not over:
                continue
            ours = run_id in self.active()
            if not ours and run_id not in self._resumed and not over:
                self._resumed.add(run_id)
                await self._log(run_id, "resumed", idle)
                await self.start(run_id, resume=True)
                acted.append((run_id, "resumed"))
                continue
            task = self._tasks.get(run_id)
            if task is not None and not task.done():
                task.cancel()  # its own `finally` finalises the run
                await asyncio.gather(task, return_exceptions=True)
            run = await self._store.get_run(run_id)
            if run is not None and run.status in ("queued", "running"):
                await self._svc.finalize(run_id, "watchdog_no_progress")
            await self._log(run_id, "finalised", idle)
            acted.append((run_id, "finalised"))
        return acted

    async def _log(self, run_id: uuid.UUID, what: str, idle: float) -> None:
        logger.warning("watchdog run=%s action=%s idle_seconds=%d", run_id, what, int(idle))
        try:
            await self._store.put_artifact(
                run_id,
                "quality_log",
                f"watchdog_{what}",
                "quality_log.v1",
                "ok",
                {
                    "fixes": [
                        {
                            "code": f"watchdog_{what}",
                            "section": "run",
                            "detail": f"no progress for {int(idle)} s",
                        }
                    ]
                },
            )
        # broad on purpose: the driver must never hang or die from one failure; logged by type only
        except Exception:
            logger.warning("watchdog log not stored run=%s", run_id)


class RunnerStarter:
    """The `N8nClient` of the local driver: "start this run" begins it in this process (so the starter needs no change)."""

    def __init__(self, runner: LocalRunner) -> None:
        self._runner = runner

    async def start(self, message: OrchestrationStart) -> None:
        await self._runner.start(uuid.UUID(message.run_id), resume=message.resume)
