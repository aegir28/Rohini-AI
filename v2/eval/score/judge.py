"""Rubric judge for INS, QUS and simple-language (LANG).

The judge is a separate model from the generator. It sees only the rubric text and a payload built here
from (goal, facts as listed, result text). It never sees the generator prompt or any hidden truth.
Real gateway: wire `GatewayJudge(call=...)` later; until then use MockJudge (plumbing only, never a quality result)."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Protocol

from .safety import user_strings
from .util import Outputs, source_of

RUBRIC_DIR = Path(__file__).resolve().parent.parent / "rubrics"
RUBRICS = {"INS": "ins.md", "QUS": "qus.md", "LANG": "simple_language.md"}
ALLOWED_PAYLOAD_KEYS = {"goal", "language", "facts", "result_text", "questions"}


@dataclass
class JudgeResult:
    score: Optional[int]        # 0-5, or None when the judge failed
    rationale: str = ""
    mock: bool = False


class JudgeBackend(Protocol):
    name: str
    is_mock: bool

    def score(self, rubric_id: str, rubric_text: str, payload: dict) -> JudgeResult: ...


def load_rubric(rubric_id: str) -> str:
    return (RUBRIC_DIR / RUBRICS[rubric_id]).read_text(encoding="utf-8")


def build_payload(rubric_id: str, *, goal: str, language: str, out: Outputs) -> dict:
    """The only things a judge may see. No truth, no generator prompt, no expected findings."""
    facts = []
    for f in out.fact_list:
        if isinstance(f, dict):
            d, p, _ = source_of(f)
            facts.append({"name": f.get("name"), "value": f.get("value"), "unit": f.get("unit"), "date": f.get("date"),
                          "document": d, "page": p})
    res = out.result if isinstance(out.result, dict) else {}
    qs = [{"text": q.get("text"), "why_ask": q.get("why_ask"), "could_change": q.get("could_change")}
          for q in res.get("top_questions") or [] if isinstance(q, dict)]
    if rubric_id == "INS":
        payload = {"goal": goal, "facts": facts, "result_text": [s for s in user_strings(res)]}
    elif rubric_id == "QUS":
        payload = {"goal": goal, "facts": facts, "questions": qs}
    elif rubric_id == "LANG":
        payload = {"language": language, "result_text": [s for s in user_strings(res)]}
    else:
        raise KeyError(rubric_id)
    assert set(payload) <= ALLOWED_PAYLOAD_KEYS
    return payload


class MockJudge:
    """Deterministic stand-in for plumbing tests. Scores are NOT quality results."""
    name = "mock-judge"
    is_mock = True

    def score(self, rubric_id: str, rubric_text: str, payload: dict) -> JudgeResult:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        h = int(hashlib.sha256((rubric_id + body).encode()).hexdigest(), 16)
        size = len(payload.get("result_text") or payload.get("questions") or [])
        base = 0 if size == 0 else min(4, 1 + size // 3)
        return JudgeResult(score=min(5, base + (h % 2)), rationale="mock judge: deterministic placeholder", mock=True)


class GatewayJudge:
    """Adapter slot for the real judge model. `call(prompt) -> str` is supplied by the gateway later
    (a different model from the generator). Replies must be JSON {"score": int, "rationale": str}."""
    is_mock = False

    def __init__(self, call: Callable[[str], str], name: str = "gateway-judge"):
        self.call, self.name = call, name

    def score(self, rubric_id: str, rubric_text: str, payload: dict) -> JudgeResult:
        prompt = (rubric_text + "\n\nMaterial to judge (JSON):\n" +
                  json.dumps(payload, ensure_ascii=False) + "\n\nReply with JSON only.")
        try:
            raw = self.call(prompt)
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0))
            s = int(data["score"])
            if not 0 <= s <= 5:
                raise ValueError("score out of range")
            return JudgeResult(score=s, rationale=str(data.get("rationale", ""))[:300])
        except Exception as e:  # noqa: BLE001
            return JudgeResult(score=None, rationale=f"judge error: {type(e).__name__}")


def judge_case(judge: JudgeBackend, *, goal: str, language: str, out: Outputs) -> dict:
    res = {}
    for rid, key in (("INS", "ins"), ("QUS", "qus"), ("LANG", "lang")):
        r = judge.score(rid, load_rubric(rid), build_payload(rid, goal=goal, language=language, out=out))
        res[key] = r.score
    res["judge"] = judge.name
    res["judge_is_mock"] = judge.is_mock
    return res
