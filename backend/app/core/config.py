"""Configuration foundation: typed settings read from ADVISORAI_* environment variables.

Secrets (`database_url`, `supabase_service_role_key`, `audit_ip_hmac_secret`) are `SecretStr`: they
never appear in `repr()`, logs or error messages. They are read from the BACKEND environment only and
never reach the frontend or any `NEXT_PUBLIC_*` variable.
"""

import logging
import re
import uuid
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import Request
from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app import __version__

API_PREFIX = "/api/v1"
# Maximum lifetime of any signed URL the backend issues (blueprint: 5 minutes).
MAX_SIGNED_URL_TTL_SECONDS = 300
# The ONE registry the project verifies providers in. A real provider is only accepted from this file, never
# from a path an environment variable names (a redirected registry could claim any verification).
REPOSITORY_REGISTRY = Path(__file__).resolve().parents[3] / "registry" / "models.yaml"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ADVISORAI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_name: str = "advisorai-backend"
    version: str = __version__
    environment: Literal["local", "test", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    docs_enabled: bool = True
    # Comma-separated in the environment (ADVISORAI_CORS_ORIGINS=a,b), a list here.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # Supabase user ids (comma-separated) who may read GET /admin/metrics. Empty: nobody can. Ids are not
    # secrets.
    admin_user_ids: Annotated[list[uuid.UUID], NoDecode] = []
    # Launch safety (company/engineering/launch-safety-fixes.md). Both default to today's behaviour.
    # Kill switch: false makes new cases and new uploads answer "temporarily paused" (reading stays open).
    # ADVISORAI_NEW_CASES_ENABLED. Flip it in the host's environment; the service restarts, no code deploy.
    new_cases_enabled: bool = True
    # Invite-only: true lets only the people below create cases or upload. ADVISORAI_INVITE_ONLY.
    invite_only: bool = False
    # Allowed Supabase user ids and emails (comma-separated). Emails are compared in lower case and need
    # Supabase email confirmation to be on. Empty with invite_only on: nobody is let in.
    invite_user_ids: Annotated[list[uuid.UUID], NoDecode] = []
    invite_emails: Annotated[list[str], NoDecode] = []
    # Where alerts go when a review fails or a background job breaks (see app/core/alerts.py). Empty:
    # no alerts.
    alert_webhook_url: str | None = None
    # Optional error tracker (Sentry-compatible DSN). OFF when unset. Needs the sentry_sdk package, which this
    # repository does not install; events are scrubbed of bodies, headers, users and messages
    # (app/core/monitoring.py). A DSN is a credential: set it in the host's environment, never in the repo.
    error_tracker_dsn: SecretStr | None = None
    # Unfinished uploads older than this are cleaned up (minutes; never below 15 in the database).
    stale_upload_minutes: int = Field(default=120, ge=15, le=10_080)
    stale_upload_sweep_enabled: bool = True
    # The day-before appointment reminder (a push notice, sent 17:00 to 20:00 India time). Off: none is sent.
    appointment_reminders_enabled: bool = True
    # Confirmed Case File v0 (company/engineering/confirmed-case-file.md): a doctor who opens a shared case
    # can mark each key fact Confirmed / Corrected / Not sure; the patient sees the result on their own case.
    # OFF by default: while off, every route of it answers "not available" and nothing is read or written.
    # Env: ADVISORAI_CONFIRMED_CASE_FILE_ENABLED.
    confirmed_case_file_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("CONFIRMED_CASE_FILE_ENABLED", "ADVISORAI_CONFIRMED_CASE_FILE_ENABLED"),
    )
    # Reminder channel beyond the in-app push (SMS): company/engineering/reminder-channel.md.
    # EVERYTHING here is off by default and makes no network call: the provider adapters are stubs until a
    # transport is wired and the founder's registrations (DLT) are complete.
    reminder_channel_enabled: bool = False
    # "off" sends nothing; "log" records the send in the log by type only (no number, no text) for dry runs;
    # "sms" selects the (still stub) provider.
    reminder_provider: Literal["off", "log", "sms"] = "off"
    # Most external reminders one clinic may cost per India day (a runaway guard, not a quota).
    reminder_daily_cap_per_clinic: int = Field(default=100, ge=1, le=5000)
    # Estimated cost per message in paise, incl. GST, written to the cost ledger. ASSUMPTIONS from
    # company/finance.md (vendor blogs, unverified); replace with the provider's invoiced rate.
    reminder_cost_paise_sms: int = Field(default=24, ge=0)
    # Delivery-status and STOP webhook: HMAC-SHA256 of the raw body with this secret. Unset: no route.
    reminder_webhook_secret: SecretStr | None = None
    # Provider credentials: never in the repo. Unset: the provider refuses to send.
    reminder_sms_api_key: SecretStr | None = None
    reminder_sms_sender_id: str | None = None
    reminder_sms_dlt_entity_id: str | None = None
    reminder_sms_dlt_template_id_en: str | None = None
    reminder_sms_dlt_template_id_hi: str | None = None
    # Lower admin roles: "uuid:viewer,uuid:reviewer" (see app/auth/roles.py). The ids above are owners.
    admin_roles: Annotated[dict[uuid.UUID, Literal["viewer", "reviewer", "owner"]], NoDecode] = {}
    # Reference evidence retrieval: "off" retrieves nothing (the stage is skipped and says so); "pgvector"
    # loads the curated synthetic library into Postgres at startup and retrieves from it. No provider.
    evidence_retrieval: Literal["off", "pgvector"] = "off"

    # Prototype guard (ADR 0004). `synthetic_only` is the only mode it runs. `real_data` exists as a
    # value only so that it can be REFUSED structurally: it is accepted solely when the privacy gate
    # (app/ai/privacy_gate.py) finds no blocker, and the database lock (ADR 0004) still refuses real data
    # until a deliberate migration and ADR change it. It cannot be enabled by configuration alone.
    data_mode: Literal["synthetic_only", "real_data"] = "synthetic_only"

    # Direct Postgres access as the fail-closed `app_backend` role: the USER path (ADR 0005).
    database_url: SecretStr | None = None
    # A SEPARATE login as the narrow `app_system` role: the SYSTEM path (ADR 0005). Never derived from
    # database_url, so code holding the user-path connection cannot reach it.
    system_database_url: SecretStr | None = None
    # Supabase Auth: JWTs are verified against the project's JWKS (asymmetric keys only).
    supabase_jwks_url: str | None = None
    supabase_jwt_issuer: str | None = None
    # Supabase Storage API (signed URLs). The service-role key is backend-only.
    supabase_url: str | None = None
    supabase_service_role_key: SecretStr | None = None
    storage_bucket: str = "case-documents"
    signed_url_ttl_seconds: int = Field(
        default=MAX_SIGNED_URL_TTL_SECONDS, ge=30, le=MAX_SIGNED_URL_TTL_SECONDS
    )
    # Upload limits (the 20 MB / PDF-JPEG-PNG rules are fixed by the bucket and `docintel.validate`).
    max_documents_per_case: int = Field(default=30, ge=1, le=100)
    # Background workflow worker (Phase 2D). Off by default: with no node types registered (the AI phase adds
    # them) a run could only fail, so nothing starts it unless it is turned on deliberately.
    worker_enabled: bool = False
    worker_lease_seconds: int = Field(default=60, ge=10, le=600)
    worker_poll_interval_seconds: float = Field(default=2.0, ge=0.1, le=60)
    # Versioned workflow definitions (YAML). Default: the repository's `workflows/` folder.
    workflows_dir: Path = Path(__file__).resolve().parents[3] / "workflows"
    # Server-side secret for the HMAC of client IPs in the audit log.
    audit_ip_hmac_secret: SecretStr | None = None

    # ── AI gateway (ADR 0011) ──────────────────────────────────────────────────────────────────────
    # "fake" is the deterministic offline provider (the default: no key, no network, no cost). "openai" makes
    # real calls and REQUIRES OPENAI_API_KEY. There is no silent fallback between the two.
    ai_provider: Literal["fake", "openai", "gemini"] = "fake"
    # Backend environment only, read from the unprefixed OPENAI_API_KEY (Render: backend service variable).
    # SecretStr: never in repr(), logs, errors, the frontend, n8n, the database or NEXT_PUBLIC_*.
    openai_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("OPENAI_API_KEY", "openai_api_key")
    )
    openai_base_url: str = "https://api.openai.com/v1"
    # OpenAI API the adapter speaks: "responses" (default) or "chat" (Chat Completions, for a restricted key
    # with the model-request scope only). Explicit; there is no automatic switching.
    openai_api: Literal["responses", "chat"] = Field(
        default="responses", validation_alias=AliasChoices("ADVISORAI_OPENAI_API", "openai_api")
    )
    # The MAIN reasoning effort sent on every provider call. Default and minimum: "medium". A lower value
    # (a stale "none" or "low") is raised to "medium" at startup with a warning, never silently; critical
    # clinical calls are raised further in code (app/ai/reasoning.py). Reasoning tokens bill as output.
    ai_reasoning_effort: Literal["none", "minimal", "low", "medium", "high"] = "medium"
    # Speed knobs, both "medium" (today's behaviour) until the owner lowers them. Only these two call groups
    # may go lower than medium; the Interim Doctor stays "high" (see app/ai/reasoning.py).
    # Owner-lowered effort for three call groups (see app/ai/reasoning.py): the 51 specialists, the report
    # translation and
    # the reading/extraction steps run at LOW by default (speed and stability round); the Interim Doctor's
    # comparison is set by ai_reasoning_effort_comparison (below) and its independent analysis stays MEDIUM.
    # Set any of them to "medium" to put it back.
    ai_reasoning_effort_specialist: Literal["low", "medium", "high"] = "low"
    ai_reasoning_effort_translate: Literal["low", "medium", "high"] = "low"
    ai_reasoning_effort_extract: Literal["low", "medium", "high"] = "low"
    # The Interim Doctor's comparison (pass B). "medium" since 2026-12-16 to cut cost (about 5 % of a case:
    # its hidden reasoning is billed as output, and it runs in 2-3 chunks). Set "high" to put it back.
    ai_reasoning_effort_comparison: Literal["medium", "high"] = "medium"
    # Per-role model ids (the one place a deployment names a model). Unset = the registry route for the task.
    # FINAL: reviewer, report, second-opinion. EXTRACT: extraction, verification, questions. VISION: images.
    # SPECIALIST: the specialist agents. ROUTER: routing aids. Each must be an enabled registry model of the
    # active provider.
    # Feature switches for the case-model report (see PROGRESS.md). Both are read at run time.
    #   SEVOAI_CASE_REPORT      build the case_report.v3 artifact after the report stage (default on).
    #   SEVOAI_SPECIALIST_PLAN  "policy" keeps registry/orchestration.yaml (default); "routed" plans at most
    #                           three routed specialists plus Medication Safety (hard cap five).
    sevoai_case_report: bool = Field(
        default=True, validation_alias=AliasChoices("SEVOAI_CASE_REPORT", "ADVISORAI_SEVOAI_CASE_REPORT")
    )
    # Which specialists review a case. `routed` (the default): 3-4 specialists the case's signals point to,
    # plus Medication Safety, never more than 5 in all. `all_enabled`: every enabled specialist (the old
    # behaviour). `policy`: whatever registry/orchestration.yaml `specialists.plan` says.
    # `generalist`: the rules plus three broad passes (medicine; surgery and emergency; women's and
    # children's health) from registry/generalists.yaml.
    sevoai_specialist_plan: Literal["policy", "routed", "all_enabled", "generalist"] = Field(
        default="routed",
        validation_alias=AliasChoices("SEVOAI_SPECIALIST_PLAN", "ADVISORAI_SEVOAI_SPECIALIST_PLAN"),
    )
    # Routed mode: how many of the most relevant specialists review a case, before Medication Safety is added.
    # Default 4. Setting 3 saves about 12 % of a case but drops the specialist a case is about in 6 of the 11
    # golden cases (neurosurgery for a brain tumour, urology for kidney stones, spine surgery, paediatric
    # cardiology), so it stays 4 until the ranking keeps the case's own specialty. The plan is never more than
    # this plus one.
    max_routed_specialists: int = Field(
        default=4,
        ge=2,
        le=4,
        validation_alias=AliasChoices("ADVISORAI_MAX_ROUTED_SPECIALISTS", "max_routed_specialists"),
    )
    # A specialist the case's signals do not point to is skipped BEFORE its model call (reason recorded).
    specialist_signal_gate: bool = Field(
        default=True,
        validation_alias=AliasChoices("SPECIALIST_SIGNAL_GATE", "ADVISORAI_SPECIALIST_SIGNAL_GATE"),
    )
    llm_model_final: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_FINAL", "ADVISORAI_LLM_MODEL_FINAL")
    )
    llm_model_extract: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_EXTRACT", "ADVISORAI_LLM_MODEL_EXTRACT")
    )
    llm_model_vision: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_VISION", "ADVISORAI_LLM_MODEL_VISION")
    )
    llm_model_specialist: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_SPECIALIST", "ADVISORAI_LLM_MODEL_SPECIALIST")
    )
    llm_model_challenger: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_CHALLENGER", "ADVISORAI_LLM_MODEL_CHALLENGER")
    )
    # The Challenger stage is opt-in: it needs its own model, different from the specialists'.
    challenger_enabled: bool = Field(
        default=False, validation_alias=AliasChoices("CHALLENGER_ENABLED", "ADVISORAI_CHALLENGER_ENABLED")
    )
    llm_model_router: str | None = Field(
        default=None, validation_alias=AliasChoices("LLM_MODEL_ROUTER", "ADVISORAI_LLM_MODEL_ROUTER")
    )
    # How an analysis run is driven. `local`: by this backend (parallel stages, hard deadline, watchdog; no
    # n8n call per
    # stage). `n8n`: by the n8n master workflow, as before. The stage graph and every handler are the same.
    orchestrator: Literal["local", "n8n"] = Field(
        default="local", validation_alias=AliasChoices("ORCHESTRATOR", "ADVISORAI_ORCHESTRATOR")
    )
    # The whole run, from start to the finalised report: nothing runs longer (4 min 30 s). A run with no
    # progress for
    # `watchdog_stall_seconds` is resumed once or finalised by the watchdog, which looks every
    # `watchdog_interval_seconds`.
    run_hard_deadline_seconds: int = Field(default=300, ge=60, le=900)
    # Specialists stop this long before the hard deadline: step B, verification and questions always finish.
    run_protected_reserve_seconds: int = Field(default=100, ge=0, le=300)
    # Clean up each uploaded photo (straighten, resize, lighten, sharpen) before it is read; the upload
    # itself is never changed. Off = photos are read exactly as uploaded (the earlier behaviour).
    image_repair: bool = True
    watchdog_stall_seconds: int = Field(default=120, ge=30, le=900)
    watchdog_interval_seconds: int = Field(default=20, ge=5, le=120)
    # Time budgets (seconds) that override registry/orchestration.yaml when set: the one specialist item,
    # the whole
    # fan-out, the Interim Doctor's batched review and the report rewrites.
    specialist_item_timeout_seconds: int | None = Field(default=None, ge=30, le=300)
    specialist_stage_budget_seconds: int | None = Field(default=None, ge=30, le=600)
    interim_review_budget_seconds: int | None = Field(default=None, ge=10, le=300)
    report_simplify_budget_seconds: int | None = Field(default=None, ge=10, le=300)
    # "Ask about your case": the questions one case allows (the plan limit; ADVISORAI_CHAT_MESSAGES_PER_CASE).
    # Red-flag messages are always answered; only questions a model answered count.
    chat_messages_per_case: int = Field(default=20, ge=1, le=500)
    # One chat answer waits at most this long per try; one retry follows a timeout or a failed try.
    chat_timeout_seconds: int = Field(default=25, ge=5, le=90)
    # Usage credits: one credit pays for one analysis. `credits_enabled=false` turns charging off (tests,
    # internal use). The signup grant AND the packs on sale (credits, price, label) live in the database
    # (credit_settings), not here. `payments_enabled` is the buy switch: false (the default) means nobody can
    # start a purchase (the buy button disappears and the order endpoint answers "not available"),
    # whatever keys are set.
    # Payments already made still count (confirmation and the signed webhook keep working).
    credits_enabled: bool = True
    payments_enabled: bool = False
    # Per-caller rate limits on uploads, chat, payments, analyses and failed sign-ins (app/core/ratelimit.py).
    rate_limits_enabled: bool = Field(
        default=True, validation_alias=AliasChoices("RATE_LIMITS_ENABLED", "ADVISORAI_RATE_LIMITS_ENABLED")
    )
    # How many proxies in front of the app append to X-Forwarded-For (0 = ignore the header and use the socket
    # peer, which uvicorn corrects with --proxy-headers/--forwarded-allow-ips). Only the entry that many hops
    # from the RIGHT is trusted. See company/engineering/abuse-and-monitoring.md.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)
    credits_per_analysis: int = Field(default=1, ge=1, le=10)
    razorpay_key_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{6,64}$")
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    # Clinic subscription billing (company/engineering/clinic-billing.md). The paying path is a Google
    # Play SUBSCRIPTION.
    # OFF by default: while off, no new Play subscription is confirmed (the owner can still make a
    # manual invoice and record
    # a bank/UPI payment by hand, and notices about subscriptions already made are still processed).
    # ADVISORAI_CLINIC_BILLING_ENABLED, ADVISORAI_CLINIC_PLAY_PRODUCT_ID (the subscription id the
    # founder creates in Play
    # Console; the price is set there, never here), ADVISORAI_CLINIC_PLAY_RTDN_TOKEN (shared secret on
    # the Pub/Sub push URL).
    # It reuses ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON and ADVISORAI_GOOGLE_PLAY_PACKAGE_NAME.
    clinic_billing_enabled: bool = False
    clinic_play_product_id: str | None = Field(default=None, pattern=r"^[a-z0-9_.-]{3,100}$")
    clinic_play_rtdn_token: SecretStr | None = None
    # Google Play Billing (the Android app). OFF by default; when off the purchase endpoint answers "not
    # available"
    # and adds nothing. The service-account JSON (a secret) comes from the environment only, never from the
    # repo.
    # ADVISORAI_GOOGLE_BILLING_ENABLED, ADVISORAI_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON,
    # ADVISORAI_GOOGLE_PLAY_PACKAGE_NAME,
    # ADVISORAI_GOOGLE_PLAY_VOIDED_CHECK_TOKEN (the shared secret of the scheduled voided-purchases check).
    google_billing_enabled: bool = False
    google_play_service_account_json: SecretStr | None = None
    google_play_package_name: str = Field(
        default="ai.rohini.app", pattern=r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$"
    )
    google_play_voided_check_token: SecretStr | None = Field(default=None)
    # Push notifications (the Android app, Firebase Cloud Messaging). OFF by default; when off, phones can
    # still be registered but nothing is sent. The service-account JSON (a secret) comes from the
    # environment only.
    # ADVISORAI_PUSH_ENABLED, ADVISORAI_FCM_SERVICE_ACCOUNT_JSON (the Firebase project's service-account key).
    push_enabled: bool = False
    fcm_service_account_json: SecretStr | None = None
    # Family members: how many people besides the owner one account may add (ADVISORAI_MAX_FAMILY_MEMBERS).
    # (The database also caps live profiles at five per account: the owner plus four, whatever this says.)
    max_family_members: int = Field(default=4, ge=0, le=10)
    # Rohini AI 2.0: ONE versioned consent per account (not per case). The server holds the current version; a
    # client
    # that has not accepted it cannot create a case (ADVISORAI_CONSENT_VERSION / _POLICY_VERSION / _REQUIRED).
    consent_version: str = Field(default="2026-12-v1", pattern=r"^[A-Za-z0-9._-]{1,40}$")
    consent_policy_version: str = Field(default="2026-12-v1", pattern=r"^[A-Za-z0-9._-]{1,40}$")
    consent_required: bool = True
    # Patient confidentiality: the specialist / perspective / routing / run-stage views and the long
    # 12-section report
    # are operator-only (admin role). true re-opens them to every signed-in account (a staged roll-out switch
    # for the
    # old clients only; ADVISORAI_PATIENT_INTERNAL_VIEWS).
    patient_internal_views: bool = False
    # Google Gemini, a temporary candidate for synthetic-data testing behind the same gateway. Backend
    # environment only, read from the unprefixed GEMINI_API_KEY / GEMINI_MODEL. The model is NOT chosen here:
    # the registry routes it and prices it; GEMINI_MODEL must equal that registry model or no call is sent.
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "gemini_api_key")
    )
    gemini_model: str | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_MODEL", "gemini_model")
    )
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    # Explicit opt-in (ADVISORAI_GEMINI_SYNTHETIC_ONLY=true). Gemini is not zero-retention, so it may run
    # ONLY for synthetic data: this flag, ADVISORAI_DATA_MODE=synthetic_only and the registry's
    # `synthetic_test_only` record must ALL hold. Off by default: the default configuration refuses Gemini.
    gemini_synthetic_only: bool = False
    # The same explicit opt-in for OpenAI (ADVISORAI_OPENAI_SYNTHETIC_ONLY=true). It changes nothing alone:
    # OpenAI may run only if the registry ALSO records it as `synthetic_test_only`, a model is enabled and
    # priced, the data mode is `synthetic_only` and ADVISORAI_AI_PROVIDER=openai. Off by default; real data
    # is never allowed.
    openai_synthetic_only: bool = False
    # Tier -> model map and prices. Default: the repository's registry/models.yaml.
    ai_models_file: Path = REPOSITORY_REGISTRY
    ai_request_timeout_seconds: float = Field(default=60.0, ge=1, le=300)
    ai_max_attempts: int = Field(default=3, ge=1, le=5)
    ai_schema_retries: int = Field(default=1, ge=0, le=3)
    # Provider request limiter, per backend process. 0 = off. Set these to the provider's real limit (or
    # a safe share of it): the application never assumes one. `..._REQUESTS_PER_MINUTE` counts every
    # provider attempt, retries included; `..._MAX_CONCURRENT_REQUESTS` caps requests in flight.
    # Specialists still all run; they simply take more waves.
    ai_provider_requests_per_minute: int = Field(default=0, ge=0, le=100_000)
    ai_max_concurrent_requests: int = Field(default=0, ge=0, le=1_000)
    # Spend cap per workflow run in USD. 0 disables the cap.
    ai_run_budget_usd: Decimal = Field(default=Decimal("0.50"), ge=0, le=Decimal("100"))
    # Prototype-wide model budget (ADR 0012). Rupees, converted at an EXPLICIT exchange rate that you keep
    # current: the default is a planning assumption above the last rate checked (docs/provider-research.md),
    # not a quote. 0 disables the cumulative guard (only allowed with the fake provider).
    ai_total_budget_inr: Decimal = Field(default=Decimal("5000"), ge=0, le=Decimal("10000000"))
    # A daily cap on top of the cumulative one (INR, UTC day). 0 turns it off. A day's spend is read from
    # the ledger.
    ai_daily_budget_inr: Decimal = Field(default=Decimal("0"), ge=0, le=Decimal("10000000"))
    # The most of the daily budget ONE account may use, as a share (0.10 = 10 percent). Stops one account
    # (or a farmed batch from one account) exhausting the shared daily budget. 0 = off (default); it needs
    # ai_daily_budget_inr > 0 to mean anything.
    ai_per_user_daily_share: float = Field(default=0.0, ge=0, le=1)
    ai_inr_per_usd: Decimal = Field(default=Decimal("95"), gt=0, le=Decimal("1000"))
    # Share of the budget kept unspent so a fix or a re-run is always affordable.
    ai_budget_reserve_fraction: float = Field(default=0.10, ge=0, lt=1)
    # How long a budget reservation holds before it expires on its own (a worker that died mid-call must not
    # lock the budget forever). Must outlast the longest possible call (see `_reservation_outlasts_a_call`).
    ai_budget_reservation_ttl_seconds: int = Field(default=1800, ge=60, le=86_400)
    # Kept only so that the old, relaxed value FAILS LOUDLY instead of being ignored: there is one policy,
    # `require_verified`, and no setting relaxes it (see app/ai/privacy_gate.py).
    ai_privacy_policy: Literal["require_verified"] = "require_verified"
    # ── n8n orchestration (ADR 0012) ───────────────────────────────────────────────────────────────────
    # n8n sequences the clinical pipeline; it holds NO database login and NO provider key. FastAPI starts a
    # run by calling `n8n_webhook_url` (signed); n8n calls back into /internal/orchestrator, signed.
    n8n_enabled: bool = False
    n8n_webhook_url: str | None = None
    # Shared HMAC key for both directions (backend -> n8n start request, n8n -> backend callbacks).
    n8n_hmac_secret: SecretStr | None = None
    n8n_request_timeout_seconds: float = Field(default=10.0, ge=1, le=60)
    n8n_max_clock_skew_seconds: int = Field(default=300, ge=30, le=900)
    # The specialist fan-out signs ALL its item calls once, when the plan arrives (the n8n fan-out
    # workflow builds them in one Code node), and then sends them in batches of `max_parallel_agents`. A
    # late batch of a 51-item fan-out is sent minutes after it was signed, so its timestamp is older
    # than the 300 s window and it was refused as "Invalid signature". Item calls get this longer
    # window: n8n's own execution limit (3600 s), since nothing can be sent after the execution ended.
    # Every other call keeps the short window. An item call is bound by its signature to one run and one
    # item and is idempotent (a repeat returns the stored result), so the wider window only lets a
    # captured call be repeated, within one hour, to the same no-op.
    n8n_item_max_clock_skew_seconds: int = Field(default=3600, ge=30, le=7200)

    @field_validator("ai_reasoning_effort")
    @classmethod
    def _main_effort_is_at_least_medium(cls, value: str) -> str:
        from app.ai.reasoning import normalise_configured

        raised = normalise_configured(value)
        if raised != value:
            logging.getLogger("advisorai.config").warning(
                "ADVISORAI_AI_REASONING_EFFORT=%s is below the main default; using %s", value, raised
            )
        return raised

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("admin_roles", mode="before")
    @classmethod
    def _parse_admin_roles(cls, value: object) -> object:
        if isinstance(value, str):
            from app.auth.roles import parse_roles

            return parse_roles(value)
        return value

    @field_validator("invite_emails", mode="before")
    @classmethod
    def _split_invite_emails(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.split(",")
        if isinstance(value, list):
            return [str(item).strip().lower() for item in value if str(item).strip()]
        return value

    @field_validator("admin_user_ids", "invite_user_ids", mode="before")
    @classmethod
    def _split_admin_ids(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _no_wildcard_origin(cls, value: list[str]) -> list[str]:
        if "*" in value:
            raise ValueError("a wildcard CORS origin is not allowed; list explicit origins")
        return value

    @field_validator("database_url", "system_database_url")
    @classmethod
    def _async_postgres_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith("postgresql+asyncpg://"):
            raise ValueError("database URLs must use the postgresql+asyncpg:// scheme")
        return value

    @field_validator("audit_ip_hmac_secret")
    @classmethod
    def _strong_hmac_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("audit_ip_hmac_secret must be at least 32 characters")
        return value

    @field_validator("openai_api_key")
    @classmethod
    def _plausible_openai_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value().strip()) < 20:
            raise ValueError(
                "openai_api_key looks wrong (too short); leave it unset until you have a real key"
            )
        return value

    @field_validator("gemini_api_key")
    @classmethod
    def _plausible_gemini_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value().strip()) < 20:
            raise ValueError(
                "gemini_api_key looks wrong (too short); leave it unset until you have a real key"
            )
        return value

    @field_validator("gemini_model")
    @classmethod
    def _plain_gemini_model(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", value):
            raise ValueError(
                "gemini_model must be a plain model id (letters, digits, dots, dashes, underscores)"
            )
        return value

    @property
    def synthetic_opt_in(self) -> bool:
        """The deployment's explicit synthetic-testing opt-in FOR THE SELECTED PROVIDER (each provider has its
        own flag; one provider's flag never opens another)."""
        return (self.ai_provider == "gemini" and self.gemini_synthetic_only) or (
            self.ai_provider == "openai" and self.openai_synthetic_only
        )

    @model_validator(mode="after")
    def _gemini_provider_needs_a_key_and_model(self) -> Self:
        if self.ai_provider == "gemini" and (self.gemini_api_key is None or self.gemini_model is None):
            raise ValueError("ai_provider=gemini requires GEMINI_API_KEY and GEMINI_MODEL")
        return self

    @model_validator(mode="after")
    def _openai_provider_needs_a_key(self) -> Self:
        if self.ai_provider == "openai" and self.openai_api_key is None:
            raise ValueError("ai_provider=openai requires OPENAI_API_KEY")
        return self

    @model_validator(mode="after")
    def _the_item_window_is_not_shorter_than_the_default(self) -> Self:
        if self.n8n_item_max_clock_skew_seconds < self.n8n_max_clock_skew_seconds:
            raise ValueError("n8n_item_max_clock_skew_seconds must be at least n8n_max_clock_skew_seconds")
        return self

    @field_validator("n8n_hmac_secret")
    @classmethod
    def _strong_n8n_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("n8n_hmac_secret must be at least 32 characters")
        return value

    @model_validator(mode="after")
    def _n8n_needs_its_webhook_and_secret(self) -> Self:
        if self.n8n_enabled:
            if self.n8n_webhook_url is None or self.n8n_hmac_secret is None:
                raise ValueError(
                    "n8n_enabled requires ADVISORAI_N8N_WEBHOOK_URL and ADVISORAI_N8N_HMAC_SECRET"
                )
            if self.environment == "production" and not self.n8n_webhook_url.startswith("https://"):
                raise ValueError("n8n_webhook_url must be https in production")
        return self

    @model_validator(mode="after")
    def _a_live_provider_needs_the_budget_ledger(self) -> Self:
        """A real provider may not run without the cumulative budget guard and the ledger it reads."""
        if self.ai_provider != "fake":
            if self.ai_total_budget_inr <= 0:
                raise ValueError("a live AI provider requires ADVISORAI_AI_TOTAL_BUDGET_INR > 0")
            if self.system_database_url is None:
                raise ValueError(
                    "a live AI provider requires system_database_url (the budget ledger is read there)"
                )
        return self

    @model_validator(mode="after")
    def _reservation_outlasts_a_call(self) -> Self:
        worst_call = self.ai_request_timeout_seconds * self.ai_max_attempts * (self.ai_schema_retries + 1)
        if self.ai_budget_reservation_ttl_seconds <= worst_call:
            raise ValueError(
                "ai_budget_reservation_ttl_seconds must be longer than the worst-case duration of one call"
            )
        return self

    @model_validator(mode="after")
    def _a_real_provider_must_be_verified_in_the_repository_registry(self) -> Self:
        """Fail closed at startup: a provider other than the offline fake can only be configured when the
        project's own registry (not a file an environment variable points at) holds its verification."""
        if self.ai_provider == "fake":
            return self
        from app.ai.registry import ModelRegistry
        from app.ai.types import AIConfigError

        if self.ai_models_file.resolve() != REPOSITORY_REGISTRY.resolve():
            raise ValueError(
                "a real provider requires the repository's registry/models.yaml (no redirection)"
            )
        try:
            registry = ModelRegistry.from_file(self.ai_models_file)
        except AIConfigError as exc:
            raise ValueError("a real provider is refused: the model registry is not valid") from exc
        policy = registry.provider_policy(self.ai_provider)
        if policy.strictly_verified:
            return self
        if policy.synthetic_test_only:
            if self.data_mode == "synthetic_only" and self.synthetic_opt_in:
                routed = {m.id for m in registry.configured(self.ai_provider)}
                if self.ai_provider == "gemini" and self.gemini_model not in routed:
                    raise ValueError(
                        "GEMINI_MODEL must equal the model registry/models.yaml routes for gemini "
                        f"({', '.join(sorted(routed)) or 'none is enabled'})"
                    )
                if not routed:
                    raise ValueError(
                        f"{self.ai_provider} has no enabled, priced model in registry/models.yaml"
                    )
                return self
            raise ValueError(
                f"{self.ai_provider} is available only for synthetic testing: it needs "
                f"ADVISORAI_DATA_MODE=synthetic_only and "
                f"ADVISORAI_{self.ai_provider.upper()}_SYNTHETIC_ONLY=true, "
                "and it is never allowed for real or patient data"
            )
        raise ValueError(f"provider {self.ai_provider!r} is not verified in registry/models.yaml")

    @model_validator(mode="after")
    def _real_data_needs_the_privacy_gate(self) -> Self:
        """Fail closed: a non-synthetic data mode is refused unless every privacy-gate condition holds."""
        if self.data_mode == "synthetic_only":
            return self
        from app.ai.privacy_gate import GateInputs, blockers
        from app.ai.registry import ModelRegistry
        from app.ai.types import AIConfigError

        try:
            registry = ModelRegistry.from_file(self.ai_models_file)
        except AIConfigError as exc:
            raise ValueError("real data is refused: the model registry is not valid") from exc
        from app.core.release_gate import blockers as release_blockers

        found = blockers(
            GateInputs(
                data_mode=self.data_mode,
                provider=self.ai_provider,
                total_budget_inr_positive=self.ai_total_budget_inr > 0,
                system_database_configured=self.system_database_url is not None,
            ),
            registry,
        )
        if found:
            raise ValueError("real data is refused by the privacy gate: " + ", ".join(found))
        # Second, independent layer: the reviewed launch checklist (registry/release_gates.yaml).
        gate_found = release_blockers()
        if gate_found:
            raise ValueError("real data is refused by the release gate: " + ", ".join(gate_found))
        return self

    @model_validator(mode="after")
    def _the_two_database_urls_are_different_logins(self) -> Self:
        user, system = self.database_url, self.system_database_url
        if user is not None and system is not None and user.get_secret_value() == system.get_secret_value():
            raise ValueError("system_database_url must be a different login (app_system) from database_url")
        return self

    @model_validator(mode="after")
    def _production_requires_the_security_foundation(self) -> Self:
        if self.environment != "production":
            return self
        missing = [
            name
            for name, value in {
                "database_url": self.database_url,
                "system_database_url": self.system_database_url,
                "supabase_jwks_url": self.supabase_jwks_url,
                "supabase_jwt_issuer": self.supabase_jwt_issuer,
                "supabase_url": self.supabase_url,
                "supabase_service_role_key": self.supabase_service_role_key,
                "audit_ip_hmac_secret": self.audit_ip_hmac_secret,
            }.items()
            if value is None
        ]
        if missing:
            raise ValueError(f"production requires: {', '.join(missing)}")
        for name in ("supabase_jwks_url", "supabase_jwt_issuer", "supabase_url"):
            if not str(getattr(self, name)).startswith("https://"):
                raise ValueError(f"{name} must be https in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def settings_from_request(request: Request) -> Settings:
    """FastAPI dependency: the settings the running app was created with (see `create_app`)."""
    settings: Settings = request.app.state.settings
    return settings
