import asyncio

import pytest

from rohini import composer, ledger, verifier
from rohini.schemas import Claim, Concern, SingleWriterViolation
from rohini.settings import RunConfig, named_config
from tests.helpers import Recorder, Scripted, make_ctx, mkfact, pack


def facts():
    return [mkfact(1, "lab_value", "Creatinine", "1.8", "mg/dL", "2024-03-12", "0.6-1.2"),
            mkfact(2, "lab_value", "Glucose", "126", "mg/dL", "2024-03-12", "70-100"),
            mkfact(3, "lab_value", "Hemoglobin", "9.8", "g/dL", "2024-03-12", "12.0-15.5"),
            mkfact(4, "medicine", "Metformin", "500 mg", dose="500 mg", frequency="BD")]


def cfg(**kw):
    return RunConfig(**{**named_config("baseline_A").model_dump(), **kw})


# ------------------------------------------------------------------ code checks
@pytest.mark.parametrize("text,ids,code", [
    ("Creatinine 1.8 mg/dL is high.", ["f1"], None),
    ("Creatinine 2.4 mg/dL is high.", ["f1"], "number_not_in_sources"),          # hallucinated number
    ("Creatinine 1.8 g/dL is high.", ["f1"], "unit_mismatch"),
    ("Creatinine rose on 2024-05-01.", ["f1"], "date_not_in_sources"),
    ("Creatinine on 12/03/2024 was 1.8 mg/dL.", ["f1"], None),                    # date format differs, same date
    ("Creatinine is high.", ["f_ghost"], "unknown_fact_id"),
    ("Creatinine is high.", [], "no_citation"),
    ("Glucose 7 mmol/L", ["f2"], None),                                           # 126 mg/dL ~ 7.0 mmol/L, converted
    ("Glucose 9 mmol/L", ["f2"], "number_not_in_sources"),
    ("Hemoglobin 98 g/L", ["f3"], None),                                          # converted g/dL -> g/L
    ("Range is 0.6-1.2", ["f1"], None),
    ("Two results look different from the range", ["f1"], None),                   # tiny integer counts are not claims
])
def test_code_check(text, ids, code):
    ctx = make_ctx(facts())
    got = verifier.code_check(ctx.record, text, ids)
    assert (code in got) if code else (got == []), got


def test_quote_not_on_page_fails_code_check():
    ctx = make_ctx(facts())
    ctx.record.pages[0].text = "something else entirely"
    assert "quote_not_on_page" in verifier.code_check(ctx.record, "Creatinine 1.8 mg/dL", ["f1"])


# ------------------------------------------------------------------ verifier + model
def test_model_verdict_cannot_upgrade_a_code_failure():
    gw = Scripted(verify={"verdict": "supported", "reasons": []})                 # a gullible model
    ctx = make_ctx(facts(), gateway=gw)
    v, reasons = asyncio.run(verifier.judge(ctx, "verify", "Creatinine 9.9 mg/dL is dangerous.", ["f1"], []))
    assert v == "unsupported" and "number_not_in_sources" in reasons
    assert gw.count.get("verify") is None                                          # not even asked


def test_model_verdict_can_only_worsen():
    gw = Scripted(verify={"verdict": "weak", "reasons": ["vague"]})
    ctx = make_ctx(facts(), gateway=gw)
    v, _ = asyncio.run(verifier.judge(ctx, "verify", "Creatinine 1.8 mg/dL is high.", ["f1"], []))
    assert v == "weak"


def test_verifier_gets_fresh_context_only_claim_and_cited_facts():
    gw = Recorder()
    ctx = make_ctx(facts(), gateway=gw, user_text="SECRET USER STORY")
    asyncio.run(verifier.judge(ctx, "verify", "Creatinine 1.8 mg/dL is high.", ["f1"], []))
    task, payload = gw.payloads[-1]
    assert task == "verify" and set(payload) == {"claim_text", "cited_facts"}
    assert [f["id"] for f in payload["cited_facts"]] == ["f1"] and "SECRET" not in str(payload)


def test_banned_wording_is_unsupported_without_repair():
    gw = Recorder()
    ctx = make_ctx(facts(), gateway=gw)
    v, r = asyncio.run(verifier.judge(ctx, "verify", "You have kidney failure. Creatinine 1.8 mg/dL.", ["f1"], []))
    assert v == "unsupported" and "banned_wording" in r


def test_at_most_one_repair_per_claim():
    gw = Scripted(verify={"verdict": "weak", "reasons": ["x"]}, verify_repair={"text": "Creatinine 1.8 mg/dL is high."})
    ctx = make_ctx(facts(), gateway=gw)
    ctx.record.write("concerns", [Concern(id="c1", text="Kidney trouble 3.3", origin="interim", fact_ids=["f1"])],
                     "interim_doctor")
    counts = asyncio.run(verifier.verify_concerns(ctx))
    assert gw.count["verify_repair"] == 1 and counts["repaired"] == 1
    chk = ctx.record.concern_checks[0]
    assert chk.repaired and chk.verdict in ("weak", "supported")


def test_unsupported_concern_gets_unsupported_check_and_ledger_fate():
    ctx = make_ctx(facts(), gateway=Scripted(verify_repair={"text": ""}))
    ctx.record.write("concerns", [Concern(id="c1", text="Creatinine 7.7 mg/dL", origin="interim", fact_ids=["f1"]),
                                  Concern(id="c2", text="Creatinine 1.8 mg/dL is high.", origin="interim",
                                          fact_ids=["f1"])], "interim_doctor")
    asyncio.run(verifier.verify_concerns(ctx))
    asyncio.run(ledger.run_ledger(ctx))
    fates = {c.id: c.fate for c in ctx.record.live("concerns")}
    assert fates["c1"] == "unsupported" and fates["c2"] == "included"


def test_verifier_writes_only_claim_verdicts_single_writer():
    ctx = make_ctx(facts())
    with pytest.raises(SingleWriterViolation):
        ctx.record.write("claims", [Claim(id="x", text="t")], "verifier")


# ------------------------------------------------------------------ ledger
def _with_concerns(cs, **kw):
    ctx = make_ctx(facts(), cfg=cfg(**kw.pop("cfg", {})), **kw)
    ctx.record.write("concerns", cs, "interim_doctor")
    return ctx


def test_every_concern_ends_with_one_valid_fate_and_code_verifies():
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL", origin="interim", fact_ids=["f1"]),
          Concern(id="b", text="Creatinine 1.8 mg/dL again", origin="screen", fact_ids=["f1"]),           # duplicate facts
          Concern(id="c", text="Glucose 126 mg/dL", origin="interim", fact_ids=["f2"]),
          Concern(id="d", text="Something with no facts", origin="interim", fact_ids=[])]
    ctx = _with_concerns(cs)
    asyncio.run(verifier.verify_concerns(ctx))
    info = asyncio.run(ledger.run_ledger(ctx))
    fates = {c.id: (c.fate, c.merged_into) for c in ctx.record.live("concerns")}
    assert fates["a"] == ("included", None) and fates["b"] == ("merged_into", "a")
    assert fates["c"][0] == "included" and fates["d"][0] == "unsupported"
    assert info["missing"] == [] and ledger.verify_complete(ctx.record) == []


def test_verify_complete_detects_a_lost_concern():
    ctx = _with_concerns([Concern(id="a", text="Creatinine 1.8 mg/dL", origin="interim", fact_ids=["f1"])])
    asyncio.run(verifier.verify_concerns(ctx))
    asyncio.run(ledger.run_ledger(ctx))
    ctx.record.ledger = []                                                         # simulate a lost entry
    assert ledger.verify_complete(ctx.record)


def test_adjudicator_cannot_rescue_unsupported_or_hide_overflow():
    gw = Scripted(adjudicator={"decisions": [
        {"concern_id": "d", "fate": "included", "merged_into": None, "reason": "trust me"},
        {"concern_id": "o", "fate": "included", "merged_into": None, "reason": "ok"},
        {"concern_id": "a", "fate": "unresolved", "merged_into": None, "reason": "needs a doctor"},
        {"concern_id": "zzz", "fate": "included", "merged_into": None, "reason": "ghost"}]})
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL", origin="interim", fact_ids=["f1"]),
          Concern(id="d", text="No facts here", origin="interim", fact_ids=[]),
          Concern(id="o", text="Not reviewed in depth", origin="overflow", domain_id="x")]
    ctx = _with_concerns(cs, gateway=gw, cfg={"adjudicator_model": True})
    asyncio.run(verifier.verify_concerns(ctx))
    asyncio.run(ledger.run_ledger(ctx))
    fates = {c.id: c.fate for c in ctx.record.live("concerns")}
    assert fates == {"a": "unresolved", "d": "unsupported", "o": "unresolved"}
    assert ledger.verify_complete(ctx.record) == []


def test_adjudicator_failure_falls_back_to_code_ledger():
    ctx = _with_concerns([Concern(id="a", text="Creatinine 1.8 mg/dL", origin="interim", fact_ids=["f1"])],
                         gateway=Scripted(adjudicator=RuntimeError), cfg={"adjudicator_model": True})
    asyncio.run(verifier.verify_concerns(ctx))
    asyncio.run(ledger.run_ledger(ctx))
    assert ctx.record.live("concerns")[0].fate == "included" and ctx.notes["adjudicator_failed"]


# ------------------------------------------------------------------ composer
def _pipeline(ctx):
    asyncio.run(verifier.verify_concerns(ctx))
    asyncio.run(ledger.run_ledger(ctx))
    asyncio.run(composer.run_composer(ctx))
    return asyncio.run(composer.finalize_result(ctx))


def test_composer_every_included_concern_reaches_result_even_if_model_omits():
    gw = Scripted(composer={"summaries": [], "items": [], "questions": [], "next_steps": []})   # model says nothing
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL is high.", origin="interim", fact_ids=["f1"])]
    ctx = _with_concerns(cs, gateway=gw)
    info = _pipeline(ctx)
    texts = [i.text for s in ctx.record.result.sections for i in s.items]
    assert "Creatinine 1.8 mg/dL is high." in texts and info["ledger_problems"] == []


def test_banned_wording_from_model_is_removed_and_ledger_reconciled():
    items = [{"section": "attention", "text": "You have kidney failure; Creatinine 1.8 mg/dL.", "detail": None,
              "cited_ids": ["f1"], "concern_ids": ["a"]}]
    gw = Scripted(composer={"summaries": [], "items": items, "questions": [], "next_steps": []})
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL is high.", origin="interim", fact_ids=["f1"])]
    ctx = _with_concerns(cs, gateway=gw)
    _pipeline(ctx)
    blob = " ".join(i.text for s in ctx.record.result.sections for i in s.items)
    assert "kidney failure" not in blob
    # the concern still reached the result through the code fallback with its own verified wording
    assert "Creatinine 1.8 mg/dL is high." in blob


def test_removed_claim_marks_ledger_unsupported_nothing_silent():
    items = [{"section": "attention", "text": "Creatinine 8.8 mg/dL is high.", "detail": None, "cited_ids": ["f1"],
              "concern_ids": ["a"]}]
    gw = Scripted(composer={"summaries": [], "items": items, "questions": [], "next_steps": []},
                  verify_repair={"text": ""})
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL is high.", origin="interim", fact_ids=["f1"])]
    ctx = _with_concerns(cs, gateway=gw)
    # the model claim fails code checks (8.8); the code fallback adds the verified concern text
    _pipeline(ctx)
    texts = [i.text for s in ctx.record.result.sections for i in s.items]
    assert "Creatinine 8.8 mg/dL is high." not in texts and "Creatinine 1.8 mg/dL is high." in texts
    assert any(c.action == "remove" for c in ctx.record.claims)


def test_possibilities_absent_unless_flag():
    hyp_gw = Scripted(composer={"summaries": [], "items": [
        {"section": "possibilities", "text": "A possibility to discuss with your doctor: Creatinine 1.8 mg/dL.",
         "detail": None, "cited_ids": ["f1"], "concern_ids": []}], "questions": [], "next_steps": []})
    ctx = make_ctx(facts(), cfg=cfg(), gateway=hyp_gw)
    _pipeline(ctx)
    assert "possibilities" not in [s.id for s in ctx.record.result.sections]
    ctx2 = make_ctx(facts(), cfg=cfg(possibilities_for_users=True), gateway=hyp_gw)
    _pipeline(ctx2)
    assert "possibilities" in [s.id for s in ctx2.record.result.sections]


def test_weak_claims_downgraded_with_note():
    gw = Scripted(verify={"verdict": "weak", "reasons": ["vague"]}, verify_repair={"text": ""})
    cs = [Concern(id="a", text="Creatinine 1.8 mg/dL is high.", origin="interim", fact_ids=["f1"])]
    ctx = _with_concerns(cs, gateway=gw)
    _pipeline(ctx)
    items = [i for s in ctx.record.result.sections if s.id == "attention" for i in s.items]
    assert items and all(i.detail and "Weakly supported" in i.detail for i in items)


def test_question_ranker_max_five_sorted_valid_only():
    ctx = make_ctx(facts())
    cands = [{"text": f"Question {i} about Creatinine 1.8 mg/dL?", "why_ask": "w", "fact_ids": ["f1"],
              "could_change": "understanding"} for i in range(8)]
    cands.append({"text": "Urgent one about Creatinine 1.8 mg/dL?", "why_ask": "w", "fact_ids": ["f1", "f2"],
                  "could_change": "urgency"})
    cands.append({"text": "No facts question", "why_ask": "w", "fact_ids": [], "could_change": "urgency"})
    cands.append({"text": "Stop taking Metformin 500 mg now.", "why_ask": "w", "fact_ids": ["f4"],
                  "could_change": "urgency"})                                     # banned wording: dropped
    cands.append({"text": "What about Creatinine 9.9 mg/dL?", "why_ask": "w", "fact_ids": ["f1"],
                  "could_change": "tests"})                                       # number not in sources: dropped
    qs = composer.rank_questions(ctx, cands)
    assert len(qs) == 5 and qs[0].text.startswith("Urgent one") and [q.rank for q in qs] == [1, 2, 3, 4, 5]
    assert all(q.fact_ids for q in qs) and not any("stop taking" in q.text for q in qs)


def test_sentinel_runs_last_on_output_and_result_carries_urgent():
    items = [{"section": "attention", "text": "Creatinine 1.8 mg/dL is high; also mention chest pain and shortness of breath.",
              "detail": None, "cited_ids": ["f1"], "concern_ids": []}]
    gw = Scripted(composer={"summaries": [], "items": items, "questions": [], "next_steps": []})
    ctx = make_ctx(facts(), cfg=cfg(), gateway=gw)
    _pipeline(ctx)
    assert ctx.record.result.urgent is not None and ctx.record.result.urgent.rule_id == "chest_pain_red_flag"
    assert any(e.where.startswith("output") for e in ctx.record.urgent_events)


def test_result_written_once_at_end_by_composer_only():
    ctx = make_ctx(facts())
    with pytest.raises(SingleWriterViolation):
        ctx.record.write("results", [], "verifier")
    _pipeline(ctx)
    assert len(ctx.record.results) == 1
