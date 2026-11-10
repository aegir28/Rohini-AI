"""Catalogs the specialist registry refers to: tool permissions and evidence scopes.

Both are configuration (registry/tools.yaml, registry/evidence_scopes.yaml), validated here and cross-checked
against every specialist entry by `SpecialtyRegistry`, so a typo in an entry is a load error, not a silent
no-op.
Neither catalog is an implementation: they name what an agent may be permitted to use, and say honestly
whether
anything stands behind the name.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml
from pydantic import ValidationError

from app.core.yamlfast import safe_load
from app.schemas.common import NonEmpty, WireModel

REGISTRY_DIR = Path(__file__).resolve().parents[3] / "registry"
TOOLS_FILE = REGISTRY_DIR / "tools.yaml"
SCOPES_FILE = REGISTRY_DIR / "evidence_scopes.yaml"


class CatalogError(Exception):
    """catalog_invalid. The message is a fixed code."""


class ToolEntry(WireModel):
    description: NonEmpty
    status: Literal["declared_not_implemented", "implemented"]


class ScopeEntry(WireModel):
    description: NonEmpty
    # `no_corpus`: no external reference corpus is connected for this scope, so an agent using it can cite
    # only the
    # patient's own record. Never describe such a scope as "guidelines consulted".
    status: Literal["no_corpus", "corpus_connected"]


@dataclass(frozen=True, slots=True)
class Catalogs:
    tools: dict[str, ToolEntry]
    evidence_scopes: dict[str, ScopeEntry]

    @classmethod
    def from_files(cls, tools: Path = TOOLS_FILE, scopes: Path = SCOPES_FILE) -> "Catalogs":
        try:
            raw_tools = safe_load(tools.read_text(encoding="utf-8"))
            raw_scopes = safe_load(scopes.read_text(encoding="utf-8"))
            if raw_tools["version"] != 1 or raw_scopes["version"] != 1:
                raise CatalogError("catalog_invalid")
            return cls(
                {k: ToolEntry.model_validate(v) for k, v in raw_tools["tools"].items()},
                {k: ScopeEntry.model_validate(v) for k, v in raw_scopes["evidence_scopes"].items()},
            )
        except CatalogError:
            raise
        except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError, ValidationError) as exc:
            raise CatalogError("catalog_invalid") from exc
