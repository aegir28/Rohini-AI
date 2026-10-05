"""Generic guardrails. They enforce structure (every selection explains itself, only allowed specialties),
never
clinical content."""

from collections.abc import Collection, Sequence

from app.agents.registry import SpecialtyRegistry
from app.router.contracts import Candidate, GuardrailOutcome, RouterInput

CAPABILITY_ORDER = {"structural": 0, "benchmarked": 1, "clinically_reviewed": 2}


def meets_minimum_capability(status: str, minimum: str) -> bool:
    """The one place capability statuses are compared (routing guardrail and execution-time check)."""
    return CAPABILITY_ORDER[status] >= CAPABILITY_ORDER[minimum]


class RequireReasonGuardrail:
    """Drops any candidate that does not say why it was chosen: an unexplained selection is not auditable."""

    name = "require_reason"

    def apply(self, candidates: Sequence[Candidate], routing_input: RouterInput) -> GuardrailOutcome:
        del routing_input
        kept = [c for c in candidates if c.reason.strip()]
        notes = [f"dropped {c.specialty}: no reason given" for c in candidates if not c.reason.strip()]
        return GuardrailOutcome(kept, notes)


class AllowedSpecialtiesGuardrail:
    """Restricts routing to an explicit allow-list (for example while only some agents are ready)."""

    name = "allowed_specialties"

    def __init__(self, allowed: Collection[str]) -> None:
        self._allowed = set(allowed)

    def apply(self, candidates: Sequence[Candidate], routing_input: RouterInput) -> GuardrailOutcome:
        del routing_input
        kept = [c for c in candidates if c.specialty in self._allowed]
        notes = [
            f"dropped {c.specialty}: not on the allow-list"
            for c in candidates
            if c.specialty not in self._allowed
        ]
        return GuardrailOutcome(kept, notes)


class MinimumCapabilityGuardrail:
    """Drops a specialist whose `capability_status` is below the configured minimum. The shipped minimum is
    `structural` (offline, synthetic use); raising it in registry/orchestration.yaml is how an operator
    makes sure
    specialists nobody has benchmarked or clinically reviewed cannot be consulted, with no code change."""

    name = "minimum_capability"

    def __init__(self, registry: SpecialtyRegistry, minimum: str) -> None:
        if minimum not in CAPABILITY_ORDER:
            raise ValueError("unknown capability status")
        self._registry = registry
        self._minimum_name = minimum

    def apply(self, candidates: Sequence[Candidate], routing_input: RouterInput) -> GuardrailOutcome:
        del routing_input
        kept, notes = [], []
        for c in candidates:
            if meets_minimum_capability(
                self._registry.spec(c.specialty).capability_status, self._minimum_name
            ):
                kept.append(c)
            else:
                notes.append(f"dropped {c.specialty}: capability status below {self._minimum_name}")
        return GuardrailOutcome(kept, notes)
