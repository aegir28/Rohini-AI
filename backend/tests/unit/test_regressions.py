"""The regression library (evals/regressions): every reported bad output, kept with what must appear and what must
never appear. CI runs these on every pull request and one failure blocks the merge."""

from pathlib import Path

import pytest
import yaml

from app.casemodel import regress
from app.casemodel.lessons import load_lessons, prompt_block

CASES = regress.case_dirs()


def test_the_library_holds_the_reported_cases() -> None:
    ids = {regress.load(d)["id"] for d in CASES}
    assert {"SEVO-REG-ACC-001", "SEVO-REG-FEVER-001"} <= ids


@pytest.mark.parametrize("case_dir", CASES, ids=lambda d: Path(d).name)
def test_regression_case_passes(case_dir: Path) -> None:
    result = regress.check(case_dir)
    assert result.ok, "\n".join(result.failures)


def test_the_fever_case_has_the_reported_expectations_and_forbidden_outputs() -> None:
    spec = regress.load(next(d for d in CASES if d.name == "SEVO-REG-FEVER-001"))
    forbidden = {f["id"] for f in spec["forbidden"]}
    for needed in (
        "mch_impossible",
        "unexpected_unit",
        "name_mismatch",
        "neurologist",
        "brain_imaging",
        "second_xray",
        "medicines_not_in_records",
        "prescription_not_clear",
        "internal_id",
        "ask_doctor_review_document",
    ):
        assert needed in forbidden, needed
    expected = {e["id"] for e in spec["expected"]}
    for needed in (
        "rx_medicines",
        "see_gp_first",
        "q_repeat_cbc_crp",
        "q_dengue_igm",
        "q_chest_xray",
        "q_sinus",
        "day_of_illness",
    ):
        assert needed in expected, needed


def test_every_lesson_points_at_a_regression_case_that_lists_it() -> None:
    cases = {regress.load(d)["id"]: regress.load(d) for d in CASES}
    for lesson in load_lessons():
        assert lesson.case in cases, f"{lesson.id}: no regression case {lesson.case}"
        assert lesson.id in cases[lesson.case].get("lessons", []), (
            f"{lesson.id} is not listed by {lesson.case}"
        )
        assert (Path(__file__).resolve().parents[3] / lesson.enforced_by).exists(), lesson.enforced_by
    known = {x.id for x in load_lessons()}
    for spec in cases.values():
        assert set(spec.get("lessons", [])) <= known


def test_the_lessons_are_in_the_specialist_and_interim_doctor_prompts() -> None:
    for role in ("specialist", "interim_doctor"):
        block = prompt_block(role)  # type: ignore[arg-type]
        assert (
            block.startswith("LESSONS FROM EARLIER MISTAKES") and "MCH" in block and "prescription" in block
        )
    path = Path(__file__).resolve().parents[3] / "registry" / "lessons.yaml"
    assert yaml.safe_load(path.read_text())["version"] == 1


def test_the_checker_really_fails_on_a_forbidden_or_missing_output(tmp_path: Path) -> None:
    """The library must be able to say no: a spec forbidding something the report says, and expecting something it
    does not say, fails with both reasons."""
    src = next(d for d in CASES if d.name == "SEVO-REG-FEVER-001")
    (tmp_path / "input.json").write_text((src / "input.json").read_text())
    spec = {
        "id": "SEVO-REG-TMP",
        "today": "2026-10-12",
        "expected": [{"id": "nope", "any": ["zzz-not-there"]}],
        "forbidden": [{"id": "has_paracetamol", "pattern": "Paracetamol"}],
    }
    (tmp_path / "regression.yaml").write_text(yaml.safe_dump(spec))
    result = regress.check(tmp_path)
    assert not result.ok and len(result.failures) == 2


def test_feedback_becomes_a_draft_case_and_a_draft_lesson(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "feedback_to_regression",
        Path(__file__).resolve().parents[2] / "scripts" / "feedback_to_regression.py",
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lessons = tmp_path / "lessons.yaml"
    lessons.write_text(
        "version: 1\nlessons:\n  - id: L012\n    case: X\n    applies_to: []\n    rule: x\n    enforced_by: y\n"
    )
    regs = tmp_path / "reg"
    regs.mkdir()
    folder, lesson = mod.draft(
        mistake="false_missing_claim",
        note="said the prescription was missing",
        regressions=regs,
        lessons_file=lessons,
    )
    assert lesson == "L013" and folder.parent == regs
    body = yaml.safe_load((folder / "regression.yaml").read_text())
    assert (
        body["draft"] is True
        and body["lessons"] == ["L013"]
        and body["forbidden"][0]["id"] == "false_missing_claim"
    )
    assert "L013" in lessons.read_text() and "applies_to: []" in lessons.read_text(), (
        "a draft lesson reaches no prompt"
    )
    assert regress.case_dirs(regs) == [] and len(regress.case_dirs(regs, drafts=True)) == 1, "CI skips drafts"
