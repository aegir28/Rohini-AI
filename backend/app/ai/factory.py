"""Build the gateway from settings: where a provider is chosen and where the key is read."""

import logging

from app.ai.budget import (
    BudgetGuard,
    DailyCappedGuard,
    DailySpendReader,
    LedgerBudgetGuard,
    ReservationStore,
    SpendReader,
    inr_to_micro_usd,
)
from app.ai.gateway import AIGateway, GatewayConfig
from app.ai.privacy_gate import GateInputs, require_open, require_permitted_provider
from app.ai.provider import Provider
from app.ai.providers.fake import FakeProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.reasoning import PURPOSE_FLOOR, TASK_FLOOR
from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError
from app.ai.usage import UsageSink
from app.audit.writer import AuditRecorder
from app.core.config import Settings

logger = logging.getLogger("advisorai.ai")

_MICROS = 1_000_000


def build_provider(settings: Settings) -> Provider:
    if settings.ai_provider == "fake":
        return FakeProvider()
    if settings.ai_provider == "gemini":
        if settings.gemini_api_key is None or settings.gemini_model is None:
            # Reached only if validation was bypassed; Settings refuses this combination.
            raise AIConfigError("gemini_key_or_model_missing")
        return GeminiProvider(
            settings.gemini_api_key,
            base_url=settings.gemini_base_url,
            expected_model=settings.gemini_model,
        )
    if settings.openai_api_key is None:
        # Reached only if validation was bypassed; Settings refuses this combination.
        raise AIConfigError("openai_api_key_missing")
    openai_class = OpenAIChatProvider if settings.openai_api == "chat" else OpenAIProvider
    return openai_class(
        settings.openai_api_key,
        base_url=settings.openai_base_url,
        reasoning_effort=settings.ai_reasoning_effort,
    )


def build_gateway(
    settings: Settings,
    *,
    provider: Provider | None = None,
    sink: UsageSink | None = None,
    audit: AuditRecorder | None = None,
    spend_reader: SpendReader | None = None,
    reservation_store: ReservationStore | None = None,
    daily_reader: DailySpendReader | None = None,
) -> AIGateway:
    registry = ModelRegistry.from_file(settings.ai_models_file).with_role_models(
        {
            "FINAL": settings.llm_model_final,
            "EXTRACT": settings.llm_model_extract,
            "VISION": settings.llm_model_vision,
            "SPECIALIST": settings.llm_model_specialist,
            "ROUTER": settings.llm_model_router,
            "CHALLENGER": settings.llm_model_challenger,
        },
        settings.ai_provider,
    )
    # Belt to Settings' braces: a gateway for real data is never built unless the privacy gate is open.
    require_open(
        GateInputs(
            data_mode=settings.data_mode,
            provider=settings.ai_provider,
            total_budget_inr_positive=settings.ai_total_budget_inr > 0,
            system_database_configured=settings.system_database_url is not None,
        ),
        registry,
    )
    # No provider is ever built unless the project HOLDS its verification (the offline fake needs none).
    synthetic_opt_in = settings.synthetic_opt_in
    require_permitted_provider(
        settings.ai_provider, registry, data_mode=settings.data_mode, synthetic_opt_in=synthetic_opt_in
    )
    provider = provider or build_provider(settings)
    logger.info(
        "reasoning effort: main=%s api=%s interim_reconciliation=%s critical_floor=%s",
        settings.ai_reasoning_effort,
        settings.openai_api,
        PURPOSE_FLOOR["review.interim_assessment"],
        TASK_FLOOR["specialist"],
    )
    guard: BudgetGuard | None = None
    if settings.ai_total_budget_inr > 0 and (spend_reader is not None or reservation_store is not None):
        # With a reservation store (Postgres) the reservation is atomic across every backend process; the
        # reader-only form keeps reservations in this process (tests and the offline demo).
        guard = LedgerBudgetGuard(
            inr_to_micro_usd(settings.ai_total_budget_inr, settings.ai_inr_per_usd),
            spend_reader,
            store=reservation_store,
            reserve_fraction=settings.ai_budget_reserve_fraction,
            reservation_ttl_seconds=settings.ai_budget_reservation_ttl_seconds,
        )
        if settings.ai_daily_budget_inr > 0 and daily_reader is not None:
            guard = DailyCappedGuard(
                guard, daily_reader, inr_to_micro_usd(settings.ai_daily_budget_inr, settings.ai_inr_per_usd)
            )
    elif settings.ai_provider != "fake":
        # Settings already demands the ledger for a live provider; this is the belt to that braces.
        raise AIConfigError("budget_guard_unavailable")
    return AIGateway(
        provider,
        registry,
        guard=guard,
        config=GatewayConfig(
            request_timeout_s=settings.ai_request_timeout_seconds,
            max_attempts=settings.ai_max_attempts,
            backoff_jitter=0.25,
            schema_retries=settings.ai_schema_retries,
            requests_per_minute=settings.ai_provider_requests_per_minute,
            max_concurrent_requests=settings.ai_max_concurrent_requests,
            run_budget_micro_usd=int(settings.ai_run_budget_usd * _MICROS),
            data_mode=settings.data_mode,
            synthetic_test_opt_in=synthetic_opt_in,
            reasoning_effort=settings.ai_reasoning_effort,
            lowered_effort=(
                ("specialist", settings.ai_reasoning_effort_specialist),
                ("translate", settings.ai_reasoning_effort_translate),
                ("extract", settings.ai_reasoning_effort_extract),
                ("comparison", settings.ai_reasoning_effort_comparison),
            ),
        ),
        sink=sink,
        audit=audit,
    )
