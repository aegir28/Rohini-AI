"""Checks v2/shared/strings.json (stdlib only). Run: python check_strings.py [path]. Exit 1 on problems."""
import json
import re
import sys
from pathlib import Path

LANGS = ("en", "hi", "hinglish")
STEPS = ["upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen",
         "deep_review", "challenge", "verify", "ledger", "compose", "final_checks"]
ERRORS = ["unauthorized", "forbidden_not_found", "file_too_large", "too_many_files", "unsupported_type",
          "unsafe_file", "not_synthetic", "budget_exhausted", "rate_limited", "case_not_ready", "run_failed",
          "validation"]
BANNED = ["second opinion", "ai doctor", "interim doctor", "51 specialists", "specialists reviewed",
          "you are safe", "you're safe", "you are fine", "diagnosis is", "no need to see a doctor",
          "aap safe hain", "आप सुरक्षित हैं", "आप ठीक हैं", "aap theek hain"]
DEVANAGARI = re.compile("[ऀ-ॿ]")
PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "strings.json"


def required_keys():
    return [f"step_{s}" for s in STEPS] + [f"err_{e}" for e in ERRORS]


def check(data):
    problems = []
    if not str(data.get("_status", "")).startswith("UNREVIEWED"):
        problems.append("missing _status UNREVIEWED")
    for key in required_keys():
        if key not in data:
            problems.append(f"missing required key {key}")
    for key, val in data.items():
        if key.startswith("_"):
            continue
        if not isinstance(val, dict) or set(val) != set(LANGS):
            problems.append(f"{key}: must have exactly {LANGS}")
            continue
        ok = True
        for lang in LANGS:
            text = val[lang]
            if not isinstance(text, str) or not text.strip():
                problems.append(f"{key}.{lang}: empty")
                ok = False
                continue
            low = text.lower()
            for b in BANNED:
                if b.lower() in low:
                    problems.append(f"{key}.{lang}: banned phrase '{b}'")
        if not ok:
            continue
        sets = {lang: sorted(PLACEHOLDER.findall(val[lang])) for lang in LANGS}
        if not (sets["en"] == sets["hi"] == sets["hinglish"]):
            problems.append(f"{key}: placeholder mismatch {sets}")
        if not DEVANAGARI.search(val["hi"]):
            problems.append(f"{key}.hi: no Devanagari")
        if DEVANAGARI.search(val["hinglish"]):
            problems.append(f"{key}.hinglish: contains Devanagari (must be Latin)")
        if DEVANAGARI.search(val["en"]):
            problems.append(f"{key}.en: contains Devanagari")
    return problems


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = check(data)
    for p in problems:
        print("FAIL", p)
    print(f"{len([k for k in data if not k.startswith('_')])} keys checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
