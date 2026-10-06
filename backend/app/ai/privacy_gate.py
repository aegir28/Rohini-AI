"""The structural privacy gate (ADR 0012): real patient data cannot be switched on by flipping one setting.

The prototype is synthetic-only (`data_mode=synthetic_only`, enforced again in the database). A future
real-data mode is allowed to exist as a *value* only because it is fail-closed: it is accepted only when EVERY
condition below holds, and the gate reports each one that does not. Nothing here claims zero retention: it
checks that the project HOLDS a verification record for the provider (`zero_retention: verified` with a
source, a check date and an approval reference, see registry/models.yaml) and that the whole configuration
around it is safe.

  1. (there is no policy switch: an unverified provider is refused in EVERY data mode. The one narrow
     exception is a
     provider the registry records as `synthetic_test_only`: it may run for SYNTHETIC data only, with the
     deployment's explicit opt-in, and never in this real-data check, where it counts as unverified);
  2. the active provider is a real provider whose retention status is strictly `verified` (the offline fake is
     `not_applicable` and never qualifies: it is not a real-data provider);
  3. every task has at least one candidate model, each candidate is verified, enabled and priced (a price is
     what the budget guard needs: unpriced models are refused at runtime, so none may be the only route);
  4. the cumulative budget guard is on, with its ledger on the system path.

`blockers()` returns codes, never text from a document. An empty list is the only thing that opens the gate.
"""

from dataclasses import dataclass

from app.ai.registry import ModelRegistry
from app.ai.types import AIConfigError

SYNTHETIC = "synthetic_only"
REAL = "real_data"


@dataclass(frozen=True, slots=True)
class GateInputs:
    data_mode: str
    provider: str
    total_budget_inr_positive: bool
    system_database_configured: bool


def blockers(inputs: GateInputs, registry: ModelRegistry) -> list[str]:
    """Every reason real data is NOT allowed. Empty only when all conditions hold. Always empty-checked as
    `not blockers(...)`, and always evaluated: an unknown data mode is itself a blocker."""
    if inputs.data_mode == SYNTHETIC:
        return []
    out: list[str] = []
    if inputs.data_mode != REAL:
        return ["unknown_data_mode"]
    if not registry.provider_policy(inputs.provider).strictly_verified:
        out.append("active_provider_not_verified")
    tasks = registry.task_names()
    if not tasks:
        out.append("no_task_routes")
    for task in tasks:
        chain = registry.candidates(task, inputs.provider, 2)
        if not chain:
            out.append(f"task_without_usable_model:{task}")
            continue
        for cand in chain:
            if not registry.provider_policy(cand.provider).strictly_verified:
                out.append(f"task_uses_unverified_provider:{task}")
            elif not cand.spec.priced:
                out.append(f"task_uses_unpriced_model:{task}")
    if not inputs.total_budget_inr_positive:
        out.append("budget_guard_disabled")
    if not inputs.system_database_configured:
        out.append("budget_ledger_unavailable")
    return sorted(set(out))


def require_open(inputs: GateInputs, registry: ModelRegistry) -> None:
    """Raise `AIConfigError("real_data_gate_closed")` unless the gate is open (synthetic mode always is)."""
    if blockers(inputs, registry):
        raise AIConfigError("real_data_gate_closed")


def require_permitted_provider(
    provider: str,
    registry: ModelRegistry,
    *,
    data_mode: str | None = None,
    synthetic_opt_in: bool = False,
) -> None:
    """Raise unless `provider` is the offline fake or verified in the registry. Applies in EVERY data mode.

    The one exception is a provider the registry records as `synthetic_test_only` (Gemini): it passes only in
    `synthetic_only` data mode AND with the deployment's explicit opt-in. Called without those two
    arguments it can
    never pass, so every caller that does not know about the exception keeps today's behaviour. A
    synthetic-test-only provider that does not pass raises `provider_synthetic_testing_only`, which says
    exactly
    that; any other unverified provider raises `provider_not_verified`."""
    policy = registry.provider_policy(provider)
    if policy.permitted_in(data_mode, synthetic_opt_in):
        return
    raise AIConfigError(
        "provider_synthetic_testing_only" if policy.synthetic_test_only else "provider_not_verified"
    )
