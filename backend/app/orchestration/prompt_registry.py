"""The prompt and rule registry (`registry/prompts.yaml`): inventory, contracts and pins for every prompt.

Each entry says what a prompt is for, what it reads, what it must return (a contract class in
`app.orchestration.contracts` or `app.schemas`) and the safety requirements it keeps. A `model_prompt` entry pins
the sha256 of its files, so editing a prompt without updating the registry (and bumping the version) is a failing
test, not a silent change. `problems()` is what the test and the CLI report.

    cd backend && .venv/bin/python -m app.orchestration.prompt_registry --hashes
"""

import hashlib
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, StringConstraints

from app.core.yamlfast import safe_load
from app.schemas.common import WireModel

ROOT = Path(__file__).resolve().parents[3]
REGISTRY_PATH = ROOT / "registry" / "prompts.yaml"
Nonblank = Annotated[str, StringConstraints(min_length=1)]


class PromptEntry(WireModel):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)

    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,63}$")]
    version: Annotated[int, Field(ge=1)]
    kind: Literal["model_prompt", "deterministic"]
    purpose: Nonblank
    files: Annotated[list[Nonblank], Field(min_length=1)]
    input_schema: Nonblank
    output_schema: Nonblank
    safety_requirements: Annotated[list[Nonblank], Field(min_length=1)]
    # sha256 over the files' contents (in the listed order); required for a model_prompt.
    sha256: str | None = None


class PromptRegistry(WireModel):
    version: int
    entries: Annotated[list[PromptEntry], Field(min_length=1)]

    def get(self, entry_id: str) -> PromptEntry:
        return next(e for e in self.entries if e.id == entry_id)


def load_registry(path: Path = REGISTRY_PATH) -> PromptRegistry:
    return PromptRegistry.model_validate(safe_load(path.read_text(encoding="utf-8")))


def fingerprint(entry: PromptEntry, root: Path = ROOT) -> str:
    digest = hashlib.sha256()
    for name in entry.files:
        digest.update(hashlib.sha256((root / name).read_bytes()).digest())
    return digest.hexdigest()


def _schema_exists(name: str) -> bool:
    from app.chat import contracts as chat_contracts
    from app.orchestration import contracts as orch
    from app.orchestration import image_evidence, interim_doctor
    from app.schemas import comparison, cross_review, routing

    wanted = name.split(" ")[0]
    return any(
        hasattr(module, wanted)
        for module in (
            orch,
            image_evidence,
            interim_doctor,
            comparison,
            cross_review,
            routing,
            chat_contracts,
        )
    )


def problems(registry: PromptRegistry, root: Path = ROOT) -> list[str]:
    out: list[str] = []
    ids = [e.id for e in registry.entries]
    out += [f"duplicate id: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for e in registry.entries:
        for name in e.files:
            if not (root / name).is_file():
                out.append(f"{e.id}: file missing: {name}")
        if not _schema_exists(e.output_schema):
            out.append(f"{e.id}: unknown output schema {e.output_schema}")
        if e.kind == "model_prompt":
            if e.sha256 is None:
                out.append(f"{e.id}: a model prompt must pin sha256")
            elif all((root / n).is_file() for n in e.files) and fingerprint(e, root) != e.sha256:
                out.append(
                    f"{e.id}: files changed but the registry pin did not (update sha256 and bump version)"
                )
    return out


def main(argv: list[str]) -> int:
    registry = load_registry()
    if "--hashes" in argv:
        for e in registry.entries:
            if e.kind == "model_prompt":
                print(f"{e.id}: {fingerprint(e)}")
        return 0
    found = problems(registry)
    print("\n".join(found) if found else f"ok: {len(registry.entries)} entries")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
