"""Orchestration prompts: version-controlled files in `prompts/`, loaded by name, hashed for observability.

A prompt's `name_vN.md` file is the single source; its sha256 is what usage and audit records carry as the
prompt version, so any answer can be tied to the exact text that produced it. Placeholders are refused.
"""

import hashlib
import os
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "prompts"


class PromptError(Exception):
    """prompt_missing or prompt_empty. The message is a fixed code."""


@dataclass(frozen=True, slots=True)
class OrchPrompt:
    name: str
    version: int
    text: str
    sha256: str

    @property
    def id(self) -> str:
        return f"{self.name}_v{self.version}@{self.sha256[:8]}"


SPECIALIST_BASE_VERSIONS = (4, 5)


def specialist_base_version() -> int:
    """The shared specialist rules in use: v5 (possibilities as rule-out questions, structured triage) by default;
    ADVISORAI_SPECIALIST_PROMPT_VERSION=4 keeps the previous rules, so the bench can compare the two."""
    raw = os.environ.get("ADVISORAI_SPECIALIST_PROMPT_VERSION", "5").strip()
    version = int(raw) if raw.isdigit() else -1
    if version not in SPECIALIST_BASE_VERSIONS:
        raise PromptError("prompt_missing")
    return version


@lru_cache(maxsize=64)
def load(name: str, version: int = 1) -> OrchPrompt:
    try:
        text = (ROOT / f"{name}_v{version}.md").read_text(encoding="utf-8")
    except OSError as exc:
        raise PromptError("prompt_missing") from exc
    if not text.strip() or text.lstrip().startswith("<!-- PLACEHOLDER"):
        raise PromptError("prompt_empty")
    return OrchPrompt(name, version, text.strip(), hashlib.sha256(text.encode()).hexdigest())


def specialist_prompt(
    focus: str,
    *,
    medication: bool,
    specialty_text: str = "",
    context: Sequence[str] = (),
    safety_rules: Sequence[str] = (),
) -> OrchPrompt:
    """The shared specialist base with the registry's focus filled in (+ the medicine addendum), then the
    specialty's own guidance, the case sections it most needs and its specialty-specific limits. Everything after
    the base only ADDS: the shared rules above are never replaced."""
    base = load("specialist_base", specialist_base_version())
    text = base.text.replace("{{focus}}", focus.strip())
    if medication:
        text = f"{text}\n\n{load('medication_addendum').text}"
    if specialty_text.strip():
        text = f"{text}\n\nYour specialty guidance (it adds to the rules above and never replaces them):\n\n{specialty_text.strip()}"
    if context:
        text = f"{text}\n\nParts of the case you most need: {', '.join(context)}. If one is missing, say so as missing information."
    if safety_rules:
        text = f"{text}\n\nLimits specific to your perspective:\n" + "\n".join(f"- {r}" for r in safety_rules)
    return OrchPrompt("specialist", base.version, text, hashlib.sha256(text.encode()).hexdigest())


SHARED_FOCUS = "the specialty named under <<YOUR SPECIALTY AND LIMITS>> at the end of this message"


def specialist_prompt_parts(
    focus: str,
    *,
    medication: bool,
    specialty_text: str = "",
    context: Sequence[str] = (),
    safety_rules: Sequence[str] = (),
) -> tuple[str, str]:
    """The same prompt as `specialist_prompt`, split for the provider's prompt cache: (shared, specialist_part).

    `shared` is identical for all 51 specialists (the shared rules), so it can sit at the very start of every request;
    `specialist_part` is everything that differs (the focus, the medicine addendum, the specialty guidance, the case
    parts it needs, its limits) and goes LAST. Nothing is dropped: shared + specialist_part carries every rule."""
    base = load("specialist_base", specialist_base_version())
    shared = base.text.replace("{{focus}}", SHARED_FOCUS)
    parts = [f"Your perspective: {focus.strip()}"]
    if medication:
        parts.append(load("medication_addendum").text)
    if specialty_text.strip():
        parts.append(
            "Your specialty guidance (it adds to the rules above and never replaces them):\n\n"
            + specialty_text.strip()
        )
    if context:
        parts.append(
            f"Parts of the case you most need: {', '.join(context)}. If one is missing, say so as missing information."
        )
    if safety_rules:
        parts.append("Limits specific to your perspective:\n" + "\n".join(f"- {r}" for r in safety_rules))
    return shared, "\n\n".join(parts)
