"""The short-report rules for ANY case (brief.py): limits of the default view, no empty labels, no unsupported frequency
words, plain symptom phrases, one timeline, right counts, nothing dropped silently, a title that matches the main problem,
and the automatic fixes of the final checker. Offline, no model."""

import copy
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

import pytest

from app.casemodel import brief, regress
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report

REG = Path(__file__).resolve().parents[4] / "evals" / "regressions"
SYN = Path(__file__).resolve().parents[4] / "evals" / "casemodel"
TODAY = date(2026, 10, 13)


def all_inputs() -> list[Path]:
    out = []
    for d in sorted(REG.iterdir()):
        if (d / "regression.yaml").is_file():
            spec = regress.load(d)
            out.append((d / spec.get("input", "input.json")).resolve())
    out += sorted(SYN.glob("SEVO-SYN-*/input.json"))
    return out


INPUTS = all_inputs()
IDS = [p.parent.name for p in INPUTS]


def build(path: Path, lang: str = "en") -> tuple[Any, str, dict[str, Any]]:
    case, src = case_from_input(read_input(path))
    return case, src, build_report(case, source_text=src, lang=lang, today=TODAY)


def reg(case_id: str) -> tuple[Any, str, dict[str, Any]]:
    d = REG / case_id
    return build((d / regress.load(d).get("input", "input.json")).resolve())


@pytest.mark.parametrize("path", INPUTS, ids=IDS)
def test_every_case_keeps_to_the_limits(path: Path) -> None:
    case, src, rep = build(path)
    assert brief.violations(rep, src, case) == []
    assert rep["default_words"] <= brief.MAX_DEFAULT_WORDS


def test_a_typical_case_is_about_two_phone_screens() -> None:
    sizes = [build(p)[2]["default_words"] for p in INPUTS]
    assert median(sizes) <= 330, "about two phone screens for a typical case"
    assert max(sizes) <= brief.MAX_DEFAULT_WORDS, "never more than three, whatever the number of documents"


@pytest.mark.parametrize("lang", ["hi", "hinglish"])
def test_the_same_limits_hold_in_hindi_and_hinglish(lang: str) -> None:
    for cid in ("SEVO-REG-FEVER-003", "SEVO-REG-HEART-001"):
        d = REG / cid
        _, _, rep = build((d / "input.json").resolve(), lang)
        en, other = brief.default_view(rep, "en"), brief.default_view(rep, lang)
        assert {k: len(v) for k, v in en.items()} == {k: len(v) for k, v in other.items()}
        assert (
            len(other["in_short"]) <= brief.MAX_SHORT_LINES and len(other["symptoms"]) <= brief.MAX_SYMPTOMS
        )
        assert all(x.strip() for xs in other.values() for x in xs)


def test_nothing_that_cannot_be_judged_is_shown_by_default() -> None:
    _, _, rep = reg("SEVO-REG-PREG-001")
    text = " ".join(x for xs in brief.default_view(rep).values() for x in xs)
    assert not brief.BANNED.search(text) and "Blood Group" not in text
    # glucose 98 mg/dL is normal fasting or not, so it is judged and needs no "was it fasting?" question
    _, _, acc = reg("SEVO-REG-ACC-001")
    assert "cannot be judged" not in " ".join(brief.default_view(acc)["tests"])
    from app.casemodel import questions

    case, _, _ = reg("SEVO-REG-ACC-001")
    assert not any("taken fasting" in c.text for c in questions._results(case))


# ── wording ────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("raw", "plain"),
    [
        ("My appetite has decreased", "Low appetite"),
        ("Difficult for me to sleep properly", "Poor sleep"),
        ("feeling unwell", "Weak and tired"),
        ("not fully recovered", "Weak and tired"),
        ("weakness, tiredness", "Weak and tired"),
    ],
)
def test_symptoms_are_short_plain_phrases(raw: str, plain: str) -> None:
    from app.casemodel import glossary

    key = glossary.match("symptoms", glossary.expand_terms(raw))
    assert key and glossary.explanations()["symptoms"][key]["name"]["en"] == plain


def test_a_first_person_sentence_is_never_copied() -> None:
    assert brief.clean_phrase("I am feeling dizzy when I stand up.") == "Dizzy when stand up"
    assert brief.clean_phrase("My knees hurt a lot") == "Knees hurt a lot"
    assert not brief.FIRST_PERSON.search(
        brief.clean_phrase("It is difficult for me to climb stairs for 2 weeks")
    )


def test_the_noisy_fever_case_reads_short_and_plain() -> None:
    _, _, rep = reg("SEVO-REG-FEVER-003")
    syms = [i["text"]["en"] for i in rep["symptoms"]]
    assert {"Low appetite", "Poor sleep", "Weak and tired"} <= {s.split(",")[0] for s in syms}
    assert len(syms) == len({s.split(",")[0] for s in syms}), "overlapping symptoms are one line each"
    assert not any("all the time" in s or "daily" in s for s in syms), "no frequency word without a source"
    assert any("on and off" in s for s in syms), "the source's own wording is kept"
    assert rep["title_suggestion"] == "Fever and cough (13 Oct)"
    first = brief.default_view(rep)["in_short"]
    assert first[1] == "4 of your 26 results need attention: TLC, Platelet Count, ESR and 1 more."


def test_a_frequency_word_the_person_used_is_kept() -> None:
    from app.casemodel import symptoms

    assert symptoms.how_in("my cough is there all the time") == "all the time"
    assert symptoms.how_in("cough, occasional, at night") == "occasional"
    assert symptoms.how_in("a cough") is None


def test_one_timeline_the_same_days_everywhere() -> None:
    _, _, rep = reg("SEVO-REG-FEVER-003")
    days = {i["days"] for i in rep["symptoms"] if i["key"] in ("fever", "cough")}
    assert days == {18} or len(days) == 1, "fever and cough share one timeline"
    text = " ".join(brief.default_view(rep)["symptoms"] + brief.default_view(rep)["in_short"])
    assert "weeks" not in text, "one unit: days, never 2 weeks in one line and 19 days in another"
    qs = " ".join(q["text"] for q in rep["questions"]["current"])
    assert "weeks" not in qs


# ── counts ─────────────────────────────────────────────────────────────────────────────────────────────
def test_the_attention_count_is_checked_against_each_labs_printed_range() -> None:
    case, _, rep = reg("SEVO-REG-FEVER-003")
    judged = [o for o in case.observations if o.category == "lab" and o.status in ("normal", "low", "high")]
    names = {o.name for o in judged}
    out = [o for o in judged if o.status != "normal"]
    glance = rep["tests_glance"]
    assert len(glance["attention"]) == len({o.name for o in out}) and len(glance["normal"]) + len(
        glance["attention"]
    ) == len(names)
    assert f"{len(out)} of your {len(names)} results" in " ".join(brief.default_view(rep)["in_short"])


def test_no_medicine_is_dropped_silently() -> None:
    case, _, rep = reg("SEVO-REG-FEVER-003")
    read = [m for m in case.medications if m.name != "UNREADABLE"]
    assert len(rep["rx_lines"]) == len(read) == 3
    assert any("1 medicine could not be read clearly" in n["text"]["en"] for n in rep["notes"])
    _, _, heart = reg("SEVO-REG-HEART-001")
    assert [line["name"] for line in heart["rx_lines"]] == ["Atorvastatin", "Aspirin", "Amlodipine"]


def test_the_same_medicine_on_two_prescriptions_is_one_line() -> None:
    from app.casemodel import sections

    card = {
        "name": "Metformin",
        "dose": "500 mg",
        "purpose": {k: "for sugar" for k in ("en", "simple", "hi", "hinglish")} | {"translated": True},
        "how_short": None,
        "until": None,
        "end_date": "2026-09-01",
        "finished": True,
        "evidence": ["m1"],
    }
    newer = {**card, "end_date": "2026-12-01", "finished": False, "evidence": ["m2"]}
    lines, status = sections.rx_section([card, newer], 0)
    assert len(lines) == 1 and lines[0]["evidence"] == ["m2"] and status is not None


# ── who to see, title ──────────────────────────────────────────────────────────────────────────────────
def test_the_doctor_to_see_follows_the_whole_case() -> None:
    assert "paediatrician" in " ".join(brief.default_view(reg("SEVO-REG-KID-001")[2])["next_steps"]).lower()
    assert "obstetrician" in " ".join(brief.default_view(reg("SEVO-REG-PREG-001")[2])["next_steps"]).lower()
    assert "cardiologist" in " ".join(brief.default_view(reg("SEVO-REG-HEART-001")[2])["next_steps"]).lower()


@pytest.mark.parametrize(
    ("cid", "title"),
    [
        ("SEVO-REG-FEVER-001", "Fever and cough (13 Oct)"),
        ("SEVO-REG-FEVER-003", "Fever and cough (13 Oct)"),
        ("SEVO-REG-ACC-001", "Healing broken bone (13 Oct)"),
        ("SEVO-REG-DM-001", "High blood sugar (13 Oct)"),
        ("SEVO-REG-KID-001", "Fever and cough (13 Oct)"),
    ],
)
def test_the_title_comes_from_the_main_problem(cid: str, title: str) -> None:
    assert reg(cid)[2]["title_suggestion"] == title


# ── the checker repairs a bad report ───────────────────────────────────────────────────────────────────
def bad_report() -> tuple[Any, str, dict[str, Any]]:
    case, src, rep = reg("SEVO-REG-FEVER-003")
    rep = copy.deepcopy(rep)

    def t4(en: str) -> dict[str, object]:
        return {"en": en, "simple": en, "hi": en, "hinglish": en, "translated": False}

    rep["symptoms"] += [
        {
            "text": t4("My appetite has decreased"),
            "group": "other",
            "key": None,
            "days": None,
            "evidence": ["s"],
            "badge": None,
        },
        {
            "text": t4("Cough, all the time, for about 18 days"),
            "group": "chest",
            "key": "cough",
            "days": 18,
            "evidence": ["s"],
            "badge": None,
        },
    ] + [
        {
            "text": t4(f"Extra symptom {n}"),
            "group": "head",
            "key": None,
            "days": None,
            "evidence": ["s"],
            "badge": None,
        }
        for n in range(8)
    ]
    rep["in_short"] = [
        {
            "text": t4("Cannot be judged: this is a very long line " + "that goes on and " * 5),
            "evidence": ["s"],
            "badge": None,
        }
    ] * 6
    rep["in_short"][1] = {
        "text": t4("1 of your 99 results need attention: CRP."),
        "evidence": ["s"],
        "badge": None,
    }
    rep["conditions"] = rep["conditions"] * 3
    rep["next_steps_short"] = rep["next_steps_short"] * 3
    return case, src, rep


def test_the_checker_finds_every_kind_of_hit() -> None:
    case, src, rep = bad_report()
    codes = {c for c, _, _ in brief.violations(rep, src, case)}
    assert {
        "in_short_too_many",
        "in_short_line_too_long",
        "symptoms_too_many",
        "symptom_first_person",
        "symptom_in_other_group",
        "unsupported_frequency_word",
        "banned_label",
        "conditions_too_many",
        "next_steps_too_many",
        "wrong_attention_count",
    } <= codes


def test_the_checker_fixes_what_it_finds_and_logs_codes_only() -> None:
    case, src, rep = bad_report()
    fixes = brief.enforce(rep, case, src)
    assert brief.violations(rep, src, case) == []
    assert {f.code for f in fixes} >= {
        "in_short_too_many",
        "symptoms_too_many",
        "symptom_first_person",
        "unsupported_frequency_word",
        "banned_label",
    }
    assert all(f.detail == "fixed automatically" for f in fixes), (
        "the log carries codes, never the person's words"
    )


def test_a_report_that_is_too_long_is_trimmed_to_the_budget() -> None:
    case, src, rep = reg("SEVO-REG-FEVER-003")
    rep = copy.deepcopy(rep)
    for _ in range(3):
        rep["in_short"][0]["text"]["en"] = " ".join(["word"] * 14)
    rep["rx_lines"] = [dict(rep["rx_lines"][0], text={"en": " ".join(["long"] * 28)}) for _ in range(20)]
    fixes = brief.enforce(rep, case, src)
    assert brief.length_words(brief.default_view(rep)) <= brief.MAX_DEFAULT_WORDS or any(
        f.code == "default_view_too_long" for f in fixes
    )


def test_shorten_cuts_at_a_clause_and_never_ends_on_a_connecting_word() -> None:
    long = "Because the fever has lasted about 17 days, the cough is also there and the CRP is raised, which is common."
    out = brief.shorten(long, 12)
    assert brief.n_words(out) <= 12 and not out.rstrip(".").endswith(("and", "the", "which"))
    assert brief.shorten("short text", 12) == "short text"


def test_the_lessons_for_the_short_report_exist_and_point_at_a_regression_case() -> None:
    import yaml

    lessons = {
        x["id"]: x
        for x in yaml.safe_load((REG.parent.parent / "registry" / "lessons.yaml").read_text())["lessons"]
    }
    for lid in ("L020", "L021", "L022", "L023", "L024", "L025"):
        assert (REG / lessons[lid]["case"] / "regression.yaml").is_file()
