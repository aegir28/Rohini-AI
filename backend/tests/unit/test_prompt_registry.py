"""The prompt registry: complete, pinned, contract-checked and safety-annotated."""

import shutil
from pathlib import Path

import pytest

from app.orchestration import prompt_registry as pr

REQUIRED = {
    "router",
    "general_medicine",
    "cardiology",
    "neurology",
    "orthopedics",
    "medication_safety",
    "cross_review",
    "evidence_verifier",
    "clinical_reviewer",
    "report_generator",
    "question_generator",
    "second_opinion_comparator",
}


def test_the_registry_is_sound() -> None:
    assert pr.problems(pr.load_registry()) == []


def test_every_required_prompt_is_inventoried_with_its_contract_and_safety_requirements() -> None:
    registry = pr.load_registry()
    assert {e.id for e in registry.entries} >= REQUIRED
    for e in registry.entries:
        assert e.purpose and e.input_schema and e.output_schema and e.safety_requirements, e.id
        assert e.version >= 1


def test_model_prompts_are_pinned_and_deterministic_entries_say_so() -> None:
    registry = pr.load_registry()
    assert all(e.sha256 for e in registry.entries if e.kind == "model_prompt")
    assert (
        registry.get("router").kind == "deterministic"
        and registry.get("cross_review").kind == "deterministic"
    )


def test_every_model_prompt_keeps_the_non_directive_stance() -> None:
    markers = ("not a doctor", "never", "do not", "no diagnosis", "does not")
    for e in pr.load_registry().entries:
        if e.kind != "model_prompt":
            continue
        text = "\n".join((pr.ROOT / f).read_text(encoding="utf-8") for f in e.files).casefold()
        assert any(m in text for m in markers), e.id


def test_editing_a_prompt_without_updating_the_pin_is_caught(tmp_path: Path) -> None:
    registry = pr.load_registry()
    for e in registry.entries:
        for name in e.files:
            target = tmp_path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(pr.ROOT / name, target)
    victim = registry.get("question_generator")
    edited = tmp_path / victim.files[0]
    edited.write_text(edited.read_text(encoding="utf-8") + "\nAdd a sentence.", encoding="utf-8")
    found = pr.problems(registry, tmp_path)
    assert any(p.startswith("question_generator: files changed") for p in found)


def test_a_missing_file_or_unknown_schema_is_reported(tmp_path: Path) -> None:
    registry = pr.load_registry()
    assert any("file missing" in p for p in pr.problems(registry, tmp_path))
    bad = registry.model_copy(deep=True)
    bad.entries[0].output_schema = "NoSuchContract"
    assert any("unknown output schema" in p for p in pr.problems(bad))


def test_the_command_line_reports_ok() -> None:
    assert pr.main([]) == 0
    with pytest.raises(StopIteration):
        pr.load_registry().get("nonexistent")
