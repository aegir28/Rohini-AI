"""The curated synthetic reference library (`registry/evidence_library.yaml`) as citable passages."""

from pathlib import Path
from typing import Annotated

from pydantic import Field, StringConstraints

from app.core.yamlfast import safe_load
from app.schemas.common import ExternalSource, WireModel

LIBRARY_PATH = Path(__file__).resolve().parents[3] / "registry" / "evidence_library.yaml"
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_.-]{0,95}$")]
Scope = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,64}$")]


class LibrarySource(WireModel):
    id: Slug
    scope: Scope
    title: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    section: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    passages: Annotated[
        list[Annotated[str, StringConstraints(min_length=1, max_length=4000)]], Field(min_length=1)
    ]
    # Set for sources that do not come from the synthetic library itself (the specialist knowledge packs).
    publisher: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    licence: str | None = None
    year: Annotated[int, Field(ge=1900, le=2100)] | None = None


class Library(WireModel):
    version: int
    library_version: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    publisher: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    licence: str
    year: Annotated[int, Field(ge=1900, le=2100)]
    sources: Annotated[list[LibrarySource], Field(min_length=1)]


class Passage(WireModel):
    """One retrievable chunk: the citable source it becomes plus where it came from."""

    source_id: str
    chunk_index: Annotated[int, Field(ge=0)]
    scope: str
    external: ExternalSource


def chunk_id(source_id: str, chunk_index: int) -> str:
    return f"{source_id}#{chunk_index}"


def load_library(path: Path = LIBRARY_PATH, *, packs: bool = False) -> Library:
    """The library file; with `packs=True` also the specialist knowledge packs (registry/specialists) as
    `specialist_pack` sources, so they are embedded, retrieved and cited like any reference. `packs=False`
    is the file alone."""
    lib = Library.model_validate(safe_load(path.read_text(encoding="utf-8")))
    if packs:
        from app.casemodel import knowledge

        lib.sources.extend(LibrarySource.model_validate(s) for s in knowledge.library_sources())
        lib.library_version = f"{lib.library_version}+packs"
        from app.evidence import markdown_kb

        kb_sources = markdown_kb.library_sources()
        if kb_sources:  # the medical knowledge base (knowledge/medical): draft, cited like any reference
            lib.sources.extend(LibrarySource.model_validate(s) for s in kb_sources)
            lib.library_version = f"{lib.library_version}+kb{markdown_kb.kb_version()}"
    ids = [s.id for s in lib.sources]
    if len(set(ids)) != len(ids):
        raise ValueError("evidence_library: duplicate source id")
    return lib


def passages(lib: Library) -> list[Passage]:
    return [
        Passage(
            source_id=s.id,
            chunk_index=i,
            scope=s.scope,
            external=ExternalSource(
                id=chunk_id(s.id, i),
                title=s.title,
                publisher=s.publisher or lib.publisher,
                year=s.year or lib.year,
                licence=s.licence or lib.licence,
                section=s.section,
                snippet=text,
            ),
        )
        for s in lib.sources
        for i, text in enumerate(s.passages)
    ]
