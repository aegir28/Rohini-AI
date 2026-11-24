"""Doctor corrections become DRAFT regression cases through the existing feedback_to_regression pattern."""

import importlib.util
import json
from functools import partial
from pathlib import Path
from types import ModuleType

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "corrections_to_regression", SCRIPTS / "corrections_to_regression.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_correction_becomes_a_draft_case_and_lesson_without_touching_the_real_registries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = load()
    lessons = tmp_path / "lessons.yaml"
    lessons.write_text(
        "version: 1\nlessons:\n  - id: L020\n    case: X\n    applies_to: []\n    rule: x\n    enforced_by: y\n"
    )
    regs = tmp_path / "reg"
    regs.mkdir()
    monkeypatch.setattr(mod, "draft", partial(mod.draft, regressions=regs, lessons_file=lessons))
    export = tmp_path / "corrections.json"
    export.write_text(
        json.dumps(
            [
                {
                    "fact_kind": "medicine",
                    "label": "Metformin 500 mg",
                    "correction": "Metformin 850 mg",
                    "updated_at": "x",
                },
                {"fact_kind": "not_a_kind", "label": "x", "correction": "y"},  # skipped
                {"fact_kind": "result", "label": "HbA1c 7.9 %", "correction": ""},  # skipped: no correction
            ]
        )
    )
    assert mod.main(["--corrections", str(export)]) == 0
    cases = [p for p in regs.iterdir() if p.is_dir()]
    assert len(cases) == 1
    body = yaml.safe_load((cases[0] / "regression.yaml").read_text())
    assert body["draft"] is True and "Metformin 850 mg" in body["note_from_the_reporter"]
    assert body["lessons"] == ["L021"]
    assert "applies_to: []" in lessons.read_text()


def test_nothing_to_draft_is_not_an_error(tmp_path: Path) -> None:
    mod = load()
    export = tmp_path / "c.json"
    export.write_text("[]")
    assert mod.main(["--corrections", str(export)]) == 0
