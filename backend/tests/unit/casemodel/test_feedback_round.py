"""User feedback round: symptoms found by Rohini AI itself, what doctors usually consider, simple prescription and test
cards, glossary, analysis profiles per item and case type, and the safety rules around them. Offline, no model."""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.casemodel import cards, conditions, glossary, profiles, regress, symptoms
from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.guard import DIAGNOSIS_AS_FACT
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "regressions"
TODAY = date(2026, 10, 12)


def input_of(case_id: str) -> dict[str, Any]:
    spec = regress.load(ROOT / case_id)
    return read_input((ROOT / case_id / spec.get("input", "input.json")).resolve())


def report_of(case_id: str, interim: dict[str, Any] | None = None, lang: str = "en") -> dict[str, Any]:
    case, src = case_from_input(input_of(case_id))
    return build_report(case, source_text=src, today=TODAY, interim=interim, lang=lang)


def en(node: Any) -> Any:
    if isinstance(node, dict):
        return (
            node["en"]
            if "en" in node
            else {k: en(v) for k, v in node.items() if k not in ("evidence", "badge")}
        )
    if isinstance(node, list):
        return [en(x) for x in node]
    return node


FEVER, FEVER2, DM, ACC = "SEVO-REG-FEVER-001", "SEVO-REG-FEVER-002", "SEVO-REG-DM-001", "SEVO-REG-ACC-001"


# ── shorthand and symptoms ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("text", "days"),
    [
        ("cough x 3/7", 3),
        ("fever x 2/52", 14),
        ("cough for 5 days", 5),
        ("cold since yesterday", 1),
        ("fever for about 2 weeks", 14),
        ("pain x 1/12", 30),
        ("cough since last week", 7),
        ("no duration here", None),
        ("tired and feeling thirsty a lot", None),
    ],
)
def test_durations_in_indian_shorthand_and_plain_words(text: str, days: int | None) -> None:
    assert symptoms.days_in(text) == days


def test_short_forms_are_read_in_plain_words() -> None:
    assert glossary.expand_terms("Dx URTI") == "Dx infection of the nose and throat"
    assert glossary.plain_dose("BD") == "twice a day"
    assert glossary.plain_dose("1-0-1") == "twice a day (in the morning, at night)"
    assert glossary.plain_dose("SOS") == "only if needed"


def test_symptoms_come_from_the_documents_when_the_person_typed_nothing() -> None:
    rep = report_of(FEVER2)
    names = [i["text"]["en"].lower() for i in rep["symptoms"]]
    assert any(n.startswith("fever") for n in names) and any(n.startswith("cough") for n in names)
    assert any(n.startswith("body ache") for n in names)
    assert all(i["from"] == "records" for i in rep["symptoms"])


def test_the_same_symptom_from_two_sources_is_one_with_the_longest_duration() -> None:
    rep = report_of(FEVER)
    fever = [i for i in rep["symptoms"] if i["key"] == "fever"]
    assert len(fever) == 1 and fever[0]["days"] == 17 and fever[0]["from"] == "both"
    assert "on and off" in fever[0]["text"]["en"]


def test_a_temperature_is_a_fever_and_a_low_oxygen_level_is_trouble_breathing() -> None:
    assert [f.key for f in symptoms.vital_findings("Temperature 101.2 F", "d", None)] == ["fever"]
    assert [f.key for f in symptoms.vital_findings("Temp: 38.4 C", "d", None)] == ["fever"]
    assert symptoms.vital_findings("Temperature 98.4 F", "d", None) == []
    assert [f.key for f in symptoms.vital_findings("SpO2 90%", "d", None)] == ["breathless"]
    assert symptoms.vital_findings("SpO2 98%", "d", None) == []


def test_a_negated_symptom_is_never_listed() -> None:
    found = symptoms.scan_text("C/O fever, no cough, denies vomiting", "d", None)
    assert [f.key for f in found] == ["fever"]


def test_two_sides_of_the_body_are_two_symptoms() -> None:
    case, _ = case_from_input(read_input(ROOT.parent / "casemodel" / "SEVO-SYN-NEU-012" / "input.json"))
    assert len([s for s in case.symptoms if s.key == "weakness"]) == 2


def test_symptoms_are_grouped_in_simple_words() -> None:
    rep = report_of(FEVER)
    groups = {g["id"]: g["title"]["en"] for g in rep["symptom_groups"]}
    assert (
        groups["nose_throat"] == "Nose and throat"
        and groups["chest"] == "Chest"
        and groups["whole_body"] == "Whole body"
    )
    assert {i["group"] for i in rep["symptoms"]} <= set(groups)


# ── what doctors usually consider ──────────────────────────────────────────────────────────────────────
def test_the_fever_case_names_viral_sinus_and_chest_never_the_brain() -> None:
    rep = report_of(FEVER)
    names = [c["text"]["en"].lower() for c in rep["conditions"]]
    assert (
        any("viral" in n for n in names)
        and any("sinus" in n for n in names)
        and any("chest" in n for n in names)
    )
    assert not any("neuro" in n or "brain" in n for n in names)
    assert len(rep["conditions"]) <= 3
    for c in rep["conditions"]:
        assert c["why"]["en"].startswith("Because") and c["confirm"] and c["evidence"]
    assert (
        rep["conditions_note"]["en"]
        == "These are possibilities to discuss with your doctor, not a diagnosis."
    )


def test_one_signal_is_never_enough() -> None:
    case, _ = case_from_input(input_of(FEVER))
    case.symptoms = [s for s in case.symptoms if s.key == "headache"]
    assert conditions.baseline(case, TODAY) == []


def test_the_interim_doctors_conditions_are_filtered_by_the_whole_case() -> None:
    interim = {
        "conditions": [
            {"name": "A sinus infection", "why": "blocked nose and headache together", "confirm": "an exam"},
            {"name": "Brain tumour", "why": "headache", "confirm": "an MRI of the brain"},
            {"name": "Epilepsy", "why": "headache", "confirm": "an EEG"},
            {"name": "A stomach ulcer", "why": "completely unrelated words", "confirm": "an endoscopy"},
        ]
    }
    rep = report_of(FEVER, interim=interim)
    names = [c["text"]["en"] for c in rep["conditions"]]
    assert names == ["A sinus infection"]


def test_at_most_three_conditions_even_when_more_are_offered() -> None:
    many = [
        {"name": f"Fever condition {n}", "why": "the fever and cough", "confirm": "a test"} for n in range(8)
    ]
    assert len(report_of(FEVER, interim={"conditions": many})["conditions"]) == 3


def test_red_flag_symptoms_are_shown_first_with_112() -> None:
    case, src = case_from_input(input_of(FEVER))
    own = "I have chest pain and difficulty breathing."
    case.symptoms[0].name = own
    # a new symptom with its own sentence: it must not inherit the fever's 17-day duration (banner levels read it)
    case.symptoms[0].quote, case.symptoms[0].duration_days = own, None
    rep = build_report(case, source_text=src + own, today=TODAY)
    assert rep["urgent"]["show"] and "112" in rep["urgent"]["text"]["en"]
    assert rep["red_flags"] and "112" in rep["red_flags"][0]["action"]["en"]


@pytest.mark.parametrize(
    "sentence",
    [
        "You have dengue.",
        "You are suffering from a chest infection.",
        "This is pneumonia.",
        "Your child has asthma.",
    ],
)
def test_a_diagnosis_stated_as_a_fact_is_blocked(sentence: str) -> None:
    assert DIAGNOSIS_AS_FACT.search(sentence)


@pytest.mark.parametrize(
    "sentence",
    [
        "Doctors usually consider a sinus infection.",
        "You have a cough for 2 weeks.",
        "You have had a fever.",
        "It could be a viral infection.",
    ],
)
def test_possibilities_and_symptoms_are_allowed(sentence: str) -> None:
    assert not DIAGNOSIS_AS_FACT.search(sentence)


# ── prescription and test cards ────────────────────────────────────────────────────────────────────────
def test_a_prescription_card_says_what_it_is_for_how_to_take_it_and_when_it_ends() -> None:
    rep = report_of(FEVER)
    card = next(c for c in rep["prescription_cards"] if c["name"] == "Azithromycin")
    assert (
        "bacteria" in card["purpose"]["en"]
        and "once a day" in card["how"]["en"]
        and "3 days" in card["how"]["en"]
    )
    assert card["finished"] is True and card["end_date"] == "2026-10-01" and "finished" in card["ends"]["en"]
    assert rep["prescription"]["follow_up"]["passed"] is True
    assert rep["prescription"]["doctor_wrote"]["text"]["en"].startswith("Your doctor wrote: Viral fever")


def test_a_medicine_the_glossary_does_not_know_never_gets_an_invented_purpose() -> None:
    case, _ = case_from_input(input_of(FEVER))
    med = case.medications[0]
    med.name = "Zorbixin"
    card = cards.medicine_card(med, date(2026, 9, 29), TODAY)
    assert (
        card is not None
        and not card["known_purpose"]
        and "Ask your doctor or pharmacist" in card["purpose"]["en"]
    )


def test_an_unreadable_medicine_gets_no_card() -> None:
    case, _ = case_from_input(input_of(FEVER))
    case.medications[0].name = "UNREADABLE"
    assert cards.medicine_card(case.medications[0], None, TODAY) is None


def test_every_test_has_a_colour_a_word_what_it_measures_and_what_it_means() -> None:
    rep = report_of(FEVER)
    tests = [t for g in rep["test_cards"] for t in g["tests"]]
    crp = next(t for t in tests if t["name"] == "CRP")
    assert crp["status"] == "high" and crp["colour"] == "red" and crp["status_word"]["en"] == "High"
    assert "smoke alarm" in crp["measures"]["en"]
    assert next(t for t in tests if t["name"] == "TLC")["measures"]["en"].startswith("Your body's soldiers")
    assert "Tiny helpers" in next(t for t in tests if t["name"] == "Platelet Count")["measures"]["en"]
    assert "delivery vans" in next(t for t in tests if t["name"] == "Haemoglobin")["measures"]["en"]
    assert all(t["meaning"]["en"] and t["colour"] and t["status_word"]["en"] for t in tests)


def test_a_dengue_ns1_on_day_4_is_judged_by_the_day_of_the_illness() -> None:
    tests = [t for g in report_of(FEVER)["test_cards"] for t in g["tests"]]
    ns1 = next(t for t in tests if "NS1" in t["name"])
    assert (
        ns1["status"] == "negative"
        and "day 4" in ns1["meaning"]["en"]
        and "good time" in ns1["meaning"]["en"]
    )


def test_a_repeated_test_shows_where_it_is_heading() -> None:
    rep = report_of(DM)
    a1c = next(t for g in rep["test_cards"] for t in g["tests"] if t["name"] == "HbA1c")
    assert a1c["trend"]["direction"] == "down" and len(a1c["trend"]["points"]) == 3
    assert "coming down" in a1c["meaning"]["en"]


def test_status_words_split_slightly_from_clearly_out_of_range() -> None:
    case, _ = case_from_input(input_of(FEVER))
    crp = next(o for o in case.observations if "reactive" in o.name.lower())
    assert cards.test_status(crp) == "high"
    crp.value_num, crp.range_high = 7.0, 6.0
    assert cards.test_status(crp) == "slightly_high"


def test_the_glossary_is_complete_in_all_registers() -> None:
    ex = glossary.explanations()
    for section, field in (("symptoms", "name"), ("tests", "measures"), ("medicines", "purpose")):
        for key, entry in ex[section].items():
            for lang in ("en", "hi", "hinglish"):
                assert entry[field].get(lang), f"{section}.{key}.{field}.{lang}"
    for key, entry in ex["conditions"].items():
        assert all(
            entry["name"].get(lang) and entry["confirm"].get(lang) for lang in ("en", "hi", "hinglish")
        ), key
    for g in ex["groups"].values():
        assert all(g.get(lang) for lang in ("en", "hi", "hinglish"))


def test_the_glossary_uses_short_plain_sentences() -> None:
    ex = glossary.explanations()
    for section, field in (("tests", "measures"), ("medicines", "purpose"), ("medicines", "side_effects")):
        for key, entry in ex[section].items():
            text = entry.get(field, {}).get("en", "")
            assert len(text.split()) <= 24, f"{section}.{key}: too long for a 10 year old"


def test_hindi_and_hinglish_cards_are_translated() -> None:
    rep = report_of(FEVER, lang="hi")
    card = rep["prescription_cards"][0]
    assert card["purpose"]["translated"] and card["purpose"]["hi"] != card["purpose"]["en"]
    assert card["how"]["hinglish"] != card["how"]["en"]
    assert rep["symptoms"][0]["text"]["hi"] != rep["symptoms"][0]["text"]["en"]


# ── profiles ───────────────────────────────────────────────────────────────────────────────────────────
def test_the_case_type_is_chosen_from_the_whole_case() -> None:
    kinds = {c: [t["type"] for t in report_of(c)["case_types"]] for c in (FEVER, FEVER2, ACC, DM)}
    assert kinds[FEVER] == ["infection"] and kinds[FEVER2] == ["infection"]
    assert kinds[ACC] == ["injury"] and kinds[DM] == ["long_term"]


def test_the_interim_doctors_case_types_are_used_and_combined() -> None:
    rep = report_of(DM, interim={"case_types": ["long_term", "infection", "not_a_type"]})
    assert [t["type"] for t in rep["case_types"]] == ["long_term", "infection"]
    assert profiles.sections(["long_term", "infection"])[0] == "in_short"


def test_different_cases_get_different_sections_wording_and_questions() -> None:
    reps = {c: report_of(c) for c in (FEVER, ACC, DM)}
    sections = {c: tuple(r["default_sections"]) for c, r in reps.items()}
    assert len(set(sections.values())) == 3, "the three cases must not share one template"
    questions = {c: {q["text"] for q in r["questions"]["current"]} for c, r in reps.items()}
    for a in questions:
        for b in questions:
            if a < b:
                assert not questions[a] & questions[b], f"{a} and {b} share a question"
    assert [v["type"] for v in reps[DM]["visuals"] if v["type"] == "trend_line"], (
        "a long-term case gets a trend chart"
    )
    assert not [v for v in reps[FEVER]["visuals"] if v["type"] == "trend_line"]
    assert "images" in reps[ACC]["default_sections"] and "images" not in reps[FEVER]["default_sections"]


def test_the_diabetes_case_asks_about_the_trend_and_the_yearly_checks() -> None:
    qs = " ".join(q["text"] for q in report_of(DM)["questions"]["current"]).lower()
    assert "hba1c" in qs and "eyes, kidneys and feet" in qs


def test_the_injury_case_asks_about_the_follow_up_x_ray_not_an_infection_test() -> None:
    text = json.dumps(en(report_of(ACC)["questions"])).lower()
    assert "x-ray" in text and "dengue" not in text and "crp" not in text


def test_a_specialist_is_told_the_case_type_and_what_matters_most() -> None:
    block = profiles.prompt_block("fever for 17 days, cough, viral infection")
    assert "short-term infection" in block and "fever pattern" in block
    assert "injury" in profiles.prompt_block("fracture after an accident, x-ray of the finger").lower()


def test_every_item_profile_names_its_checks_and_chart() -> None:
    items = glossary.analysis_profiles()["items"]
    for needed in (
        "lab",
        "infection_test",
        "imaging_report",
        "medical_image",
        "prescription",
        "vitals",
        "ecg",
        "discharge_summary",
        "pathology",
        "symptoms",
    ):
        assert items[needed]["checks"] and items[needed]["explain"] and "chart" in items[needed], needed
    cases = glossary.analysis_profiles()["cases"]
    for name, spec in cases.items():
        assert spec["sections"] and spec["matters_most"] and spec["question_focus"] and spec["label"]["hi"], (
            name
        )
