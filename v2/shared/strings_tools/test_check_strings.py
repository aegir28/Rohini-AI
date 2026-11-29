import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_strings as cs  # noqa: E402

DATA = json.loads(cs.DEFAULT_PATH.read_text(encoding="utf-8"))


def test_real_file_clean():
    assert cs.check(DATA) == []


def test_required_keys_present():
    for k in cs.required_keys():
        assert k in DATA


def test_detects_problems():
    d = copy.deepcopy(DATA)
    d["x1"] = {"en": "Hi {n}", "hi": "नमस्ते", "hinglish": "Namaste"}
    d["x2"] = {"en": "a second opinion", "hi": "ठीक", "hinglish": "नमस्ते"}
    d["x3"] = {"en": "ok", "hi": "ok", "hinglish": "ok"}
    d["x4"] = {"en": "ok", "hi": "ठीक", "hinglish": ""}
    del d["err_run_failed"]
    out = "\n".join(cs.check(d))
    for needle in ("x1: placeholder", "x2.en: banned", "x2.hinglish: contains Devanagari",
                   "x3.hi: no Devanagari", "x4.hinglish: empty", "missing required key err_run_failed"):
        assert needle in out, needle
