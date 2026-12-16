"""The AI gateway: the only way to reach a model.

    invoke(): plan the candidates (task -> ordered provider/model chain, privacy policy) -> de-identify ->
              residual-PII check -> for each candidate: reserve budget -> call (timeout, retries with backoff)
              -> parse + validate against the output schema (bounded re-asks) -> meter (tokens, cost) ->
              usage row + audit + metrics. A failed candidate falls back to the next one in the chain.

Guarantees, each tested with the fake provider (tests/unit/test_ai_gateway.py):

* Nothing identifying leaves: free text is de-identified, and a prompt that still matches an identifier
  pattern is refused (`pii_blocked`) before any provider is called.
* Output is a validated pydantic object or an error. Raw model text is never returned and never logged.
* Provider failures retry only when retryable, with bounded exponential backoff; every call has a timeout.
* Every call (success or failure) leaves a usage record and an audit row with ids and counts only.
* No prompt, response, document text or exception message is logged. Logs carry codes, ids and numbers.
"""

import asyncio
import hashlib
import json
import logging
import random
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from app.ai import reasoning
from app.ai.budget import BudgetGuard, estimate_input_tokens
from app.ai.provider import Provider
from app.ai.ratelimit import RequestLimiter
from app.ai.registry import Candidate, ModelRegistry, ModelSpec
from app.ai.types import (
    AIConfigError,
    CallContext,
    ChatMessage,
    GatewayError,
    ImagePart,
    ModelRequest,
    ModelResponse,
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    Usage,
)
from app.ai.usage import AIMetrics, LedgerWriteError, RunBudget, UsageRecord, UsageSink
from app.audit.writer import AuditAction, AuditRecorder
from app.core.request_id import get_request_id
from app.core.tracing import span
from app.safety.deidentify import deidentify, find_residual

logger = logging.getLogger("advisorai.ai")

MAX_BACKOFF_S = 30.0
# What one image costs the input budget, as a worst-case token estimate (a model bills an image by its size).
IMAGE_TOKEN_ESTIMATE = 1600


def prompt_cache_key(run_id: str | None) -> str | None:
    """An opaque per-run key for the provider's prompt cache (one run's specialists share a long prefix)."""
    return None if not run_id else "pc_" + hashlib.sha256(run_id.encode()).hexdigest()[:32]


@dataclass(frozen=True, slots=True)
class PromptSegment:
    """One part of the user turn. `template` text is developer-authored (trusted, but still checked for
    residual identifiers). `free_text` is anything a person typed or a document contained: always scrubbed."""

    text: str
    kind: Literal["template", "free_text"] = "free_text"


@dataclass(slots=True)
class GatewayRequest[T: BaseModel]:
    schema: type[T]
    system: str
    segments: Sequence[PromptSegment]
    tier: int = 1
    max_output_tokens: int = 1024
    # Task class ("extraction", "specialist", "verification", "review", "report", ...). The model registry may
    # map it to an ordered chain of providers/models (fallback); without one it is the (provider, tier) route.
    task: str = "default"
    # Per-call spend ceiling in micro-USD (from the agent's registry entry). 0 = none beyond the budgets.
    max_call_cost_micro_usd: int = 0
    context: CallContext = field(default_factory=CallContext)
    # Exact strings the system already knows are identity (the person's name, email, phone).
    known_identifiers: tuple[str, ...] = ()
    # Images for a multimodal call. Pixels cannot be scrubbed, so: synthetic data only (see `_plan`).
    images: tuple[ImagePart, ...] = ()
    # The JSON Schema shown to the provider, when it should describe more than `schema` does (for example the
    # real shape of a nested dict field). The answer is still validated against `schema`, never against this.
    wire_schema: Mapping[str, Any] | None = None
    # Lowest-variance sampling where the provider allows it (see ModelRequest). None = provider default.
    temperature: float | None = None
    seed: int | None = None


@dataclass(frozen=True, slots=True)
class GatewayResult[T: BaseModel]:
    output: T
    usage: Usage
    cost_micro_usd: int | None
    model: str
    provider: str
    attempts: int
    latency_ms: int
    redactions: dict[str, int]
    request_id: str | None


@dataclass(slots=True)
class _Held:
    """The budget reservation of the candidate being tried (released by `invoke` after the ledger write)."""

    token: str | None = None


@dataclass(frozen=True, slots=True)
class GatewayConfig:
    request_timeout_s: float = 60.0
    max_attempts: int = 3  # provider calls per invoke() for retryable failures
    schema_retries: int = 1  # extra provider calls when the output fails validation
    backoff_base_s: float = 1.0
    # Random spread on each retry wait (0.25 = up to 25 % longer), so calls that failed together do not all
    # retry together and hit the provider's limit again. 0 = exact waits (default; tests rely on it).
    backoff_jitter: float = 0.0
    run_budget_micro_usd: int = 0  # 0 = no cap
    # `synthetic_only` (the prototype) or `real_data`. Real data is structurally stricter: see `_plan`.
    data_mode: str = "synthetic_only"
    # The deployment opted in to a synthetic-test-only provider (Gemini). Off by default.
    synthetic_test_opt_in: bool = False
    # Provider request limiter (0 = off): requests per minute across this process, and requests in flight.
    requests_per_minute: int = 0
    max_concurrent_requests: int = 0
    # The deployment's configured reasoning effort. Critical clinical tasks are raised to at least their floor
    # (app/ai/reasoning.py) whatever this says; simple tasks keep it.
    reasoning_effort: str | None = None
    # Owner-lowered effort for two call groups only, e.g. (("specialist", "low"),); see reasoning.py.
    lowered_effort: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.data_mode not in ("synthetic_only", "real_data"):
            raise AIConfigError("unknown_data_mode")


# Failures worth trying the next candidate for: the provider could not answer, or its answer was unusable.
# Never for a privacy block, a budget stop or a refusal (a refusal must not be shopped around).
FALLBACK_CODES = frozenset({"retries_exhausted", "schema_validation_failed", "provider_unavailable"})


class AIGateway:
    def __init__(
        self,
        provider: Provider | Mapping[str, Provider],
        registry: ModelRegistry,
        *,
        default_provider: str | None = None,
        config: GatewayConfig | None = None,
        sink: UsageSink | None = None,
        audit: AuditRecorder | None = None,
        metrics: AIMetrics | None = None,
        guard: BudgetGuard | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        limiter: RequestLimiter | None = None,
    ) -> None:
        if isinstance(provider, Mapping):
            self._providers: dict[str, Provider] = dict(provider)
            if default_provider is None:
                default_provider = next(iter(self._providers))
        else:
            self._providers = {provider.name: provider}
            default_provider = default_provider or provider.name
        self._default_provider = default_provider
        self._registry = registry
        self._config = config or GatewayConfig()
        self._configured_effort = self._config.reasoning_effort
        self._sink = sink
        self._audit = audit
        self.metrics = metrics or AIMetrics()
        self._budget = RunBudget(self._config.run_budget_micro_usd)
        self._guard = guard
        self._sleep = sleep
        self._limiter = limiter or RequestLimiter(
            self._config.requests_per_minute, self._config.max_concurrent_requests
        )

    @property
    def provider_name(self) -> str:
        return self._default_provider

    def task_is_configured(self, task: str) -> bool:
        return self._registry.has_chain(task)

    def model_id_for(self, task: str, tier: int = 1) -> str | None:
        """The first model the registry would use for `task`, or None when none is configured."""
        found = self._registry.candidates(task, self._default_provider, tier)
        return found[0].spec.id if found else None

    def _plan(self, request: GatewayRequest[Any]) -> list[Candidate]:
        """Candidates for this call, after the registry, provider availability and the privacy policy."""
        if request.images and self._config.data_mode != "synthetic_only":
            # An image can carry a name or a record number in its pixels, and pixels cannot be de-identified:
            # an image is only ever sent while the deployment is synthetic-only.
            raise GatewayError("images_need_synthetic_data")
        candidates = self._registry.candidates(request.task, self._default_provider, request.tier)
        available = [c for c in candidates if c.provider in self._providers]
        if request.images:
            available = [
                c for c in available if getattr(self._providers[c.provider], "supports_images", False)
            ]
        if not available:
            raise GatewayError("model_not_configured")
        allowed = [
            c
            for c in available
            if self._registry.provider_policy(c.provider).permitted_in(
                self._config.data_mode, self._config.synthetic_test_opt_in
            )
            # Real data: only a provider whose retention status the project HOLDS as verified. The offline
            # fake (`not_applicable`) passes `require_verified` for synthetic work but never qualifies here.
            and (
                self._config.data_mode != "real_data"
                or self._registry.provider_policy(c.provider).strictly_verified
            )
        ]
        if not allowed:
            self.metrics.incr("privacy_policy_blocked")
            raise GatewayError("privacy_policy_blocked")
        return allowed

    async def invoke[T: BaseModel](self, request: GatewayRequest[T]) -> GatewayResult[T]:
        with span("model.call", task=request.task, tier=request.tier, stage=request.context.node_id or ""):
            return await self._invoke(request)

    async def _invoke[T: BaseModel](self, request: GatewayRequest[T]) -> GatewayResult[T]:
        ctx = request.context
        ctx.request_id = ctx.request_id or get_request_id()
        started = time.monotonic()
        usage_total = Usage()
        attempts_total = 0
        call_id = uuid.uuid4().hex  # one id per invoke: ledger entry keys are `<call_id>:<candidate index>`
        try:
            chain = self._plan(request)
        except GatewayError as exc:
            self.metrics.incr(f"failed.{exc.code}")
            await self._finish(request, None, self._default_provider, Usage(), 0, started, exc.code)
            raise
        try:
            if self._budget.exceeded(ctx.run_id):
                raise GatewayError("budget_exceeded")
            messages, redactions = self._prepare(request)
        except GatewayError as exc:
            self.metrics.incr(f"failed.{exc.code}")
            await self._finish(request, chain[0].spec, chain[0].provider, Usage(), 0, started, exc.code)
            raise

        last_error: GatewayError | None = None
        for index, candidate in enumerate(chain):
            spec, provider = candidate.spec, candidate.provider
            attempt_started = time.monotonic()
            held = _Held()
            entry_key = f"{call_id}:{index}"
            try:
                try:
                    output, used, attempts = await self._attempt(request, candidate, messages, held)
                except _CandidateError as failed:
                    usage_total = usage_total + failed.usage
                    attempts_total += failed.attempts
                    self.metrics.incr(f"failed.{failed.error.code}")
                    await self._finish(
                        request,
                        spec,
                        provider,
                        failed.usage,
                        failed.attempts,
                        attempt_started,
                        failed.error.code,
                        entry_key,
                        failed.unbilled_estimate,
                        failed.error.cause,
                    )
                    last_error = failed.error
                    if failed.error.code in FALLBACK_CODES and index < len(chain) - 1:
                        self.metrics.incr("fallbacks")
                        continue
                    raise failed.error from None
                usage_total = usage_total + used
                attempts_total += attempts
                await self._finish(
                    request, spec, provider, used, attempts, attempt_started, "success", entry_key
                )
            except LedgerWriteError:
                # The call happened (and cost something) but its cost is not durably recorded. It is NOT
                # a success, its output is discarded, its reservation is HELD (still counted, never
                # released) and new reservations pause: unrecorded cost never becomes an under-spent budget.
                self.metrics.incr("ledger_write_failed")
                if held.token is not None and self._guard is not None:
                    token, held.token = held.token, None
                    await self._guard.hold(token)
                raise GatewayError("ledger_unavailable") from None
            finally:
                # Released only AFTER the usage row is written, so the call's cost is never uncounted for a
                # moment (reservation gone, ledger row not yet there). A crash here is covered by the ttl.
                await self._release(held)
            self.metrics.incr("calls_ok")
            return GatewayResult(
                output=output,
                usage=usage_total,
                cost_micro_usd=spec.cost_micro_usd(used),  # the successful candidate's own cost
                model=spec.id,
                provider=spec.provider,
                attempts=attempts_total,
                latency_ms=int((time.monotonic() - started) * 1000),
                redactions=redactions,
                request_id=ctx.request_id,
            )
        assert last_error is not None  # the chain is never empty
        raise last_error

    async def _release(self, held: "_Held") -> None:
        if held.token is not None and self._guard is not None:
            token, held.token = held.token, None
            await self._guard.release(token)

    async def _attempt[T: BaseModel](
        self,
        request: GatewayRequest[T],
        candidate: Candidate,
        messages: tuple[ChatMessage, ...],
        held: "_Held",
    ) -> tuple[T, Usage, int]:
        """One candidate: reserve budget, call with retries, validate (bounded re-asks). Raises
        `_CandidateError` carrying the usage already spent so a failed attempt is still metered."""
        spec = candidate.spec
        ctx = request.context
        usage = Usage()
        attempts = 0
        effort = reasoning.effective_effort(
            request.task, request.context.purpose, self._configured_effort, dict(self._config.lowered_effort)
        )
        max_output = reasoning.output_budget(request.max_output_tokens, effort, spec.max_output_tokens)
        model_request = ModelRequest(
            model=spec.id,
            messages=messages,
            response_schema=request.wire_schema or request.schema.model_json_schema(),
            schema_name=request.schema.__name__,
            max_output_tokens=max_output,
            timeout_s=self._config.request_timeout_s,
            images=request.images,
            reasoning_effort=effort,
            cache_key=prompt_cache_key(request.context.run_id),
            temperature=request.temperature,
            seed=request.seed,
        )
        estimate_for_ambiguous: int | None = None
        try:
            estimate = spec.worst_case_cost_micro_usd(
                Usage(
                    estimate_input_tokens("".join(m.content for m in messages))
                    + IMAGE_TOKEN_ESTIMATE * len(request.images),
                    max_output,
                )
            )
            estimate_for_ambiguous = estimate
            if (
                request.max_call_cost_micro_usd
                and estimate is not None
                and estimate > request.max_call_cost_micro_usd
            ):
                raise GatewayError("call_cost_cap_exceeded")
            if self._guard is not None:
                # Worst case for this candidate: every allowed paid re-ask (schema retries) is a paid call.
                worst = None if estimate is None else estimate * (self._config.schema_retries + 1)
                held.token = await self._guard.reserve(worst)
            provider = self._providers[candidate.provider]
            output: T | None = None
            schema_failures = 0
            while output is None:
                response, used_attempts = await self._call_with_retries(provider, model_request)
                attempts += used_attempts
                usage = usage + response.usage
                self._budget.charge(ctx.run_id, spec.cost_micro_usd(response.usage))
                if response.finish_reason == "refusal":
                    # A refusal is final: no re-ask (another paid call) and never shopped around.
                    raise GatewayError("provider_refused")
                output = self._parse(request.schema, response)
                if output is None:
                    schema_failures += 1
                    self.metrics.incr("schema_failures")
                    # Why it failed, without any content: a truncated answer (finish=length: the output budget
                    # was spent, often on reasoning) differs from an answer that does not match the schema.
                    logger.warning(
                        "model answer rejected task=%s purpose=%s model=%s effort=%s finish=%s "
                        "output_tokens=%d budget=%d attempt=%d",
                        request.task,
                        ctx.purpose,
                        spec.id,
                        effort,
                        response.finish_reason,
                        response.usage.output_tokens,
                        max_output,
                        schema_failures,
                    )
                    if schema_failures > self._config.schema_retries:
                        raise GatewayError("schema_validation_failed")
                    if self._budget.exceeded(ctx.run_id):
                        raise GatewayError("budget_exceeded")
        except GatewayError as exc:
            unknown = estimate_for_ambiguous if exc.ambiguous else None
            raise _CandidateError(exc, usage, attempts, unknown) from None
        return output, usage, attempts

    # ── steps ──────────────────────────────────────────────────────────────────────────────────
    def _prepare(self, request: GatewayRequest[Any]) -> tuple[tuple[ChatMessage, ...], dict[str, int]]:
        redactions: dict[str, int] = {}
        parts: list[str] = []
        for segment in request.segments:
            if segment.kind == "free_text":
                result = deidentify(segment.text, known_identifiers=request.known_identifiers)
                for category, n in result.counts.items():
                    redactions[category] = redactions.get(category, 0) + n
                parts.append(result.text)
            else:
                parts.append(segment.text)
        user = "\n\n".join(parts)
        residual = find_residual(request.system + "\n" + user)
        if residual:
            # Categories only: the identifying text itself is never logged or stored.
            logger.warning("prompt blocked by the PII boundary (%s)", ",".join(residual))
            self.metrics.incr("pii_blocked")
            raise GatewayError("pii_blocked")
        if redactions:
            self.metrics.incr("redactions", sum(redactions.values()))
        return (ChatMessage("system", request.system), ChatMessage("user", user)), redactions

    async def _call_with_retries(
        self, provider: Provider, model_request: ModelRequest
    ) -> tuple[ModelResponse, int]:
        last: ProviderError | None = None
        for attempt in range(1, self._config.max_attempts + 1):
            try:
                async with self._limiter.slot(), asyncio.timeout(model_request.timeout_s):
                    response = await provider.complete(model_request)
                self.metrics.incr("provider_calls")
                return response, attempt
            except TimeoutError:
                last = ProviderTimeoutError()
            except ProviderError as exc:
                last = exc
                if isinstance(exc, ProviderRateLimitedError):
                    # Everyone waits out the provider's own hint instead of retrying into the same limit.
                    self._limiter.cool_down(self._delay(attempt, exc))
            self.metrics.incr("provider_errors")
            if last.ambiguous:
                # Sent, outcome unknown: it may have been billed. Never retried (that could pay twice).
                self.metrics.incr("provider_ambiguous")
                raise GatewayError(last.code, ambiguous=True)
            if not last.retryable:
                raise GatewayError(last.code)
            if attempt < self._config.max_attempts:
                self.metrics.incr("retries")
                await self._sleep(self._delay(attempt, last))
        raise GatewayError("retries_exhausted", retryable=True, cause=last.code if last else None)

    def _delay(self, attempt: int, error: ProviderError) -> float:
        if isinstance(error, ProviderRateLimitedError) and error.retry_after_s is not None:
            base = error.retry_after_s
        else:
            base = float(self._config.backoff_base_s * 2 ** (attempt - 1))
        # Jitter only ever ADDS time, so the provider's own "wait this long" is never shortened.
        spread = base * self._config.backoff_jitter * random.random() if self._config.backoff_jitter else 0.0
        return min(base + spread, MAX_BACKOFF_S)

    @staticmethod
    def _parse[T: BaseModel](schema: type[T], response: ModelResponse) -> T | None:
        if response.finish_reason == "length":
            return None  # truncated output is never trusted, even if it happens to parse
        try:
            return schema.model_validate(json.loads(response.text))
        except (ValueError, ValidationError):
            return None

    async def _finish(
        self,
        request: GatewayRequest[Any],
        spec: ModelSpec | None,
        provider: str,
        usage: Usage,
        attempts: int,
        started: float,
        outcome: str,
        entry_key: str | None = None,
        unbilled_estimate: int | None = None,
        cause: str | None = None,
    ) -> int:
        latency_ms = int((time.monotonic() - started) * 1000)
        ctx = request.context
        model = spec.id if spec else "unresolved"
        cost = spec.cost_micro_usd(usage) if spec else None
        if unbilled_estimate is not None:
            # An ambiguous call: its real cost is unknown, so the worst-case estimate IS its recorded cost
            # (the row's outcome says so). It can only over-count, never under-count.
            cost = (cost or 0) + unbilled_estimate
            outcome = f"ambiguous_{outcome}"[:64]
            self._budget.charge(ctx.run_id, unbilled_estimate)
        self.metrics.incr("input_tokens", usage.input_tokens)
        self.metrics.incr("output_tokens", usage.output_tokens)
        if cost:
            self.metrics.incr("cost_micro_usd", cost)
        logger.info(
            "ai call %s model=%s tier=%d attempts=%d in=%d out=%d ms=%d cost_micro_usd=%s schema=%s stage=%s "
            "request=%s run=%s node=%s",
            f"{outcome}:{cause}" if cause else outcome,  # the ledger row keeps the bare outcome
            model,
            request.tier,
            attempts,
            usage.input_tokens,
            usage.output_tokens,
            latency_ms,
            "unknown" if cost is None else cost,
            "pass" if outcome == "success" else ("fail" if "schema" in outcome else "n/a"),
            ctx.purpose or request.task,
            ctx.request_id,
            ctx.run_id,
            ctx.node_id,
        )
        if spec is not None and self._sink is not None:
            try:
                await self._sink.record(
                    UsageRecord(
                        purpose=ctx.purpose,
                        provider=provider,
                        model=model,
                        tier=request.tier,
                        input_tokens=usage.input_tokens,
                        output_tokens=usage.output_tokens,
                        cost_micro_usd=cost,
                        latency_ms=latency_ms,
                        attempts=max(attempts, 1),
                        outcome=outcome,
                        request_id=ctx.request_id,
                        run_id=ctx.run_id,
                        case_id=ctx.case_id,
                        owner_user_id=ctx.owner_user_id,
                        node_id=ctx.node_id,
                        entry_key=entry_key,
                    )
                )
            except LedgerWriteError:
                if usage.input_tokens or usage.output_tokens or outcome == "success" or unbilled_estimate:
                    raise  # a call that cost something must be on the ledger
                logger.error("zero-cost usage row not written (request %s)", ctx.request_id)
        if self._audit is not None and ctx.owner_user_id is not None:
            await self._audit.record_completed(
                AuditAction.AI_CALL,
                actor=uuid.UUID(ctx.owner_user_id),
                target_type="workflow_run" if ctx.run_id else "case",
                target_id=ctx.run_id or ctx.case_id,
                metadata={
                    "result": "ok" if outcome == "success" else outcome,
                    "model": model,
                    "provider": provider,
                    "tier": request.tier,
                    "count": max(attempts, 1),
                    **({"step": ctx.node_id} if ctx.node_id else {}),
                },
            )
        return latency_ms


class _CandidateError(Exception):
    """Internal: one candidate failed. Carries the error and what it already cost."""

    def __init__(
        self, error: GatewayError, usage: Usage, attempts: int, unbilled_estimate: int | None = None
    ) -> None:
        super().__init__(error.code)
        self.error, self.usage, self.attempts = error, usage, attempts
        # AMBIGUOUS failure only: worst-case cost of the call whose outcome is unknown (recorded as its cost).
        self.unbilled_estimate = unbilled_estimate
