"""Specialty registry: which agents exist, their metadata, and which are enabled. Config-driven
(`registry/agents.yaml`); an agent implementation is attached by whoever writes it."""

from collections.abc import Collection
from pathlib import Path

import yaml

from app.agents.catalogs import CatalogError, Catalogs
from app.agents.contracts import AgentSpec, SpecialtyAgent
from app.agents.prompts import PromptStore

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "registry" / "agents.yaml"
# The generalist pipeline mode (SEVOAI_SPECIALIST_PLAN=generalist): three broad passes, not the 51.
GENERALIST_FILE = DEFAULT_FILE.parent / "generalists.yaml"


def registry_file(plan: str) -> Path:
    """The registry a deployment runs with: the generalists for `generalist`, else the 51 specialists."""
    return GENERALIST_FILE if plan == "generalist" else DEFAULT_FILE


class RegistryError(Exception):
    """Fixed-code error: agent_registry_invalid, agent_unknown, agent_duplicate, agent_disabled."""


MAX_REGISTRY_SIZE = 2000
REGISTRY_VERSION = 2


class SpecialtyRegistry:
    def __init__(self, specs: list[AgentSpec], catalogs: Catalogs | None = None) -> None:
        if len(specs) > MAX_REGISTRY_SIZE:
            raise RegistryError("agent_registry_invalid")
        self._specs: dict[str, AgentSpec] = {}
        for spec in specs:
            if spec.id in self._specs:
                raise RegistryError("agent_duplicate")
            self._specs[spec.id] = spec
        self._validate_hierarchy()
        self._catalogs = catalogs
        if catalogs is not None:
            self._validate_catalog_references(catalogs)
        self._agents: dict[str, SpecialtyAgent] = {}

    def _validate_catalog_references(self, catalogs: Catalogs) -> None:
        """Every tool permission and evidence scope an entry names exists in its catalog (a typo fails)."""
        for spec in self._specs.values():
            if any(tool not in catalogs.tools for tool in spec.tools):
                raise RegistryError("agent_tool_unknown")
            if any(scope not in catalogs.evidence_scopes for scope in spec.evidence_scopes):
                raise RegistryError("agent_scope_unknown")
            if len(set(spec.tools)) != len(spec.tools) or len(set(spec.evidence_scopes)) != len(
                spec.evidence_scopes
            ):
                raise RegistryError("agent_registry_invalid")

    def _validate_hierarchy(self) -> None:
        """A sub-specialty names a registered parent; the tree has no cycles and no sub-sub-specialties."""
        for spec in self._specs.values():
            if spec.kind == "subspecialty":
                parent = self._specs.get(spec.parent or "")
                if parent is None or parent.kind != "specialty":
                    raise RegistryError("agent_parent_invalid")
            elif spec.parent is not None:
                raise RegistryError("agent_parent_invalid")
            if spec.prompt_mode == "shared" and not spec.focus.strip():
                raise RegistryError("agent_focus_missing")

    @classmethod
    def from_file(cls, path: Path = DEFAULT_FILE) -> "SpecialtyRegistry":
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            if raw.get("version") != REGISTRY_VERSION:
                raise RegistryError("agent_registry_invalid")
            tools, scopes = path.parent / "tools.yaml", path.parent / "evidence_scopes.yaml"
            # The catalogs sit beside the registry file. If a (test) registry has none, references are
            # unchecked;
            # the shipped registry always has them, and a test pins that it is validated against them.
            catalogs = Catalogs.from_files(tools, scopes) if tools.exists() and scopes.exists() else None
            return cls([AgentSpec.model_validate(entry) for entry in raw["agents"]], catalogs)
        except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError, CatalogError) as exc:
            raise RegistryError("agent_registry_invalid") from exc

    def unknown_signals(self, known: Collection[str]) -> list[str]:
        """Signals named by a trigger or `all_of` that the vocabulary does not define. A trigger on a
        signal nobody can produce would never fire, so an operator should hear about it at startup."""
        used = {t.signal for s in self._specs.values() for t in s.triggers}
        used |= {a for s in self._specs.values() for t in s.triggers for a in t.all_of}
        return sorted(used - set(known))

    @property
    def catalogs(self) -> Catalogs | None:
        return self._catalogs

    def with_enabled(self, ids: set[str] | None = None) -> "SpecialtyRegistry":
        """A copy with exactly `ids` enabled (all of them when None). Used by tests and local rigs; the
        registry file itself decides what is enabled in a deployment."""
        return SpecialtyRegistry(
            [s.model_copy(update={"enabled": ids is None or s.id in ids}) for s in self._specs.values()],
            self._catalogs,
        )

    def spec(self, specialty: str) -> AgentSpec:
        try:
            return self._specs[specialty]
        except KeyError:
            raise RegistryError("agent_unknown") from None

    def specs(self) -> list[AgentSpec]:
        return list(self._specs.values())

    def children(self, parent: str) -> list[AgentSpec]:
        return [s for s in self._specs.values() if s.parent == parent]

    def is_enabled(self, specialty: str) -> bool:
        spec = self._specs.get(specialty)
        return bool(spec and spec.enabled)

    def enabled_ids(self) -> list[str]:
        return [s.id for s in self._specs.values() if s.enabled]

    def attach(self, agent: SpecialtyAgent) -> None:
        """Attach the implementation for a registered specialty."""
        self.spec(agent.spec.id)  # must be registered
        self._agents[agent.spec.id] = agent

    def agent(self, specialty: str) -> SpecialtyAgent:
        if not self.is_enabled(specialty):
            raise RegistryError("agent_disabled")
        try:
            return self._agents[specialty]
        except KeyError:
            raise RegistryError("agent_unknown") from None

    def readiness(self, prompts: PromptStore, ids: list[str] | None = None) -> dict[str, list[str]]:
        """What still blocks each specialty (all registered ones unless `ids` is given) from running:
        missing from the registry, disabled, no prompt written. Empty list = ready."""
        report: dict[str, list[str]] = {}
        for sid in ids if ids is not None else list(self._specs):
            spec = self._specs.get(sid)
            if spec is None:
                report[sid] = ["not_registered"]
                continue
            blockers = []
            if not spec.enabled:
                blockers.append("disabled")
            if spec.prompt_mode == "file" and not prompts.is_written(sid, spec.prompt_version):
                blockers.append("prompt_not_written")
            report[sid] = blockers
        return report
