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


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ok: bool
    detail: str


def activation_checklist(settings: Settings) -> list[Check]:
    checks: list[Check] = []
    real = settings.ai_provider == "openai"
    hint = "" if real else " (set openai for real calls)"
    checks.append(Check("provider", real, f"ai_provider={settings.ai_provider}{hint}"))
    has_key = settings.openai_api_key is not None
    checks.append(Check("api key", has_key, "ADVISORAI_OPENAI_API_KEY is " + ("set" if has_key else "empty")))
    try:
        registry = ModelRegistry.from_file(settings.ai_models_file)
        configured = registry.configured("openai")
        for tier in (1, 2, 3):
            ready = any(m.tier == tier for m in configured)
            detail = "configured" if ready else "placeholder: set a real model id"
            checks.append(Check(f"openai tier {tier} model", ready, detail))
        unpriced = [m.id for m in configured if not m.priced]
        if not configured:
            checks.append(Check("openai prices", False, "no model configured yet"))
        else:
            detail = "entered" if not unpriced else "not entered for " + ", ".join(unpriced)
            checks.append(Check("openai prices", not unpriced, detail))
    except AIConfigError as exc:
        checks.append(Check("model registry", False, exc.code))
    readiness = SpecialtyRegistry.from_file().readiness(PromptStore())
    ready_count = sum(not blockers for blockers in readiness.values())
    unwritten = sum("prompt_not_written" in blockers for blockers in readiness.values())
    checks.append(
        Check(
            "specialists ready",
            ready_count > 0,
            f"{ready_count} of {len(readiness)} registered are enabled with a written prompt; "
            f"{unwritten} lack a prompt",
        )
    )
    checks.append(Check("worker", settings.worker_enabled, f"worker_enabled={settings.worker_enabled}"))
    return checks


@dataclass(frozen=True, slots=True)
class Gate:
    code: str
    ok: bool
    detail: str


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
    safety_ok = settings.data_mode == "synthetic_only" and capability_ok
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
        Gate("pricing_verified", pricing_ok, pricing),
        Gate(
            "zero_retention_verified",
            retention_ok,
            "the registry holds the complete verification record"
            if retention_ok
            else f"{CANDIDATE}: zero_retention={policy.zero_retention}, zdr_status={policy.zdr_status}: "
            "no verification record is held",
        ),
        Gate(
            "provider_configuration_approved",
            approved,
            "an approval reference, an approved ZDR status and a routed model are present"
            if approved
            else "no approval reference and approved ZDR status, or no routed model, for " + CANDIDATE,
        ),
        Gate(
            "budget_configured",
            budget_ok,
            f"INR ceiling {settings.ai_total_budget_inr}, per-run ceiling USD {settings.ai_run_budget_usd}"
            if budget_ok
            else "the cumulative or the per-run budget ceiling is off",
        ),
        Gate(
            "safety_and_privacy_pass",
            safety_ok,
            "synthetic-only and the capability minimum hold" if safety_ok else "; ".join(reasons),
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


def main() -> None:
    settings = get_settings()
    checks = activation_checklist(settings)
    width = max(len(c.name) for c in checks)
    for c in checks:
        print(f"[{'x' if c.ok else ' '}] {c.name.ljust(width)}  {c.detail}")
    print(f"\n{sum(not c.ok for c in checks)} item(s) still open.")
    gates = activation_gates(settings)
    print("\nACTIVATION GATES (all five must hold before any real provider; this tool never enables one):")
    for g in gates:
        print(f"[{'x' if g.ok else ' '}] {g.code.ljust(32)}  {g.detail}")
    closed = [g for g in gates if not g.ok]
    verdict = "BLOCKED" if closed else "NOT BLOCKED BY THESE GATES"
    print(f"\nPROVIDER ACTIVATION IS {verdict}: {len(closed)} gate(s) closed.")


if __name__ == "__main__":
    main()
