"""FastAPI application factory.

Middleware order, outermost first:

    RequestIdMiddleware  ->  CORSMiddleware  ->  ErrorBoundaryMiddleware  ->  routes

* the request ID wraps everything, so every response (including CORS preflights) carries it;
* CORS wraps the error boundary, so a 500 envelope still gets CORS headers and the browser can read it.

Starlette runs the middleware added LAST first, hence the reversed `add_middleware` calls below.

Services (database, JWT verifier, audit writer, storage) are built from settings and kept on
`app.state`. Anything not configured is simply absent and the routes that need it answer
`503 SERVICE_UNAVAILABLE`, so the app still starts in a bare environment (and in unit tests).
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.ai.budget import inr_to_micro_usd
from app.ai.factory import build_gateway
from app.ai.usage import (
    PostgresDailySpendReader,
    PostgresReservationStore,
    PostgresSpendReader,
    PostgresUsageSink,
)
from app.api.internal_orchestrator import router as internal_orchestrator
from app.api.router import api_v1
from app.audit.writer import AuditWriter
from app.auth.admin import SupabaseAuthAdmin
from app.auth.jwks import JwksKeyProvider, KeyProvider
from app.auth.verifier import JwtVerifier
from app.billing.service import BillingService
from app.chat.service import ChatService
from app.core.alerts import Alerts, NoAlerts, WebhookAlerts
from app.core.config import API_PREFIX, Settings, get_settings
from app.core.errors import ErrorBoundaryMiddleware, register_exception_handlers
from app.core.logging import configure_logging
from app.core.monitoring import init_error_tracker
from app.core.ratelimit import RateLimitMiddleware
from app.core.request_id import REQUEST_ID_HEADER, RequestIdMiddleware
from app.core.security import BodyLimitMiddleware, SecurityHeadersMiddleware
from app.credits.google_play import GooglePlayApi
from app.credits.ledger import CreditLedger
from app.credits.razorpay import RazorpayOrders
from app.credits.service import CreditService
from app.db.database import Database, create_engine
from app.metrics.admin import PostgresMetricsReader
from app.openapi import DESCRIPTION, install_openapi
from app.reminders.dispatcher import ReminderDispatcher
from app.reminders.providers import LogProvider, ReminderProvider, SmsProvider
from app.reminders.webhook import ReminderWebhook, webhook_router
from app.schemas import ErrorEnvelope
from app.services.account import AccountService
from app.services.appointment_reminders import AppointmentReminders
from app.services.appointments import AppointmentService
from app.services.case_share import CaseShareService
from app.services.cases import CaseService
from app.services.clinic import ClinicService
from app.services.documents import DocumentService
from app.services.partners import PartnerService
from app.services.people import PeopleService
from app.services.upload_sweeper import UploadSweeper
from app.services.visit import VisitService
from app.services.visit_sweep import VisitSweep
from app.services.workflows import WorkflowService
from app.storage.gateway import StorageGateway, SupabaseStorageGateway
from app.storage.service import DocumentUrlService
from app.workflow.definitions import DefinitionRegistry
from app.workflow.engine import Engine, NodeRegistry
from app.workflow.nodes import register_nodes
from app.workflow.repository import WorkflowRepository
from app.workflow.worker import Worker


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    key_provider: KeyProvider | None = None,
    storage: StorageGateway | None = None,
) -> FastAPI:
    """Build the app. The keyword arguments let tests (and later phases) inject services."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    init_error_tracker(
        settings.error_tracker_dsn.get_secret_value() if settings.error_tracker_dsn else None,
        release=settings.version,
        environment=settings.environment,
    )

    http = httpx.AsyncClient()
    alerts: Alerts = (
        WebhookAlerts(settings.alert_webhook_url, http) if settings.alert_webhook_url else NoAlerts()
    )
    owns_database = database is None and settings.database_url is not None
    if database is None and settings.database_url is not None:
        # Two logins, two pools: the user path (app_backend) and the system path (app_system).
        database = Database(
            create_engine(settings.database_url),
            create_engine(settings.system_database_url) if settings.system_database_url is not None else None,
        )

    if key_provider is None and settings.supabase_jwks_url is not None:
        key_provider = JwksKeyProvider(settings.supabase_jwks_url, http)
    verifier = (
        JwtVerifier(key_provider, settings.supabase_jwt_issuer)
        if key_provider is not None and settings.supabase_jwt_issuer is not None
        else None
    )

    if (
        storage is None
        and settings.supabase_url is not None
        and settings.supabase_service_role_key is not None
    ):
        storage = SupabaseStorageGateway(settings, http)
    audit = AuditWriter(database, settings.audit_ip_hmac_secret) if database is not None else None
    document_urls = (
        DocumentUrlService(database, audit, storage)
        if database is not None and audit is not None and storage is not None
        else None
    )

    people = PeopleService(database, settings.max_family_members) if database is not None else None
    cases = CaseService(database, audit, storage) if database is not None and audit is not None else None
    auth_admin = (
        SupabaseAuthAdmin(settings, http)
        if settings.supabase_url is not None and settings.supabase_service_role_key is not None
        else None
    )
    accounts = (
        AccountService(database, audit, storage, auth_admin)
        if database is not None and audit is not None
        else None
    )
    from app.push.fcm import FcmGateway
    from app.push.service import PushService

    push = (
        PushService(
            database,
            FcmGateway(settings.fcm_service_account_json, http)
            if settings.push_enabled and settings.fcm_service_account_json is not None
            else None,
        )
        if database is not None
        else None
    )
    documents = (
        DocumentService(database, audit, storage, settings)
        if database is not None and audit is not None and storage is not None
        else None
    )
    case_share = (
        CaseShareService(database, audit, facts_enabled=settings.confirmed_case_file_enabled)
        if database is not None
        else None
    )
    partners = PartnerService(database) if database is not None else None
    clinic = ClinicService(database) if database is not None else None
    billing = (
        BillingService(
            database,
            audit,
            enabled=settings.clinic_billing_enabled,
            package_name=settings.google_play_package_name,
            product_id=settings.clinic_play_product_id,
            rtdn_token=settings.clinic_play_rtdn_token,
            alerts=alerts,
            play=(
                GooglePlayApi(settings.google_play_package_name, settings.google_play_service_account_json)
                if settings.google_play_service_account_json
                else None
            ),
        )
        if database is not None
        else None
    )
    appointments = AppointmentService(database, push) if database is not None else None
    visit = (
        VisitService(database, push, details_retention_days=settings.visit_details_retention_days)
        if database is not None
        else None
    )

    definitions = DefinitionRegistry.from_directory(settings.workflows_dir)
    ai_gateway = build_gateway(
        settings,
        sink=PostgresUsageSink(database) if database is not None else None,
        audit=audit,
        spend_reader=PostgresSpendReader(database) if database is not None else None,
        daily_reader=(
            PostgresDailySpendReader(database)
            if database is not None and settings.system_database_url is not None
            else None
        ),
        # With the system database configured the reservation is atomic across every backend process.
        reservation_store=(
            PostgresReservationStore(database)
            if database is not None and settings.system_database_url is not None
            else None
        ),
    )
    chat = (
        ChatService(
            database,
            ai_gateway,
            limit=settings.chat_messages_per_case,
            timeout_s=float(settings.chat_timeout_seconds),
        )
        if database is not None
        else None
    )
    credit_ledger = CreditLedger(database) if database is not None else None
    credits = (
        CreditService(
            credit_ledger,
            payments_enabled=settings.payments_enabled,
            key_id=settings.razorpay_key_id,
            key_secret=settings.razorpay_key_secret,
            webhook_secret=settings.razorpay_webhook_secret,
            orders=(
                RazorpayOrders(settings.razorpay_key_id, settings.razorpay_key_secret)
                if settings.razorpay_key_id and settings.razorpay_key_secret
                else None
            ),
            google=(
                GooglePlayApi(settings.google_play_package_name, settings.google_play_service_account_json)
                if settings.google_play_service_account_json
                else None
            ),
            google_enabled=settings.google_billing_enabled,
            google_package=settings.google_play_package_name,
            google_voided_token=settings.google_play_voided_check_token,
            alerts=alerts,
        )
        if credit_ledger is not None
        else None
    )
    node_registry = NodeRegistry()
    register_nodes(node_registry, ai_gateway)  # empty until clinical nodes are added (app/workflow/nodes.py)
    workflow_repo = WorkflowRepository(database) if database is not None else None
    workflows = (
        WorkflowService(database, workflow_repo, definitions)
        if database is not None and workflow_repo is not None
        else None
    )
    worker = (
        Worker(
            workflow_repo,
            Engine(workflow_repo, definitions, node_registry, audit=audit),
            lease_seconds=settings.worker_lease_seconds,
            poll_interval=settings.worker_poll_interval_seconds,
        )
        if settings.worker_enabled and workflow_repo is not None
        else None
    )

    orchestration, analysis_starter = None, None
    reference_kwargs: dict[str, Any] = {}
    reference_sync: Callable[[], Awaitable[int]] | None = None
    if settings.evidence_retrieval == "pgvector" and database is not None:
        from app.evidence.embedding import HashingEmbedder
        from app.evidence.library import load_library
        from app.evidence.vector import PgVectorRetriever, sync_library

        embedder, library, db = HashingEmbedder(), load_library(packs=True), database
        reference_kwargs = {
            "reference_retriever": PgVectorRetriever(db, embedder),
            "embedder": embedder,
            "library_version": library.library_version,
        }

        async def reference_sync() -> int:
            return await sync_library(db, embedder, library)

    runner: Any = None
    local = settings.orchestrator == "local"
    if database is not None and (local or (settings.n8n_enabled and settings.n8n_hmac_secret is not None)):
        from app.agents.registry import SpecialtyRegistry
        from app.orchestration.n8n_client import HttpN8nClient
        from app.orchestration.policy import OrchestrationPolicy, with_overrides
        from app.orchestration.runner import LocalRunner, RunnerConfig, RunnerStarter
        from app.orchestration.service import OrchestrationService
        from app.orchestration.starter import AnalysisStarter
        from app.orchestration.store import PostgresOrchestrationStore
        from app.orchestration.workflows import WorkflowRegistry
        from app.router.signals import SignalExtractor

        charging = credit_ledger if settings.credits_enabled else None
        user_cap = int(
            inr_to_micro_usd(settings.ai_daily_budget_inr, settings.ai_inr_per_usd)
            * settings.ai_per_user_daily_share
        )
        workflow_defs = WorkflowRegistry.from_file()
        store = PostgresOrchestrationStore(
            database,
            charging.refund_run if charging else None,
            progress_weights=workflow_defs.progress_weights(),
        )
        registry = SpecialtyRegistry.from_file()
        orchestration = OrchestrationService(
            store,
            ai_gateway,
            registry,
            with_overrides(
                OrchestrationPolicy.from_file(),
                item_timeout=settings.specialist_item_timeout_seconds,
                stage_budget=settings.specialist_stage_budget_seconds,
                interim_review=settings.interim_review_budget_seconds,
                report_simplify=settings.report_simplify_budget_seconds,
            ),
            SignalExtractor.from_file(),
            workflow_defs,
            storage=storage,
            **reference_kwargs,
        )
        if local:
            runner = LocalRunner(
                orchestration,
                store,
                RunnerConfig(
                    hard_deadline_seconds=float(settings.run_hard_deadline_seconds),
                    protected_reserve_seconds=float(settings.run_protected_reserve_seconds),
                    watchdog_stall_seconds=float(settings.watchdog_stall_seconds),
                    watchdog_interval_seconds=float(settings.watchdog_interval_seconds),
                ),
            )
            analysis_starter = AnalysisStarter(
                database,
                store,
                RunnerStarter(runner),
                workflow_defs,
                charging,
                settings.credits_per_analysis,
                user_daily_cap_micro_usd=user_cap,
            )
            runner.set_recovery(analysis_starter.recover_failed_runs)
            if push is not None:
                runner.set_finished_hook(push.notify_summary_ready)

            async def _ended_local(run: Any, status: str) -> None:
                if status == "failed":
                    await alerts.send("run_failed", {"run": str(run.id), "status": status})

            orchestration.set_ended_hook(_ended_local)
        elif settings.n8n_webhook_url is not None and settings.n8n_hmac_secret is not None:

            async def _ended_n8n(run: Any, status: str) -> None:
                # The runs finished by n8n get the same notice and alert as the local runner's.
                if status in ("complete", "partial") and push is not None:
                    await push.notify_summary_ready(run.owner_user_id, run.case_id)
                if status == "failed":
                    await alerts.send("run_failed", {"run": str(run.id), "status": status})

            orchestration.set_ended_hook(_ended_n8n)
            analysis_starter = AnalysisStarter(
                database,
                store,
                HttpN8nClient(
                    http,
                    settings.n8n_webhook_url,
                    settings.n8n_hmac_secret.get_secret_value().encode(),
                    settings.n8n_request_timeout_seconds,
                ),
                workflow_defs,
                charging,
                settings.credits_per_analysis,
                user_daily_cap_micro_usd=user_cap,
            )

    sweeper = (
        UploadSweeper(
            database,
            storage,
            max_age=timedelta(minutes=settings.stale_upload_minutes),
            on_error=lambda code: alerts.send("upload_sweep_failed", {"code": code}),
        )
        if database is not None
        and settings.system_database_url is not None
        and settings.stale_upload_sweep_enabled
        else None
    )

    # Reminder channel (SMS): off unless the flag AND a provider are set. Providers are stubs that
    # make no network call (no transport is wired in this build).
    reminder_dispatcher: ReminderDispatcher | None = None
    if (
        database is not None
        and settings.system_database_url is not None
        and settings.reminder_channel_enabled
        and settings.reminder_provider != "off"
    ):
        providers: dict[str, ReminderProvider] = {}
        if settings.reminder_provider == "log":
            providers = {"sms": LogProvider("sms")}
        else:
            providers = {
                "sms": SmsProvider(
                    api_key=settings.reminder_sms_api_key,
                    sender_id=settings.reminder_sms_sender_id,
                    dlt_entity_id=settings.reminder_sms_dlt_entity_id,
                    dlt_template_ids={
                        k: v
                        for k, v in (
                            ("en", settings.reminder_sms_dlt_template_id_en),
                            ("hi", settings.reminder_sms_dlt_template_id_hi),
                        )
                        if v
                    },
                )
            }
        reminder_dispatcher = ReminderDispatcher(
            database,
            providers,
            daily_cap=settings.reminder_daily_cap_per_clinic,
            cost_paise={"sms": settings.reminder_cost_paise_sms},
        )

    reminders = (
        AppointmentReminders(
            database,
            push,
            dispatcher=reminder_dispatcher,
            on_error=lambda code: alerts.send("appointment_reminders_failed", {"code": code}),
        )
        if database is not None
        and push is not None
        and settings.system_database_url is not None
        and settings.appointment_reminders_enabled
        else None
    )

    visit_sweep = (
        VisitSweep(
            visit,
            interval_seconds=settings.visit_sweep_interval_seconds,
            on_error=lambda code: alerts.send("visit_sweep_failed", {"code": code}),
        )
        if visit is not None and settings.system_database_url is not None and settings.visit_flow_enabled
        else None
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        stop = asyncio.Event()
        visit_task = asyncio.create_task(visit_sweep.run_forever(stop)) if visit_sweep is not None else None
        sweep_task = asyncio.create_task(sweeper.run_forever(stop)) if sweeper is not None else None
        reminder_task = asyncio.create_task(reminders.run_forever(stop)) if reminders is not None else None
        if reference_sync is not None:
            await reference_sync()  # idempotent; a failure stops startup rather than serving without evidence
        task = asyncio.create_task(worker.run_forever(stop)) if worker is not None else None
        if runner is not None:
            runner.start_watchdog()  # also resumes or finalises runs a restart left behind
        yield
        if runner is not None:
            await runner.stop_watchdog()
        stop.set()
        if sweep_task is not None:
            await asyncio.gather(sweep_task, return_exceptions=True)
        if reminder_task is not None:
            await asyncio.gather(reminder_task, return_exceptions=True)
        if visit_task is not None:
            await asyncio.gather(visit_task, return_exceptions=True)
        if task is not None:
            task.cancel()  # a run in progress is handed back by the worker's cancellation path
            await asyncio.gather(task, return_exceptions=True)
        await http.aclose()
        if owns_database and database is not None:
            await database.dispose()

    docs = settings.docs_enabled
    app = FastAPI(
        title="Rohini AI API",
        version=__version__,
        description=DESCRIPTION,
        openapi_url=f"{API_PREFIX}/openapi.json" if docs else None,
        docs_url=f"{API_PREFIX}/docs" if docs else None,
        redoc_url=f"{API_PREFIX}/redoc" if docs else None,
        lifespan=lifespan,
        responses={
            422: {"model": ErrorEnvelope, "description": "Request did not match the expected format."},
            500: {"model": ErrorEnvelope, "description": "Unexpected server error."},
        },
    )

    app.add_middleware(ErrorBoundaryMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        enabled=settings.rate_limits_enabled,
        verifier=verifier,
        trusted_proxy_hops=settings.trusted_proxy_hops,
    )
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.environment == "production")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", REQUEST_ID_HEADER, "Idempotency-Key"],
        expose_headers=[REQUEST_ID_HEADER],
        max_age=600,  # the browser remembers the preflight for 10 min instead of repeating it for every call
    )
    app.add_middleware(RequestIdMiddleware)

    app.state.settings = settings
    app.state.database = database
    app.state.jwt_verifier = verifier
    app.state.audit = audit
    app.state.storage = storage
    app.state.document_urls = document_urls
    app.state.cases = cases
    app.state.people = people
    app.state.chat = chat
    app.state.credits = credits
    app.state.accounts = accounts
    app.state.push = push
    app.state.case_share = case_share
    app.state.partners = partners
    app.state.clinic = clinic
    app.state.billing = billing
    app.state.appointments = appointments
    app.state.visit = visit
    app.state.alerts = alerts
    app.state.documents = documents
    app.state.workflows = workflows
    app.state.node_registry = node_registry
    app.state.ai_gateway = ai_gateway
    app.state.definitions = definitions
    app.state.orchestration = orchestration
    app.state.analysis_starter = analysis_starter
    app.state.metrics_reader = (
        PostgresMetricsReader(database)
        if database is not None and settings.system_database_url is not None
        else None
    )
    register_exception_handlers(app)
    app.include_router(api_v1)
    app.include_router(internal_orchestrator)
    if (
        database is not None
        and settings.system_database_url is not None
        and settings.reminder_channel_enabled
        and settings.reminder_webhook_secret is not None
    ):
        app.include_router(webhook_router(ReminderWebhook(database, settings.reminder_webhook_secret)))
    install_openapi(app)
    return app


app = create_app()
