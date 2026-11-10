"""Model registry: tier -> concrete model per provider, with prices. Loaded from `registry/models.yaml`.

The registry refuses rather than guesses: an unknown tier, a disabled model or a placeholder id raises
`GatewayError("model_not_configured")`. Money is integer micro-USD (1 USD = 1_000_000).
"""

import re
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from app.ai.types import AIConfigError, GatewayError, Usage
from app.core.yamlfast import safe_load

PLACEHOLDER_PREFIX = "REPLACE_ME"
MICROS = Decimal(1_000_000)


@dataclass(frozen=True, slots=True)
class LongContextPricing:
    """A second price tier for requests whose input exceeds a threshold. When `input_tokens` is MORE than
    `above_input_tokens`, the WHOLE request (input, cached, cache-write and output) is charged at these rates;
    at or below it the model's ordinary rates apply. Never a blend of the two."""

    above_input_tokens: int
    input_per_mtok_usd: Decimal
    output_per_mtok_usd: Decimal
    cached_input_per_mtok_usd: Decimal | None = None
    cache_write_per_mtok_usd: Decimal | None = None


@dataclass(frozen=True, slots=True)
class ModelSpec:
    id: str
    provider: str
    tier: int
    enabled: bool
    priced: bool
    input_per_mtok_usd: Decimal
    output_per_mtok_usd: Decimal
    max_output_tokens: int
    # Where the price comes from. For a real provider's model a price is accepted only with its source and the
    # date it was verified; otherwise the model is `priced: false` (unknown cost, refused by the budget
    # guard).
    currency: str = "USD"
    pricing_source: str | None = None
    pricing_verified_at: str | None = None
    # Optional prompt-cache prices (USD per 1M tokens). `None` means the model has none: every input token is
    # then plain input, exactly as before. A price is entered only from the provider's official page, like
    # the others.
    cached_input_per_mtok_usd: Decimal | None = None
    cache_write_per_mtok_usd: Decimal | None = None
    # Optional long-context tier (see `LongContextPricing`). `None` = one price for every request size.
    long_context: LongContextPricing | None = None

    def _rates(self, usage: Usage) -> tuple[Decimal, Decimal, Decimal | None, Decimal | None]:
        """(input, output, cached-input, cache-write) rates for THIS request: the long-context tier when the
        input is above its threshold, otherwise the ordinary rates."""
        tier = self.long_context
        if tier is not None and usage.input_tokens > tier.above_input_tokens:
            return (
                tier.input_per_mtok_usd,
                tier.output_per_mtok_usd,
                tier.cached_input_per_mtok_usd,
                tier.cache_write_per_mtok_usd,
            )
        return (
            self.input_per_mtok_usd,
            self.output_per_mtok_usd,
            self.cached_input_per_mtok_usd,
            self.cache_write_per_mtok_usd,
        )

    def cost_micro_usd(self, usage: Usage) -> int | None:
        """Integer micro-USD for this usage, or None when the model has no price entered yet.

        Plain input = input tokens - cached - cache-write, at the input price; cached tokens at the cached
        price and cache-write tokens at the cache-write price, each falling back to the input price when the
        model has no price for it; output at the output price. All of it at the rates of ONE tier, chosen by
        the request's total input tokens. `Usage` guarantees the parts never overlap or go negative."""
        if not self.priced:
            return None
        input_rate, output_rate, cached_rate, write_rate = self._rates(usage)
        cached = usage.cached_input_tokens if cached_rate is not None else 0
        written = usage.cache_write_tokens if write_rate is not None else 0
        plain = usage.input_tokens - cached - written
        usd = (
            Decimal(plain) * input_rate
            + Decimal(cached) * (cached_rate or Decimal(0))
            + Decimal(written) * (write_rate or Decimal(0))
            + Decimal(usage.output_tokens) * output_rate
        ) / MICROS
        return int((usd * MICROS).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    def worst_case_cost_micro_usd(self, usage: Usage) -> int | None:
        """An upper bound used BEFORE a call (reservations, per-call caps, an ambiguous call's cost): every
        input token is priced at the dearest input-side rate the model has in ANY tier, and output at the
        dearest output rate, so neither a dear cache write nor an input that turns out to cross the
        long-context threshold can make the estimate too low. Equal to `cost_micro_usd` for a model with a
        single tier and no cache price."""
        if not self.priced:
            return None
        zero = Decimal(0)
        rate = max(
            self.input_per_mtok_usd,
            self.cached_input_per_mtok_usd or zero,
            self.cache_write_per_mtok_usd or zero,
        )
        output_rate = self.output_per_mtok_usd
        if self.long_context is not None:
            tier = self.long_context
            rate = max(
                rate,
                tier.input_per_mtok_usd,
                tier.cached_input_per_mtok_usd or zero,
                tier.cache_write_per_mtok_usd or zero,
            )
            output_rate = max(output_rate, tier.output_per_mtok_usd)
        usd = (Decimal(usage.input_tokens) * rate + Decimal(usage.output_tokens) * output_rate) / MICROS
        return int((usd * MICROS).quantize(Decimal(1), rounding=ROUND_HALF_UP))


# What we KNOW about a provider data handling. Never "verified" on a document say-so: `verified` means the
# project holds a confirmation (an approved zero-retention agreement, or equivalent). `requestable` means the
# provider's official documentation says it is available on approval and we do not hold it yet.
# `synthetic_test_only` is a narrow, explicit exception recorded in this file by a person: the provider is NOT
# zero-retention and is NEVER verified (it can never carry real data), but it may be called for SYNTHETIC data
# when the deployment also opts in. See `ProviderPolicy.permitted_in`.
RETENTION_STATES = (
    "verified",
    "requestable",
    "unverified",
    "unsuitable",
    "not_applicable",
    "synthetic_test_only",
)
# The explicit verification record. EVERY value is "unverified" (or absent) until a person has the evidence;
# the registry refuses to load a provider marked `verified` unless all of these are at their verified value.
PRIVACY_STATUSES = ("unverified", "verified")
RETENTION_STATUSES = ("unverified", "default_retention_documented", "zero_retention_verified")
TRAINING_STATUSES = ("unverified", "no_training_verified", "training_possible")
ZDR_STATUSES = ("unverified", "not_available", "requestable", "approved")


@dataclass(frozen=True, slots=True)
class ProviderPolicy:
    name: str
    zero_retention: str = "unverified"
    source: str = ""
    checked_on: str = ""
    notes: str = ""
    # For `verified` only: who/what confirmed it (an agreement reference). A bare "verified" with no
    # evidence is refused when the registry is loaded, so the state cannot be flipped by editing one word.
    approval_reference: str = ""
    privacy_status: str = "unverified"
    retention_status: str = "unverified"
    training_status: str = "unverified"
    zdr_status: str = "unverified"
    verification_source: str = ""
    verified_at: str = ""

    @property
    def strictly_verified(self) -> bool:
        """The project holds a confirmation for this provider. `not_applicable` (the offline fake) is NOT
        verified: it sends nothing anywhere, so it can never be the provider for real data."""
        return self.zero_retention == "verified"

    @property
    def synthetic_test_only(self) -> bool:
        """Recorded as usable for synthetic-data testing only. This is NOT verification and never
        qualifies for
        real data: `strictly_verified` stays False."""
        return self.zero_retention == "synthetic_test_only"

    def permitted_in(self, data_mode: str | None, synthetic_opt_in: bool) -> bool:
        """May a call be sent to this provider in this configuration? A verified provider or the offline fake:
        yes. A `synthetic_test_only` provider: only in `synthetic_only` data mode AND with the
        deployment's explicit
        opt-in. Anything else (an unknown data mode, no opt-in, an unverified provider): no."""
        if self.permitted:
            return True
        return self.synthetic_test_only and data_mode == "synthetic_only" and synthetic_opt_in

    @property
    def permitted(self) -> bool:
        """May a call be sent to this provider at all? Only the offline fake (`not_applicable`: nothing leaves
        the process) or a provider whose retention status the project HOLDS as verified. There is no
        "synthetic data, so unverified is fine" mode: that shortcut was removed. The one narrow exception is a
        `synthetic_test_only` provider, which is NOT permitted here: see `permitted_in`."""
        return self.zero_retention in ("verified", "not_applicable")


@dataclass(frozen=True, slots=True)
class ChainEntry:
    """One candidate in a task's ordered fallback chain: a provider tier, or an explicit model id."""

    provider: str | None = None
    tier: int | None = None
    model: str | None = None


# Which gateway tasks each deployment ROLE (`LLM_MODEL_<ROLE>`) decides. FINAL is the reviewer/report model.
ROLE_TASKS: dict[str, tuple[str, ...]] = {
    "FINAL": ("review", "report", "second_opinion"),
    "EXTRACT": ("extraction", "verification", "questions"),
    "VISION": ("image_analysis",),
    "SPECIALIST": ("specialist",),
    "ROUTER": ("routing_assist",),
    "CHALLENGER": ("challenge",),
}


@dataclass(frozen=True, slots=True)
class Candidate:
    provider: str
    spec: "ModelSpec"


class ModelRegistry:
    def __init__(
        self,
        models: dict[str, ModelSpec],
        routes: dict[str, dict[int, str]],
        *,
        providers: dict[str, ProviderPolicy] | None = None,
        tasks: dict[str, list[ChainEntry]] | None = None,
    ) -> None:
        self._models = models
        self._routes = routes
        self._providers = providers or {}
        self._tasks = tasks or {}

    @classmethod
    def from_file(cls, path: Path) -> "ModelRegistry":
        try:
            raw: dict[str, Any] = safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise AIConfigError("model_registry_unreadable") from exc
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ModelRegistry":
        try:
            models = {
                str(mid): ModelSpec(
                    id=str(mid),
                    provider=str(spec["provider"]),
                    tier=0,
                    enabled=bool(spec["enabled"]),
                    priced=bool(spec["priced"]),
                    input_per_mtok_usd=Decimal(str(spec["input_per_mtok_usd"])),
                    output_per_mtok_usd=Decimal(str(spec["output_per_mtok_usd"])),
                    max_output_tokens=int(spec["max_output_tokens"]),
                    currency=_currency(spec.get("pricing")),
                    pricing_source=_opt_str((spec.get("pricing") or {}).get("pricing_source")),
                    pricing_verified_at=_opt_str((spec.get("pricing") or {}).get("verified_at")),
                    cached_input_per_mtok_usd=_opt_decimal(spec.get("cached_input_per_mtok_usd")),
                    cache_write_per_mtok_usd=_opt_decimal(spec.get("cache_write_per_mtok_usd")),
                    long_context=_long_context(spec.get("long_context")),
                )
                for mid, spec in raw["models"].items()
            }
            routes = {
                str(provider): {int(tier): str(mid) for tier, mid in tiers.items()}
                for provider, tiers in raw["routes"].items()
            }
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise AIConfigError("model_registry_invalid") from exc
        for provider, tiers in routes.items():
            for tier, mid in tiers.items():
                if mid not in models:
                    raise AIConfigError("model_registry_invalid")
                if models[mid].provider != provider:
                    raise AIConfigError("model_registry_invalid")
                models[mid] = _with_tier(models[mid], tier)
        providers, tasks = _parse_policy(raw, models, routes)
        _check_models_against_providers(models, providers)
        return cls(models, routes, providers=providers, tasks=tasks)

    def resolve(self, provider: str, tier: int) -> ModelSpec:
        mid = self._routes.get(provider, {}).get(tier)
        spec = self._models.get(mid) if mid else None
        if spec is None or not spec.enabled or spec.id.startswith(PLACEHOLDER_PREFIX):
            raise GatewayError("model_not_configured")
        return spec

    def provider_policy(self, provider: str) -> ProviderPolicy:
        """Unlisted providers are `unverified`: nothing is assumed about their data handling."""
        return self._providers.get(provider, ProviderPolicy(provider))

    def has_task(self, task: str) -> bool:
        return task in self._tasks

    def task_names(self) -> list[str]:
        return sorted(self._tasks)

    def candidates(self, task: str, default_provider: str, default_tier: int) -> list[Candidate]:
        """The ordered models to try for a task. A task without a chain is the single (provider, tier) route.
        Entries whose model is disabled, a placeholder or unknown are skipped here, never guessed."""
        entries = self._tasks.get(task) or [ChainEntry(provider=default_provider, tier=default_tier)]
        out: list[Candidate] = []
        for entry in entries:
            if entry.model is not None:
                spec = self._models.get(entry.model)
                if spec is not None and spec.enabled and not spec.id.startswith(PLACEHOLDER_PREFIX):
                    out.append(Candidate(spec.provider, spec))
            elif entry.tier is not None:
                provider = entry.provider or default_provider  # no provider named: the active one
                spec = self._try(provider, entry.tier)
                if spec is not None:
                    out.append(Candidate(provider, spec))
        return out

    def has_chain(self, task: str) -> bool:
        """True when the deployment named a model for this task (not the default tier route)."""
        return bool(self._tasks.get(task))

    def get(self, model_id: str) -> ModelSpec | None:
        return self._models.get(model_id)

    def with_role_models(self, roles: dict[str, str | None], default_provider: str) -> "ModelRegistry":
        """A registry whose tasks use the model ids the deployment names per ROLE (`LLM_MODEL_*`).

        `roles` maps a role (FINAL, EXTRACT, VISION, SPECIALIST, ROUTER) to a model id or None (keep the
        registry's route). An id must be a model this registry knows, enabled, and served by the active
        provider; anything else is a configuration error at startup, never a silent fallback."""
        tasks = dict(self._tasks)
        for role, model_id in roles.items():
            if not model_id:
                continue
            if role not in ROLE_TASKS:
                raise AIConfigError("llm_model_role_unknown")
            spec = self._models.get(model_id)
            if spec is None or not spec.enabled or spec.id.startswith(PLACEHOLDER_PREFIX):
                raise AIConfigError(f"llm_model_{role.lower()}_not_available")
            if spec.provider != default_provider:
                raise AIConfigError(f"llm_model_{role.lower()}_wrong_provider")
            for task in ROLE_TASKS[role]:
                tasks[task] = [ChainEntry(model=model_id)]
        challenger, specialist = roles.get("CHALLENGER"), roles.get("SPECIALIST")
        if challenger and specialist and challenger == specialist:
            raise AIConfigError("llm_model_challenger_same_as_specialist")
        return ModelRegistry(self._models, self._routes, providers=self._providers, tasks=tasks)

    def configured(self, provider: str) -> list[ModelSpec]:
        return [
            s for t in sorted(self._routes.get(provider, {})) if (s := self._try(provider, t)) is not None
        ]

    def _try(self, provider: str, tier: int) -> ModelSpec | None:
        try:
            return self.resolve(provider, tier)
        except GatewayError:
            return None


def _with_tier(spec: ModelSpec, tier: int) -> ModelSpec:
    return replace(spec, tier=tier)


def _parse_policy(
    raw: dict[str, Any], models: dict[str, ModelSpec], routes: dict[str, dict[int, str]]
) -> tuple[dict[str, ProviderPolicy], dict[str, list[ChainEntry]]]:
    try:
        providers: dict[str, ProviderPolicy] = {}
        for name, entry in (raw.get("providers") or {}).items():
            handling = entry.get("data_handling", {})
            state = str(handling.get("zero_retention", "unverified"))
            if state not in RETENTION_STATES:
                raise AIConfigError("model_registry_invalid")
            policy = ProviderPolicy(
                name=str(name),
                zero_retention=state,
                source=str(handling.get("source") or ""),
                checked_on=str(handling.get("checked_on") or ""),
                notes=str(handling.get("notes") or ""),
                approval_reference=str(handling.get("approval_reference") or ""),
                privacy_status=str(handling.get("privacy_status", "unverified")),
                retention_status=str(handling.get("retention_status", "unverified")),
                training_status=str(handling.get("training_status", "unverified")),
                zdr_status=str(handling.get("zdr_status", "unverified")),
                verification_source=str(handling.get("verification_source") or ""),
                verified_at=str(handling.get("verified_at") or ""),
            )
            if (
                policy.privacy_status not in PRIVACY_STATUSES
                or policy.retention_status not in RETENTION_STATUSES
                or policy.training_status not in TRAINING_STATUSES
                or policy.zdr_status not in ZDR_STATUSES
            ):
                raise AIConfigError("model_registry_invalid")
            if state == "verified" and not _evidence_complete(policy):
                # `verified` is a claim about documents the project holds: ALL of the evidence must be named.
                raise AIConfigError("model_registry_invalid")
            providers[str(name)] = policy
        tasks: dict[str, list[ChainEntry]] = {}
        for task, chain in (raw.get("tasks") or {}).items():
            entries = []
            for item in chain:
                if "model" in item:
                    if str(item["model"]) not in models:
                        raise AIConfigError("model_registry_invalid")
                    entries.append(ChainEntry(model=str(item["model"])))
                else:
                    tier = int(item["tier"])
                    provider = str(item["provider"]) if "provider" in item else None
                    if provider is not None and tier not in routes.get(provider, {}):
                        raise AIConfigError("model_registry_invalid")
                    entries.append(ChainEntry(provider=provider, tier=tier))
            if not entries:
                raise AIConfigError("model_registry_invalid")
            tasks[str(task)] = entries
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise AIConfigError("model_registry_invalid") from exc
    return providers, tasks


_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _currency(pricing: object) -> str:
    """ "USD" when the model has no `pricing` block (offline fixtures); otherwise exactly what the record says
    (empty when unverified): a currency is never assumed for a real provider's price."""
    if not isinstance(pricing, dict):
        return "USD"
    value = pricing.get("currency")
    return "" if value is None else str(value)


def _opt_decimal(value: object) -> Decimal | None:
    """An optional price: absent or null is None; anything else must be a finite, non-negative number."""
    if value is None:
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("price is not a number") from exc
    if not number.is_finite() or number < 0:
        raise ValueError("price must be a finite, non-negative number")
    return number


def _long_context(value: object) -> LongContextPricing | None:
    """The optional `long_context` block: a positive integer threshold and finite prices > 0."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("long_context must be a mapping")
    threshold = value["above_input_tokens"]
    if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold <= 0:
        raise ValueError("above_input_tokens must be a positive integer")
    input_rate, output_rate = (
        _opt_decimal(value["input_per_mtok_usd"]),
        _opt_decimal(value["output_per_mtok_usd"]),
    )
    if input_rate is None or output_rate is None:
        raise ValueError("long_context needs an input and an output price")
    return LongContextPricing(
        above_input_tokens=threshold,
        input_per_mtok_usd=input_rate,
        output_per_mtok_usd=output_rate,
        cached_input_per_mtok_usd=_opt_decimal(value.get("cached_input_per_mtok_usd")),
        cache_write_per_mtok_usd=_opt_decimal(value.get("cache_write_per_mtok_usd")),
    )


def _opt_str(value: object) -> str | None:
    return None if value is None else str(value)


def _https(value: str | None) -> bool:
    return bool(value) and str(value).startswith("https://")


def _evidence_complete(policy: ProviderPolicy) -> bool:
    """What `zero_retention: verified` needs: every status at its verified value, an official https source, a
    verification date and an approval reference. Nothing here is ever filled in by guesswork."""
    return (
        policy.privacy_status == "verified"
        and policy.retention_status == "zero_retention_verified"
        and policy.training_status == "no_training_verified"
        and policy.zdr_status == "approved"
        and _https(policy.verification_source)
        and bool(_DATE.match(policy.verified_at))
        and bool(policy.approval_reference.strip())
    )


def _long_context_is_sound(spec: ModelSpec) -> bool:
    """A long-context tier belongs to a priced model, has only positive prices, defines a cache price wherever
    the ordinary tier does, and is never CHEAPER than the ordinary tier (a typo that cheapened large requests
    would under-count spend)."""
    tier = spec.long_context
    if tier is None or not spec.priced:
        return False
    pairs = [
        (spec.input_per_mtok_usd, tier.input_per_mtok_usd),
        (spec.output_per_mtok_usd, tier.output_per_mtok_usd),
    ]
    for base, long in (
        (spec.cached_input_per_mtok_usd, tier.cached_input_per_mtok_usd),
        (spec.cache_write_per_mtok_usd, tier.cache_write_per_mtok_usd),
    ):
        if base is not None and long is None:
            return False
        if long is not None and base is None:
            return False
        if base is not None and long is not None:
            pairs.append((base, long))
    return all(long > 0 and long >= base for base, long in pairs)


def _check_models_against_providers(
    models: dict[str, ModelSpec], providers: dict[str, ProviderPolicy]
) -> None:
    """Cross-checks that make a bad registry unloadable instead of merely refused at call time."""
    for spec in models.values():
        provider = providers.get(spec.provider, ProviderPolicy(spec.provider))
        offline = provider.zero_retention == "not_applicable"
        cache_prices = (spec.cached_input_per_mtok_usd, spec.cache_write_per_mtok_usd)
        if spec.priced and (spec.input_per_mtok_usd <= 0 or spec.output_per_mtok_usd <= 0):
            raise AIConfigError("model_registry_invalid")  # a zero price is not a price
        if spec.priced and any(p is not None and p <= 0 for p in cache_prices):
            raise AIConfigError("model_registry_invalid")  # same for a cache price that is entered
        if not spec.priced and any(p is not None for p in cache_prices):
            raise AIConfigError("model_registry_invalid")  # an unpriced model carries no guessed number
        if spec.long_context is not None and not _long_context_is_sound(spec):
            raise AIConfigError("model_registry_invalid")
        if spec.priced and spec.currency != "USD":
            raise AIConfigError("model_registry_invalid")  # the guard works in USD; no silent conversion
        if offline:
            continue
        if spec.priced and not (_https(spec.pricing_source) and _DATE.match(spec.pricing_verified_at or "")):
            raise AIConfigError("model_registry_invalid")  # a real provider's price needs source + date
        if not spec.priced and (spec.input_per_mtok_usd != 0 or spec.output_per_mtok_usd != 0):
            raise AIConfigError("model_registry_invalid")  # an unpriced model carries no guessed number
        if spec.enabled and not (provider.strictly_verified or provider.synthetic_test_only):
            raise AIConfigError("model_registry_invalid")  # no enabled model for an unverified provider
