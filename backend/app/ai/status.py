"""`uv run python -m app.ai.status`: what still stands between this repository and real AI calls.

Read-only. It reads settings and files and prints a checklist; it makes no network call and never
prints a key.

Two lists. The CHECKLIST says what is configured. The ACTIVATION GATES are the requirements that must ALL hold
before any real provider may be enabled; this tool never enables one, and a gate that cannot be shown to
hold is closed:

  1. pricing is independently verified (an official source and date for every model a route needs);
  2. zero / no data retention is independently verified (the registry's complete record);
  3. the provider configuration is approved (an approval reference and a routed model per task);
  4. a budget configuration exists (the cumulative INR ceiling and the per-run ceiling);
  5. the safety and privacy gate passes (synthetic-only data mode, the capability minimum).

See docs/provider-research.md for the evidence still required and docs/handoff-ai-phase.md for the procedure.
"""

from dataclasses import dataclass

from app.agents.prompts import PromptStore
from app.agents.registry import SpecialtyRegistry
from app.ai import privacy_gate
from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError
from app.core.config import Settings, get_settings
from app.orchestration.policy import OrchestrationPolicy

# What closes an open item. `provider_config`: something only the provider account or its verified records can
# supply (key, model ids, official prices, retention / ZDR approval, the switch). `deployment_config`: an
# environment variable of the deployment. `policy`: a decision by the owner that no code change can make.
PROVIDER, DEPLOYMENT, POLICY = "provider_config", "deployment_config", "policy"


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ok: bool
    detail: str
    kind: str = PROVIDER


def activation_checklist(settings: Settings) -> list[Check]:
    checks: list[Check] = []
    real = settings.ai_provider == "openai"
    hint = "" if real else " (set openai for real calls)"
    checks.append(Check("provider", real, f"ai_provider={settings.ai_provider}{hint}", PROVIDER))
    has_key = settings.openai_api_key is not None
    checks.append(Check("api key", has_key, "OPENAI_API_KEY is " + ("set" if has_key else "empty"), PROVIDER))
    try:
        registry = ModelRegistry.from_file(settings.ai_models_file)
        configured = registry.configured("openai")
        for tier in (1, 2, 3):
            ready = any(m.tier == tier for m in configured)
            detail = (
                "configured"
                if ready
                else "model disabled or placeholder (gpt-6-luna stays off until ZDR approval)"
            )
            checks.append(Check(f"openai tier {tier} model", ready, detail, PROVIDER))
        unpriced = [m.id for m in configured if not m.priced]
        if not configured:
            checks.append(Check("openai prices", False, "no model configured yet", PROVIDER))
        else:
            detail = "entered" if not unpriced else "not entered for " + ", ".join(unpriced)
            checks.append(Check("openai prices", not unpriced, detail, PROVIDER))
        # Gemini: a temporary candidate for synthetic-data testing. Read-only facts; nothing here enables it.
        gemini = registry.provider_policy("gemini")
        gemini_models = registry.configured("gemini")
        checks.append(
            Check(
                "gemini key and model",
                settings.gemini_api_key is not None and settings.gemini_model is not None,
                "GEMINI_API_KEY and GEMINI_MODEL are "
                + (
                    "set"
                    if settings.gemini_api_key is not None and settings.gemini_model is not None
                    else "not both set"
                ),
                PROVIDER,
            )
        )
        checks.append(
            Check(
                "gemini routed model",
                bool(gemini_models),
                "configured"
                if gemini_models
                else "model disabled or placeholder (set the real id and official price)",
                PROVIDER,
            )
        )
        opted_in = settings.gemini_synthetic_only
        synthetic = settings.data_mode == "synthetic_only"
        if not gemini.synthetic_test_only:
            gemini_detail = "Gemini: refused (the registry does not record it as synthetic-test-only)"
        elif synthetic and opted_in:
            gemini_detail = (
                "Gemini: Synthetic testing only. Allowed here: synthetic data mode and "
                "ADVISORAI_GEMINI_SYNTHETIC_ONLY=true. Never for real or patient data"
            )
        else:
            gemini_detail = (
                "Gemini: Synthetic testing only. Blocked here: "
                + (
                    "set ADVISORAI_GEMINI_SYNTHETIC_ONLY=true to opt in"
                    if synthetic
                    else "data mode is not synthetic_only"
                )
                + ". Never for real or patient data"
            )
        checks.append(
            Check(
                "gemini synthetic testing",
                gemini.synthetic_test_only and synthetic and opted_in,
                gemini_detail,
                DEPLOYMENT,
            )
        )
        # OpenAI synthetic testing: read-only facts, the same opt-in rule as Gemini. Nothing here enables it.
        openai_policy = registry.provider_policy("openai")
        openai_opted_in = settings.openai_synthetic_only
        if not openai_policy.synthetic_test_only:
            openai_detail = "OpenAI: refused (the registry does not record it as synthetic-test-only)"
        elif synthetic and openai_opted_in:
            openai_detail = (
                "OpenAI: Synthetic testing only. Allowed here: synthetic data mode and "
                "ADVISORAI_OPENAI_SYNTHETIC_ONLY=true. Never for real or patient data"
            )
        else:
            openai_detail = (
                "OpenAI: Synthetic testing only. Blocked here: "
                + (
                    "set ADVISORAI_OPENAI_SYNTHETIC_ONLY=true to opt in"
                    if synthetic
                    else "data mode is not synthetic_only"
                )
                + ". Never for real or patient data"
            )
        checks.append(
            Check(
                "openai synthetic testing",
                openai_policy.synthetic_test_only and synthetic and openai_opted_in,
                openai_detail,
                DEPLOYMENT,
            )
        )
    except AIConfigError as exc:
        checks.append(Check("model registry", False, exc.code, PROVIDER))
    readiness = SpecialtyRegistry.from_file().readiness(PromptStore())
    ready_count = sum(not blockers for blockers in readiness.values())
    unwritten = sum("prompt_not_written" in blockers for blockers in readiness.values())
    checks.append(
        Check(
            "specialists ready",
            ready_count > 0,
            f"{ready_count} of {len(readiness)} registered are enabled with a written prompt; "
            f"{unwritten} lack a prompt",
            DEPLOYMENT,
        )
    )
    orchestrated = settings.n8n_enabled or settings.worker_enabled
    checks.append(
        Check(
            "orchestration",
            orchestrated,
            f"n8n_enabled={settings.n8n_enabled}, worker_enabled={settings.worker_enabled}"
            + ("" if orchestrated else " (set ADVISORAI_N8N_ENABLED=true in the deployment)"),
            DEPLOYMENT,
        )
    )
    checks.append(
        Check(
            "embeddings",
            True,
            "no provider embedding model is needed: retrieval uses the local deterministic embedder over the "
            "synthetic library (a provider embedder is an optional later change)",
            DEPLOYMENT,
        )
    )
    return checks


@dataclass(frozen=True, slots=True)
class Gate:
    code: str
    ok: bool
    detail: str
    kind: str = PROVIDER


# The provider a real activation would use. Only OpenAI has an adapter; none is verified today.
CANDIDATE = "openai"


def activation_gates(settings: Settings) -> list[Gate]:
    """The five requirements for enabling a real provider, for the candidate provider. Each is closed unless
    the repository itself holds the evidence; nothing is inferred and no setting relaxes one."""
    try:
        registry = ModelRegistry.from_file(settings.ai_models_file)
    except AIConfigError as exc:
        return [Gate(code, False, f"the model registry does not load ({exc.code})") for code in GATE_CODES]
    policy = registry.provider_policy(CANDIDATE)
    configured = registry.configured(CANDIDATE)
    unpriced = [m.id for m in configured if not (m.priced and m.pricing_source and m.pricing_verified_at)]
    pricing_ok = bool(configured) and not unpriced
    pricing = (
        "no model is configured for the tiers yet"
        if not configured
        else (
            "every configured model has an official price source and date"
            if pricing_ok
            else "no official price source and date for " + ", ".join(sorted(unpriced))
        )
    )
    retention_ok = policy.strictly_verified
    approved = bool(policy.approval_reference) and policy.zdr_status == "approved" and bool(configured)
    budget_ok = settings.ai_total_budget_inr > 0 and settings.ai_run_budget_usd > 0
    gate_inputs = privacy_gate.GateInputs(
        data_mode=settings.data_mode,
        provider=CANDIDATE,
        total_budget_inr_positive=settings.ai_total_budget_inr > 0,
        system_database_configured=settings.system_database_url is not None,
    )
    policy_file = OrchestrationPolicy.from_file()
    capability_ok = policy_file.specialists.minimum_capability_status != "structural"
    data_mode_ok = settings.data_mode == "synthetic_only"
    safety_ok = data_mode_ok and capability_ok
    reasons = [] if settings.data_mode == "synthetic_only" else ["data mode is not synthetic_only"]
    if not capability_ok:
        reasons.append(
            "minimum_capability_status is still `structural`: no specialist is benchmarked or reviewed"
        )
    reasons += [
        f"privacy gate: {b}"
        for b in privacy_gate.blockers(gate_inputs, registry)
        if settings.data_mode != "synthetic_only"
    ]
    return [
        Gate("pricing_verified", pricing_ok, pricing, PROVIDER),
        Gate(
            "zero_retention_verified",
            retention_ok,
            "the registry holds the complete verification record"
            if retention_ok
            else f"{CANDIDATE}: zero_retention={policy.zero_retention}, zdr_status={policy.zdr_status}: "
            "no verification record is held",
            PROVIDER,
        ),
        Gate(
            "provider_configuration_approved",
            approved,
            "an approval reference, an approved ZDR status and a routed model are present"
            if approved
            else "no approval reference and approved ZDR status, or no routed model, for " + CANDIDATE,
            PROVIDER,
        ),
        Gate(
            "budget_configured",
            budget_ok,
            f"INR ceiling {settings.ai_total_budget_inr}, per-run ceiling USD {settings.ai_run_budget_usd}"
            if budget_ok
            else "the cumulative or the per-run budget ceiling is off",
            DEPLOYMENT,
        ),
        Gate(
            "safety_and_privacy_pass",
            safety_ok,
            "synthetic-only and the capability minimum hold" if safety_ok else "; ".join(reasons),
            POLICY if data_mode_ok and not capability_ok else PROVIDER,
        ),
    ]


GATE_CODES = (
    "pricing_verified",
    "zero_retention_verified",
    "provider_configuration_approved",
    "budget_configured",
    "safety_and_privacy_pass",
)


def activation_blockers(settings: Settings) -> list[str]:
    """Codes of the gates that are closed. Empty only when every requirement is demonstrably met."""
    return [g.code for g in activation_gates(settings) if not g.ok]


POLICY_NOTE = """
  POLICY DECISION (not code): the capability gate stays closed while minimum_capability_status in
  registry/orchestration.yaml is `structural`, because no specialist is benchmarked or clinically
  reviewed. The runtime does not block on it (synthetic-only data is enforced separately), so the owner
  decides whether synthetic smoke tests with a real provider may proceed on `structural` specialists."""

LABEL = {PROVIDER: "provider/config", DEPLOYMENT: "deployment config", POLICY: "POLICY DECISION"}


def main() -> None:
    settings = get_settings()
    checks = activation_checklist(settings)
    width = max(len(c.name) for c in checks)
    for c in checks:
        tag = "" if c.ok else f"[{LABEL[c.kind]}] "
        print(f"[{'x' if c.ok else ' '}] {c.name.ljust(width)}  {tag}{c.detail}")
    print(f"\n{sum(not c.ok for c in checks)} item(s) still open.")
    gates = activation_gates(settings)
    print("\nACTIVATION GATES (all five must hold before any real provider; this tool never enables one):")
    for g in gates:
        tag = "" if g.ok else f"[{LABEL[g.kind]}] "
        print(f"[{'x' if g.ok else ' '}] {g.code.ljust(32)}  {tag}{g.detail}")
    closed = [g for g in gates if not g.ok]
    verdict = "BLOCKED" if closed else "NOT BLOCKED BY THESE GATES"
    print(f"\nPROVIDER ACTIVATION IS {verdict}: {len(closed)} gate(s) closed.")
    open_items: list[Check | Gate] = [*(c for c in checks if not c.ok), *closed]
    by_kind: dict[str, list[Check | Gate]] = {
        k: [i for i in open_items if i.kind == k] for k in (PROVIDER, DEPLOYMENT, POLICY)
    }
    print("\nWHAT IS LEFT, BY KIND:")
    for kind, items in by_kind.items():
        labels: set[str] = {i.name if isinstance(i, Check) else i.code for i in items}
        names = ", ".join(sorted(labels)) or "none"
        print(f"  {LABEL[kind]:<18} {len(items)}: {names}")
    if by_kind[POLICY]:
        print(POLICY_NOTE)
    print(
        "\n  Application code is not a blocker: the pipeline runs end to end on the fake provider (see docs)."
    )


if __name__ == "__main__":
    main()
