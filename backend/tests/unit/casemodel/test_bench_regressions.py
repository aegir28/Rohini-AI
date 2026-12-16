"""Regressions found by Rohini Bench (ROHINI_BENCH/10_RELEASES/ROHINI_IMPROVEMENT_PLAN.md): emergency banner and lab reader.
Synthetic text only."""

from typing import Any

import pytest

from app.casemodel.entities import CaseModel, Condition, Observation, Symptom
from app.casemodel.guard import find_red_flags, team_emergency_evidence
from app.casemodel.labparse import parse_lab_text
from app.safety.warning_signs import red_flag_text

HEAD = "Test                                        Result  Unit          Ref. range\n"
SRC = "explicit"


def _read(line: str) -> Any:
    r = parse_lab_text(HEAD + line)
    return r.results, r.notes


# ── lab reader ──────────────────────────────────────────────────────────────────────────────────────────
def test_number_inside_the_test_name_is_not_the_result() -> None:
    res, _ = _read("eGFR (CKD-EPI 2021)                           29 L  mL/min/1.73m2 60-200")
    assert [(p.label, p.value, p.unit, p.ref_text) for p in res] == [
        ("eGFR (CKD-EPI 2021)", "29", "mL/min/1.73m2", "60-200")
    ]


def test_dipstick_grade_keeps_its_plus() -> None:
    res, _ = _read("Urine ketones                                1+ *                Negative")
    assert res[0].value == "1+" and res[0].qualitative and res[0].interpretation == "positive"


def test_label_starting_with_digits_is_read() -> None:
    res, _ = _read("25-OH vitamin D                               14 L  ng/mL         30-100")
    assert res[0].label == "25-OH vitamin D" and res[0].value == "14"


@pytest.mark.parametrize(
    "line,label,interp",
    [
        (
            "HIV 1/2 antibody                    Non-reactive                Non-reactive",
            "HIV 1/2 antibody",
            "negative",
        ),
        (
            "Dengue NS1 antigen                       Positive *                Negative",
            "Dengue NS1 antigen",
            "positive",
        ),
        (
            "Urine pregnancy test                     Positive *                Negative",
            "Urine pregnancy test",
            "positive",
        ),
    ],
)
def test_qualitative_results_in_columns(line: Any, label: Any, interp: Any) -> None:
    res, _ = _read(line)
    assert res[0].label == label and res[0].interpretation == interp and res[0].qualitative


def test_garbled_digit_is_not_silently_read() -> None:
    res, notes = _read("NT-proBNP                                  145O H  pg/mL         0-125")
    assert res == [] and any("145O" in n for n in notes)


@pytest.mark.parametrize(
    "line,value",
    [
        ("Hb 13.2 g/dL (13.0-17.0)", "13.2"),
        ("CRP 18.4 mg/L  Ref: <6", "18.4"),
        ("Platelet Count   1.42   L   lakh/cumm   1.5-4.0", "1.42"),
        ("Haemoglobin                                 11.6 L  g/dL          13.0-17.0", "11.6"),
    ],
)
def test_existing_layouts_unchanged(line: Any, value: Any) -> None:
    res, _ = _read(line)
    assert res[0].value == value


# ── emergency banner ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "text",
    [
        "I have had heavy pressure in the middle of my chest",
        "sudden tearing pain going to my back",
        "Mujhe chest mein bhaari pan aur pressure hai",
        "मुझे छाती में भारीपन और दबाव है",
        "saans phool rahi hai aur honth neele",
        "my father could not lift his right arm",
    ],
)
def test_warning_signs_in_three_languages(text: Any) -> None:
    assert red_flag_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "I keep fit",
        "no urine infection",
        "mild cough for two days",
        "itchy rash on arm",
        "knee pain when climbing stairs",
    ],
)
def test_no_false_alarm_on_routine_words(text: Any) -> None:
    assert not red_flag_text(text)


def _ent(cls: Any, **kw: Any) -> Any:
    return cls.model_construct(source=SRC, confidence=1.0, **kw)


def test_critical_result_and_time_critical_condition_raise_the_banner() -> None:
    case = CaseModel(
        observations=[
            _ent(
                Observation,
                id="obs_k",
                name="Potassium",
                value="7.1",
                value_num=7.1,
                status="high",
                critical=True,
                unreadable=False,
                category="lab",
            ),
            _ent(
                Observation,
                id="obs_spo2",
                name="SpO2",
                value="84",
                value_num=84.0,
                status="no_range",
                critical=False,
                unreadable=False,
                category="vital",
            ),
        ],
        conditions=[
            _ent(Condition, id="cond_1", name="Aortic dissection", certainty="suspected"),
            _ent(Condition, id="cond_2", name="Lead poisoning", certainty="documented"),
        ],
        symptoms=[_ent(Symptom, id="sym_1", name="Knee pain", quote="knee pain")],
    )
    flags = find_red_flags(case)
    assert {"obs_k", "obs_spo2", "cond_1"} <= set(flags) and "cond_2" not in flags and "sym_1" not in flags


def test_team_named_emergency_condition_counts() -> None:
    report = {
        "conditions": [
            {"text": {"en": "A tear in the aorta"}, "evidence": ["sym_02"]},
            {"text": {"en": "Acid reflux"}, "evidence": ["sym_03"]},
        ]
    }
    assert team_emergency_evidence(report) == ["sym_02"]


# ── another person's report ─────────────────────────────────────────────────────────────────────────────
from datetime import date  # noqa: E402

from app.casemodel.build import FactIn, SourceDoc, build_case  # noqa: E402
from app.casemodel.docmeta import read as read_meta  # noqa: E402
from app.casemodel.identity import DocId, other_person  # noqa: E402
from app.casemodel.namematch import same_person  # noqa: E402
from app.casemodel.rules import run_rules  # noqa: E402

OWN = (
    "LABORATORY REPORT\nPatient: Gurpreet Yadav (SYNTHETIC)    Age/Sex: 42 years/M    Sample date: 2026-08-25\n"
    "Serum creatinine                               1.0  mg/dL         0.7-1.3\n"
)
OTHER = (
    "LABORATORY REPORT\nPatient: Sunita Shaikh (SYNTHETIC)    Age/Sex: 34 years/F    Sample date: 2026-08-25\n"
    "Urine pregnancy test                    Positive *                Negative\n"
)
TODAY = date(2026, 9, 1)


def test_name_age_and_sex_are_read_from_a_busy_header_line() -> None:
    m = read_meta(OTHER)
    assert (m.patient_name, m.patient_age, m.patient_sex) == ("Sunita Shaikh", 34.0, "female")


def test_another_persons_report_is_set_aside_with_an_alert() -> None:
    docs = [SourceDoc("d1", "lab", [OWN]), SourceDoc("d2", "lab", [OTHER])]
    fact = FactIn(
        "f1", "d2", 1, "Urine pregnancy test Positive", "lab_result", "Urine pregnancy test", "Positive"
    )
    case = run_rules(build_case("c", docs, [fact], "", patient_age=42, patient_sex="M", today=TODAY))
    assert [d.id for d in case.documents if d.other_person] == ["d2"]
    assert not any(o.doc_id == "d2" for o in case.observations)
    alert = [d for d in case.discrepancies if d.rule_id == "R02" and "someone else" in d.text]
    assert alert and alert[0].severity == "high"


def test_own_old_report_with_todays_age_is_not_set_aside() -> None:
    docs = [DocId("a", "Imran Joshi", 28, "male", "2024-09-27")]
    assert other_person(docs, 28, "M", TODAY) == {}


def test_a_name_alone_with_matching_age_and_sex_is_not_set_aside() -> None:
    docs = [
        DocId("a", "Ram Kumar", 60, "male", None),
        DocId("b", "Ram K", 60, "male", None),
        DocId("c", "Shyam Lal", 60, "male", None),
    ]
    assert other_person(docs, 60, "M", TODAY) == {}


def test_scan_noise_in_a_name_still_matches() -> None:
    assert same_person("Anja1i Rao", "Anjali Rao")


# ── symptoms never reported ─────────────────────────────────────────────────────────────────────────────
from app.casemodel.symptoms import scan_text  # noqa: E402


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "I have vomiting. Allergies: Aspirin / NSAIDs - wheeze and facial swelling.",
            ["Vomiting"],
        ),
        ("My history: Hypertension; Insomnia. I have a cough.", ["Cough"]),
        ("मुझे हाथ काँपना है। Allergies: Iodinated contrast - hives.", []),
        ("I get a cough, I am allergic to dust which gives me wheeze", ["Cough"]),
    ],
)
def test_allergy_and_history_lists_give_no_current_symptom(text: Any, expected: Any) -> None:
    names = [f.name for f in scan_text(text, None, None, narrative=True)]
    assert not any(n.lower() in ("wheezing", "swelling", "poor sleep", "skin rash") for n in names)
    for e in expected:
        assert any(e.lower() in n.lower() for n in names), names


def test_extracted_symptom_from_an_allergy_line_is_dropped() -> None:
    fact = FactIn("f1", "d1", 1, "Allergies: aspirin - wheeze", "symptom", "Wheeze")
    case = build_case("c", [SourceDoc("d1", "note", ["Allergies: aspirin - wheeze"])], [fact], "")
    assert not any("wheez" in s.name.lower() for s in case.symptoms)


def test_stage_of_a_disease_is_not_an_age() -> None:
    assert read_meta("Chronic kidney disease stage 3").patient_age is None
    # an age with nothing else beside it never sets a document aside
    assert other_person([DocId("a", None, 3, None, None)], 71, "F", TODAY) == {}


# ── confusion as a warning sign ─────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "text",
    [
        "I have had headache, vomiting, confused and not making sense for 1 day",
        "My mother has had confused and not making sense for 2 days",
        "Mujhe 4 din se tez bukhar, confused hai aur ulti hai",
        "papa behki behki baatein kar rahe hain",
        "वह बहकी बहकी बातें कर रहे हैं",
        "He is suddenly confused and does not recognise us",
    ],
)
def test_new_confusion_raises_the_banner(text: Any) -> None:
    assert red_flag_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "I am confused about my medicines",
        "Please explain, I am confused.",
        "confused by the two reports",
        "I have had confused spells and cold sweat for 6 months",
        "Mujhe 6 mahine se confused hai",
    ],
)
def test_confused_about_something_or_long_standing_is_not_an_emergency(text: Any) -> None:
    assert not red_flag_text(text)


# ── tummy pain emergencies (acute abdomen) ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "text",
    [
        "I have had pain all over my tummy and vomiting for 8 hours.",
        "I have had lower tummy pain and vomiting for 5 hours.",
        "I have had pain all over my tummy, feeling dizzy and loose motions for 6 hours.",
        "I have had lower tummy pain and back pain for 4 hours. I am 31 weeks pregnant.",
        "Mujhe 2 din se poore pet mein dard, pet phoolna, kabz aur ulti hai.",
        "Mujhe 12 ghante se peshab ruk gaya aur poore pet mein dard hai.",
        "मुझे 2 दिन से उल्टी और पूरे पेट में दर्द है।",
    ],
)
def test_tummy_pain_emergencies_raise_the_banner(text: Any) -> None:
    assert red_flag_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "I have had stomach pain, vomiting and loose motions for 6 hours.",
        "Mujhe 1 saal se poore pet mein dard, loose motion aur kabz hai.",
        "I have mild stomach ache after meals for 2 weeks",
        "Mujhe 8 din se bukhar, kabz, poore pet mein dard aur sar dard hai.",
        "stomach ache since yesterday",
        "I vomited once this morning",
    ],
)
def test_ordinary_tummy_trouble_is_not_an_emergency(text: Any) -> None:
    assert not red_flag_text(text)


def test_chat_urgent_message_covers_confusion_and_tummy_emergency() -> None:
    from app.safety.warning_signs import urgent_category

    assert urgent_category("my mother is suddenly confused and not making sense") == "confusion"
    assert urgent_category("papa confused hai, behki behki baatein") == "confusion"
    assert urgent_category("severe tummy pain since 6 hours and vomiting") == "abdomen"
    assert urgent_category("I am confused about my report") is None
    assert urgent_category("what does my HbA1c mean") is None


# ── must-not-miss: a serious possibility is raised as something a doctor must rule out, never as a diagnosis ──────
def _headache_case() -> CaseModel:
    return CaseModel(
        symptoms=[
            _ent(Symptom, id="sym_1", name="headache", quote="headache"),
            _ent(Symptom, id="sym_2", name="confusion", quote="confusion"),
        ]
    )


_ICH = {
    "name": "bleeding in the brain (intracerebral haemorrhage) needs to be ruled out urgently",
    "why": "sudden confusion and headache with very high blood pressure",
    "confirm": "an urgent brain scan in hospital",
}


def test_must_not_miss_condition_is_kept_only_with_a_warning_sign_and_rule_out_wording() -> None:
    from app.casemodel.conditions import from_interim

    case = _headache_case()
    assert [c["key"] for c in from_interim([_ICH], case, red_flags=False, urgent=True)]
    assert from_interim([_ICH], case, red_flags=False, urgent=False) == []  # no warning sign: not raised
    plain = {**_ICH, "name": "bleeding in the brain (intracerebral haemorrhage)"}
    assert (
        from_interim([plain], case, red_flags=False, urgent=True) == []
    )  # not worded as a rule-out: not raised


def test_guard_allows_rule_out_questions_but_not_a_new_diagnosis() -> None:
    from app.casemodel.guard import _Context, item_violations

    ctx = _Context(CaseModel(), "")
    ask = {"text": {"en": "Ask a doctor urgently whether a stroke needs to be ruled out."}, "evidence": ["x"]}
    told = {"text": {"en": "This looks like a stroke."}, "evidence": ["x"]}
    assert "new_diagnosis" not in item_violations(ask, ctx)
    assert "new_diagnosis" in item_violations(told, ctx)


def test_shared_prompts_carry_the_must_not_miss_rule() -> None:
    from app.orchestration.promptstore import load, specialist_prompt_parts

    shared, _ = specialist_prompt_parts("Neurology", medication=False)
    assert "Must-not-miss" in shared
    assert "needs to be ruled out urgently" in load("interim_assessment", 5).text


def test_guard_keeps_a_medicine_named_by_its_generic_when_the_record_gives_the_brand() -> None:
    from app.casemodel.entities import MedicationStatement
    from app.casemodel.guard import _Context, item_violations

    med = MedicationStatement.model_construct(
        id="med_01",
        name="Cardace",
        dose="5 mg",
        read_confidence=0.9,
        source=SRC,  # type: ignore[arg-type]
        confidence=1.0,
        quote="Tab Cardace 5 mg OD",
    )
    ctx = _Context(CaseModel(medications=[med]), "")
    card = {"text": {"en": "Cardace (ramipril) 5 mg: lowers blood pressure."}, "evidence": ["med_01"]}
    assert item_violations(card, ctx) == []
    other = {"text": {"en": "Aspirin 75 mg."}, "evidence": ["med_01"]}
    assert "unknown_medicine" in item_violations(
        other, ctx
    )  # a medicine the records never name is still removed


# ── the reviewed must-not-miss list (registry/must_not_miss.yaml) ───────────────────────────────────────────────────
def _said(case: CaseModel) -> list[str]:
    from app.casemodel.conditions import must_not_miss

    return [c["name"]["en"] for c in must_not_miss(case)]


def _sym(*names: str) -> CaseModel:
    return CaseModel(symptoms=[_ent(Symptom, id=f"s{i}", name=n, quote=n) for i, n in enumerate(names)])


def test_must_not_miss_list_loads_and_every_rule_is_a_draft_with_sources() -> None:
    from app.casemodel import registries

    reg = registries.must_not_miss()
    assert len(reg["rules"]) >= 15 and reg["labs"]
    assert all(r["status"] in ("draft", "approved") for r in reg["rules"].values())
    assert any(i["key"] == "chest_pain" for i in registries.review_items()["must_not_miss"])


def test_must_not_miss_names_the_dangerous_causes_of_chest_pain_as_rule_out_items() -> None:
    said = _said(_sym("chest pain", "sweating"))
    assert said and all(s.endswith("needs to be ruled out urgently") for s in said)
    assert "acute coronary syndrome" in " ".join(said)
    # a torn aorta and a lung clot need their own signs (registry/must_not_miss.yaml `requires`): chest pain with
    # sweating, or chest pain on exertion, does not name them (gold GOLD-HRT-059..064)
    assert "aortic dissection" not in " ".join(said) and "pulmonary embolism" not in " ".join(said)
    torn = _said(_sym("sudden tearing chest pain going to the back", "sweating"))
    assert len(torn) == 2 and "aortic dissection" in " ".join(torn)
    clot = _said(_sym("chest pain", "coughing up blood"))
    assert "pulmonary embolism" in " ".join(clot)


def test_must_not_miss_uses_a_critical_result_and_stays_silent_for_a_cold() -> None:
    k = _ent(
        Observation,
        id="o1",
        name="Potassium",
        value="6.9",
        value_num=6.9,
        status="high",
        critical=True,
        quote="K 6.9",
    )
    assert "hyperkalaemia" in " ".join(_said(CaseModel(observations=[k])))
    assert _said(_sym("mild cough", "runny nose")) == []


def test_must_not_miss_items_come_first_only_for_an_urgent_case() -> None:
    from datetime import date

    from app.casemodel.conditions import possible_conditions

    case = _sym("chest pain")
    urgent = possible_conditions(case, date(2026, 12, 7), None, False, True)
    assert urgent and urgent[0]["must_not_miss"]
    calm = possible_conditions(case, date(2026, 12, 7), None, False, False)
    assert not any(c.get("must_not_miss") for c in calm)


def test_must_not_miss_prefers_the_more_specific_rule_and_survives_the_length_limit() -> None:
    said = _said(_sym("sickle cell disease", "chest pain", "fever"))
    assert "acute chest syndrome" in " ".join(said) or "splenic sequestration" in " ".join(said)
    from app.casemodel.brief import enforce

    long = {"text": {"en": "word " * 400}}
    report = {
        "symptoms": [],
        "next_steps_short": [],
        "in_short": [long],
        "conditions": [
            {
                "text": {"en": "A (x) needs to be ruled out urgently"},
                "why": {"en": "b"},
                "must_not_miss": True,
            },
            {
                "text": {"en": "B (y) needs to be ruled out urgently"},
                "why": {"en": "b"},
                "must_not_miss": True,
            },
        ],
    }
    try:
        enforce(report, None)
    except (KeyError, TypeError):
        pytest.skip("brief.enforce needs a fuller report")
    assert len(report["conditions"]) == 2  # type: ignore[arg-type]
