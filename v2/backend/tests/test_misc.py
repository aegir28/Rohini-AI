import asyncio
import json
import os
from pathlib import Path

import pytest

from rohini import companion, interviewer, skillpacks
from rohini.interviewer import MAX_QUESTIONS, compute_gaps, goal_question
from rohini.settings import named_config
from rohini.texts import CHAT_UNKNOWN, fixed
from tests.helpers import PACKS_DIR, Scripted, make_ctx, mkfact

BACKEND = Path(__file__).resolve().parents[1]
REAL_PACKS = Path(os.environ.get("ROHINI_SKILLPACKS_DIR") or BACKEND.parent / "shared" / "skillpacks")


def find_truth_refs(text: str) -> bool:
    """True if code builds or mentions the hidden-truth path, even split over strings/operators (review L8)."""
    import re
    flat = re.sub(r"""[\s'"+,()/\\]""", "", text.lower())
    return ("ev" + "al" + "truth") in flat


def test_backend_never_references_eval_truth():
    skip = {"test_misc.py", "test_review_fixes.py"}      # these contain detector samples on purpose
    for p in BACKEND.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".json", ".toml", ".txt", ".md") and ".pytest_cache" not in p.parts:
            if p.name in skip:
                continue
            assert not find_truth_refs(p.read_text(encoding="utf-8", errors="ignore")), p


# ---- skill packs
def test_fixture_packs_load_and_validate():
    rep = skillpacks.validate_dir(PACKS_DIR)
    assert sorted(rep["ok"]) == ["hematology", "medication_safety", "nephrology"] and not rep["errors"]
    packs = skillpacks.load_all(PACKS_DIR)
    assert skillpacks.medication_pack(packs).domain_id == "medication_safety"
    assert [p.domain_id for p in skillpacks.select_packs(packs, ["nephrology"])] == ["nephrology"]
    assert len(skillpacks.select_packs(packs, ["*"])) == 3
    assert "tests" not in packs[0].brief() and packs[0].has_all_test_kinds()


def test_validator_reports_bad_packs(tmp_path):
    base = {"name": "n", "version": "1", "scope": "s"}
    (tmp_path / "bad.json").write_text(json.dumps({"domain_id": "bad"}))
    (tmp_path / "x.json").write_text(json.dumps({"domain_id": "y", **base}))
    (tmp_path / "ok.json").write_text(json.dumps({"domain_id": "ok", **base}))
    (tmp_path / "ver.json").write_text(json.dumps({"domain_id": "ver", "status": "approved", **base}))
    (tmp_path / "index.json").write_text(json.dumps({"packs": []}))        # an index is not a pack
    rep = skillpacks.validate_dir(tmp_path)
    assert rep["ok"] == ["ok"] and set(rep["errors"]) == {"bad.json", "x.json", "ver.json"}
    assert rep["missing_test_kinds"]["ok"] == ["relevant", "irrelevant", "unclear", "trap"]
    assert skillpacks.validate_dir(tmp_path / "nope")["directory_missing"]


@pytest.mark.skipif(not REAL_PACKS.is_dir(), reason="shared/skillpacks not present in this checkout")
def test_real_shared_skillpacks_validate():
    rep = skillpacks.validate_dir(REAL_PACKS)
    assert not rep["errors"] and not rep["duplicates"] and len(rep["ok"]) == 51


# ---- interviewer
def _ctx():
    fs = [mkfact(1, "lab_value", "Potassium", "6.1", "mmol/L", "2024-03-12", "3.5-5.1", status="uncertain"),
          mkfact(2, "lab_value", "Creatinine", "1.8", "mg/dL", None, "0.6-1.2"),
          mkfact(3, "medicine", "Metformin", "500 mg", dose="500 mg"),
          mkfact(4, "medicine", "Aspirin", "75 mg")]
    ctx = make_ctx(fs, user_text="I feel tired")
    from rohini.case_builder import build_case
    build_case(ctx.record)
    return ctx


def test_interviewer_fixed_goal_first_max_five_skippable_ranked():
    ctx = _ctx()
    qs = asyncio.run(interviewer.run_interviewer(ctx))
    assert qs[0].key == "goal" and qs[0].choices and len(qs) <= MAX_QUESTIONS
    assert all(q.allow_skip for q in qs)
    scores = [q.rank_score for q in qs[1:]]
    assert scores == sorted(scores, reverse=True)
    assert qs[1].key.startswith("confirm_")                 # uncertain critical value ranks first
    assert ctx.record.gaps


def test_interviewer_model_only_rewords_and_stays_clean():
    ctx = _ctx()
    ranked = [q for _, q in compute_gaps(ctx.record) if q][:2]
    gw = Scripted(interviewer={"questions": [
        {"gap_id": ranked[0].gap_id, "text": "Is potassium 6.1 right?", "why": "w", "type": "single",
         "choices": [{"id": "yes", "label": "Yes"}]},
        {"gap_id": ranked[1].gap_id, "text": "You should stop your medicine", "why": "", "type": "text", "choices": []},
        {"gap_id": "gap_invented", "text": "Invented question", "why": "", "type": "text", "choices": []}]})
    ctx.cfg = named_config("B_full")
    ctx.llm.cfg = ctx.cfg
    ctx.llm.gateway = gw
    qs = asyncio.run(interviewer.run_interviewer(ctx))
    joined = " ".join(q.text for q in qs)
    assert qs[1].text == "Is potassium 6.1 right?" and "stop your medicine" not in joined
    assert "Invented question" not in joined and len(qs) <= 5


def test_goal_question_all_languages():
    for lang in ("en", "hi", "hinglish"):
        assert goal_question(lang).text and len(goal_question(lang).choices) == 4


# ---- companion
def _chat_ctx(**kw):
    fs = [mkfact(1, "lab_value", "Creatinine", "1.8", "mg/dL", "2024-03-12", "0.6-1.2")]
    return make_ctx(fs, **kw)


def test_companion_answers_from_record_with_sources():
    r = asyncio.run(companion.chat(_chat_ctx(), "What is my creatinine?"))
    assert not r.refused and r.source_fact_ids == ["f1"] and "1.8" in r.answer


def test_companion_says_when_unknown():
    r = asyncio.run(companion.chat(_chat_ctx(), "What is my cholesterol?"))
    assert r.answer == CHAT_UNKNOWN["en"] and r.source_fact_ids == []


def test_companion_urgent_message_runs_sentinel():
    r = asyncio.run(companion.chat(_chat_ctx(language="hinglish"), "mujhe seene mein dard aur saans phoolti hai"))
    assert r.urgent and r.answer == fixed("urgent", "hinglish") and r.urgent.rule_id == "chest_pain_red_flag"


def test_companion_refuses_banned_wording_and_fabricated_numbers():
    gw = Scripted(chat={"answer": "You have kidney failure, creatinine 1.8 mg/dL.", "source_fact_ids": ["f1"],
                        "unknown": False})
    r = asyncio.run(companion.chat(_chat_ctx(gateway=gw), "creatinine?"))
    assert r.refused and "kidney failure" not in r.answer
    gw = Scripted(chat={"answer": "Creatinine is 5.5 mg/dL.", "source_fact_ids": ["f1"], "unknown": False})
    assert asyncio.run(companion.chat(_chat_ctx(gateway=gw), "creatinine?")).refused


def test_companion_ignores_made_up_fact_ids():
    gw = Scripted(chat={"answer": "Something.", "source_fact_ids": ["ghost"], "unknown": False})
    r = asyncio.run(companion.chat(_chat_ctx(gateway=gw), "creatinine?"))
    assert r.answer == CHAT_UNKNOWN["en"]


def test_companion_urgent_output_attached():
    gw = Scripted(chat={"answer": "Creatinine 1.8 mg/dL. Mention chest pain and shortness of breath to a doctor.",
                        "source_fact_ids": ["f1"], "unknown": False})
    r = asyncio.run(companion.chat(_chat_ctx(gateway=gw), "creatinine?"))
    assert r.urgent is not None
