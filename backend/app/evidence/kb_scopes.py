"""Which parts of the medical knowledge base each specialist searches first (`registry/kb_scopes.yaml`)."""

from functools import lru_cache
from pathlib import Path

from app.core.yamlfast import safe_load

PATH = Path(__file__).resolve().parents[3] / "registry" / "kb_scopes.yaml"


@lru_cache(maxsize=1)
def _table() -> dict[str, list[str]]:
    data = safe_load(PATH.read_text(encoding="utf-8")) or {}
    return {k: [str(x) for x in v] for k, v in (data.get("specialists") or {}).items()}


def scopes_for(specialist: str) -> list[str]:
    """The library scopes (`kb_<prefix>`) for this specialist; [] when the registry has no entry for it."""
    return [f"kb_{p}" for p in _table().get(specialist, [])]


def specialists() -> set[str]:
    return set(_table())
