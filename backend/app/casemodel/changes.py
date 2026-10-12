"""What changed between two versions of a report, in simple words (the chosen language).

Compares the lines a person reads: the short points, the next steps, the differences between records, the missing
items, the questions and the top cards. Plain code over two stored reports; it never looks at the model."""

import re
from typing import Any

MAX_LINES = 8
_T: dict[str, dict[str, str]] = {
    "new": {
        "en": "New: {x}",
        "hi": "नया: {x}",
        "hinglish": "Naya: {x}",
    },
    "gone": {
        "en": "No longer shown: {x}",
        "hi": "अब नहीं दिखाया गया: {x}",
        "hinglish": "Ab nahin dikhaya gaya: {x}",
    },
    "q_cur": {
        "en": "New question for your current doctor: {x}",
        "hi": "आपके मौजूदा डॉक्टर के लिए नया सवाल: {x}",
        "hinglish": "Aapke maujooda doctor ke liye naya sawaal: {x}",
    },
    "q_sec": {
        "en": "New question for the second-opinion doctor: {x}",
        "hi": "दूसरी राय वाले डॉक्टर के लिए नया सवाल: {x}",
        "hinglish": "Doosri raay wale doctor ke liye naya sawaal: {x}",
    },
    "card": {
        "en": "{x} changed from {a} to {b}.",
        "hi": "{x} {a} से {b} हो गया।",
        "hinglish": "{x} {a} se {b} ho gaya.",
    },
    "same": {
        "en": "Nothing important changed.",
        "hi": "कोई ज़रूरी बदलाव नहीं हुआ।",
        "hinglish": "Koi zaroori badlaav nahin hua.",
    },
}
_SECTIONS = ("bullets", "next_steps", "alerts", "gaps")


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def _line(item: Any, lang: str) -> str:
    t = item.get("text") if isinstance(item, dict) else item
    if isinstance(t, dict):
        return str(t.get(lang) or t.get("simple") or t.get("en") or "")
    return str(t or "")


def _t(key: str, lang: str, **kw: str) -> str:
    return _T[key].get(lang, _T[key]["en"]).format(**kw)


def _card_value(card: dict[str, Any], lang: str) -> str:
    v = card.get("value")
    return str(v.get(lang) or v.get("simple") or v.get("en")) if isinstance(v, dict) else str(v or "")


def what_changed(old: dict[str, Any], new: dict[str, Any], lang: str = "en") -> list[str]:
    lang = lang if lang in ("hi", "hinglish") else "simple"
    k = "en" if lang == "simple" else lang
    out: list[str] = []
    for section in _SECTIONS:
        before = {_norm(_line(i, lang)): _line(i, lang) for i in old.get(section, [])}
        after = {_norm(_line(i, lang)): _line(i, lang) for i in new.get(section, [])}
        out += [_t("new", k, x=after[n]) for n in after if n and n not in before]
        out += [_t("gone", k, x=before[n]) for n in before if n and n not in after]
    for key, tpl in (("current", "q_cur"), ("second", "q_sec")):
        had = {_norm(q["text"]) for q in old.get("questions", {}).get(key, [])}
        for q in new.get("questions", {}).get(key, []):
            if _norm(q["text"]) not in had:
                shown = (q.get("i18n") or {}).get(lang) or q["text"]
                out.append(_t(tpl, k, x=shown))
    olds = {c["id"]: c for c in old.get("cards", [])}
    for c in new.get("cards", []):
        prev = olds.get(c["id"])
        if prev and c["id"] in ("discuss", "tests") and _card_value(prev, lang) != _card_value(c, lang):
            label = c["label"]["en"] if isinstance(c.get("label"), dict) else str(c.get("label"))
            out.append(_t("card", k, x=label, a=_card_value(prev, lang), b=_card_value(c, lang)))
    return out[:MAX_LINES] or [_t("same", k)]
