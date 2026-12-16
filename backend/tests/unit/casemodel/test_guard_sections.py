"""Guard rules per section, and the default view trimmed by priority. Shapes are real items from bench outputs
(tests/fixtures/guard_bench_shapes.json, RERUN3-2026-12-07: ROH-CLIN-000028, 000053, 000244)."""

import copy
import json
from pathlib import Path
from typing import Any

from app.casemodel import brief
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.guard import MEDICINES, _Context, item_violations

FIX = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "guard_bench_shapes.json").read_text())
EVALS = Path(__file__).resolve().parents[4] / "evals" / "casemodel"


def ctx_for(*, record_meds: set[str] | None = None, source: str = "") -> _Context:
    case, _src = case_from_input(read_input(EVALS / "SEVO-SYN-ACC-001" / "input.json"))
    ctx = _Context(case, "")
    ctx.source, ctx.meds, ctx.doses = source, set(), set()
    ctx.record_meds = record_meds or set()
    return ctx


def item(text: str) -> dict[str, Any]:
    return {
        "text": {"en": text, "simple": text, "hi": text, "hinglish": text},
        "evidence": ["x"],
        "badge": None,
    }


def test_real_bench_conditions_worded_as_rule_outs_pass_in_conditions() -> None:
    ctx = ctx_for()
    for case_id, report in FIX.items():
        for c in report["conditions"]:
            assert item_violations(c, ctx, section="conditions") == [], (case_id, c["text"]["en"])


def test_diagnosis_word_is_allowed_in_conditions_only_when_worded_as_a_rule_out() -> None:
    ctx = ctx_for()
    ask = item("Ask your doctor whether diabetes could be ruled out with a sugar test.")
    told = item("This points to diabetes.")
    assert "new_diagnosis" not in item_violations(ask, ctx, section="conditions")
    assert "new_diagnosis" in item_violations(told, ctx, section="conditions")
    # the wider rule-out wording belongs to "Possible conditions" only
    assert "new_diagnosis" in item_violations(item("Doctors may rule out diabetes."), ctx, section="notes")
    assert "new_diagnosis" not in item_violations(
        item("Doctors may rule out diabetes."), ctx, section="conditions"
    )


def test_real_bench_medicine_lines_pass_when_the_records_name_them_even_at_low_confidence() -> None:
    report = FIX["ROH-CLIN-000244"]
    named = [m for m in report["medicines"] if any(d in json.dumps(m).lower() for d in MEDICINES)]
    assert named, "the bench shape holds medicines the guard knows"
    for m in named:
        text = m["text"]["en"].lower()
        names = {d for d in MEDICINES if d in text}
        strict = ctx_for()
        assert "unknown_medicine" in item_violations(m, strict, section="notes") or not names
        low = ctx_for(record_meds=names)  # named in the records, read below the confidence bar
        assert "unknown_medicine" not in item_violations(m, low, section="medicines"), text
        assert "unknown_medicine" not in item_violations(m, low, section="prescription_cards"), text


def test_a_medicine_the_records_do_not_name_is_still_removed_everywhere() -> None:
    ctx = ctx_for(record_meds={"paracetamol"})
    other = item("Consider ibuprofen for the pain.")
    assert "unknown_medicine" in item_violations(other, ctx, section="medicines")
    assert "unknown_medicine" in item_violations(other, ctx, section="next_steps")


# ── trimming by priority ──────────────────────────────────────────────────────────────────────────────
def line(text: str, **extra: Any) -> dict[str, Any]:
    return {**item(text), **extra}


def long_report() -> dict[str, Any]:
    filler = "word word word"
    return {
        "in_short": [line(f"Short {i} {filler}") for i in range(4)],
        "symptoms": [line(f"Symptom {i} {filler}") for i in range(8)],
        "conditions": [
            line(f"Cond {i} {filler}", why=item("why").get("text"), must_not_miss=(i == 2))
            | {"why": item("why")["text"]}
            for i in range(3)
        ],
        "next_steps_short": [line(f"Step {i} {filler}") for i in range(3)],
        # prescription lines are never trimmed; they make the default view too long
        "rx_lines": [line(" ".join(["rx"] * 28)) for _ in range(16)],
    }


def test_trimming_takes_lowest_priority_first_and_logs_every_line() -> None:
    report = long_report()
    fixes = brief.enforce(report, None)
    trimmed = [f for f in fixes if f.code == "default_view_too_long"]
    assert trimmed, "the view was over its length"
    order = [f.section for f in trimmed]
    assert order == sorted(order, key=lambda k: brief.TRIM_TIER[k]), "lowest tier first, never back and forth"
    assert all(not any(w in f.detail for w in ("Symptom", "Step", "Short", "Cond")) for f in trimmed), (
        "no report text in the log"
    )
    for key in brief.TRIM_TIER:
        logged = sum(f.section == key for f in trimmed)
        assert logged <= len(long_report()[key]) - len(report[key]), "one log entry per removed line"


def test_emergency_must_not_miss_and_medicine_safety_lines_are_never_trimmed() -> None:
    report = long_report()
    report["next_steps_short"][0] = line("Call 112 now. ", urgent=True)
    report["symptoms"][7] = line("Chest pain. ", emergency=True)
    report["in_short"][3] = line("Two of your medicines clash. ", medicine_safety=True)
    brief.enforce(report, None)
    assert report["next_steps_short"][0]["urgent"] and report["symptoms"][-1]["emergency"]
    assert any(c.get("must_not_miss") for c in report["conditions"])
    assert report["in_short"][-1]["medicine_safety"]


def test_a_view_within_its_length_is_left_alone() -> None:
    report = {k: copy.deepcopy(v[:1]) for k, v in long_report().items()}
    assert not [f for f in brief.enforce(report, None) if f.code == "default_view_too_long"]
