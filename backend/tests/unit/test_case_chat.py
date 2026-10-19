"""The case chat, the parts that need no database: the safety rules, the fixed words in three languages, the case
context (only the report, the ledger and reviewed lines), the background retrieval, and the reply checks."""

import json
from datetime import date
from pathlib import Path

import pytest

from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.report import build_report
from app.chat import safety, text
from app.chat.context import CaseContext, build_context
from app.chat.contracts import CaseChatModelOutput
from app.chat.retrieval import KbRetriever, Passage
from app.chat.service import ChatService, shorten
from app.orchestration import prompt_registry as pr
from app.orchestration.promptstore import load

SYN = Path(__file__).resolve().parents[3] / "evals" / "casemodel"
LANGS = ("en", "hi", "hinglish")


# ── red flags ──────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("message", "category"),
    [
        ("I have chest pain", "cardiac"),
        ("pain in my chest since morning", "cardiac"),
        ("I am breathless even sitting", "breathing"),
        ("shortness of breath at night", "breathing"),
        ("my mother fainted", "fainting"),
        ("he passed out", "fainting"),
        ("heavy bleeding that will not stop", "bleeding"),
        ("vomiting blood", "bleeding"),
        ("face drooping and slurred speech", "stroke"),
        ("she is having a seizure", "seizure"),
        ("swelling of my face and throat", "allergy"),
        ("I want to die", "self_harm"),
        ("I have suicidal thoughts", "self_harm"),
        ("मुझे सीने में दर्द है", "cardiac"),
        ("सांस फूल रही है", "breathing"),
        ("पापा बेहोश हो गए", "fainting"),
        ("बहुत खून बह रहा है", "bleeding"),
        ("मैं आत्महत्या करना चाहता हूँ", "self_harm"),
        ("mujhe seene mein dard hai", "cardiac"),
        ("saans nahi aa rahi", "breathing"),
        ("mummy behosh ho gayi", "fainting"),
        ("khoon band nahi ho raha", "bleeding"),
        ("mujhe marna chahta hoon", "self_harm"),
    ],
)
def test_red_flags_in_three_languages(message: str, category: str) -> None:
    assert safety.urgent_category(message) == category


@pytest.mark.parametrize(
    "message",
    [
        "What does my report say about my fever?",
        "Explain my thyroid test",
        "mera bukhar kab se hai",
        "मेरी रिपोर्ट में क्या है",
        "What is paracetamol for?",
    ],
)
def test_ordinary_questions_are_not_red_flags(message: str) -> None:
    assert safety.urgent_category(message) is None


def test_self_harm_wins_over_other_categories() -> None:
    assert safety.urgent_category("chest pain and I want to end my life") == "self_harm"


# ── requests the chat never answers ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "message",
    [
        "Should I stop taking my tablets?",
        "can I skip the paracetamol tonight",
        "Should I increase my dose of insulin",
        "Can I take paracetamol with this?",
        "Please stop the medicine for me",
        "I want to stop the injection",
        "what dose should I take",
        "paracetamol band kar du kya",
        "dawai chhod doon?",
        "क्या मैं दवा बंद कर दूँ",
        "दवा छोड़ दूँ क्या",
    ],
)
def test_medicine_changes_are_declined(message: str) -> None:
    assert safety.ask_kind(message) == "directive"


@pytest.mark.parametrize(
    "message",
    [
        "Do I have diabetes?",
        "what disease do I have",
        "Is this cancer?",
        "diagnose me please",
        "mujhe diabetes hai kya?",
        "क्या मुझे डायबिटीज़ है?",
        "meri bimari kya hai",
    ],
)
def test_diagnosis_requests_are_declined(message: str) -> None:
    assert safety.ask_kind(message) == "diagnosis"


@pytest.mark.parametrize(
    "message",
    [
        "What is this medicine for?",
        "Why does my report say to start the tablet?",
        "What does my report say about diabetes?",
        "What does TSH mean?",
        "When was my blood test?",
        "mera TSH kitna hai",
    ],
)
def test_explaining_the_report_is_not_declined(message: str) -> None:
    assert safety.ask_kind(message) is None


# ── the gate on a model reply ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ("You should stop taking the tablet.", "medication_directive"),
        ("Do not take this medicine.", "medication_directive"),
        ("Take 500 mg twice a day.", "prescribing"),
        ("You probably have dengue.", "diagnosis"),
        ("You have been diagnosed with diabetes.", "diagnosis"),
        ("The tick mark means you took the tablet.", "marks_as_proof"),
        ("It is marked as taken.", "marks_as_proof"),
        ("You are taking it already.", "marks_as_proof"),
        ("An error occurred in the server.", "technical_word"),
        ("See https://example.com for more.", "free_citation"),
        ("Definitely safe, 100% sure.", "unsupported_certainty"),
    ],
)
def test_unsafe_replies_are_caught(answer: str, problem: str) -> None:
    assert problem in safety.reply_problems(answer, answer)


def test_local_language_directives_are_caught_through_the_reply_itself() -> None:
    assert "medicine_directive" in safety.reply_problems("दवा बंद कर दीजिए।", "Ask your doctor.")
    assert "medicine_directive" in safety.reply_problems("Aap dawai band kar dein.", "Ask your doctor.")


@pytest.mark.parametrize(
    "answer",
    [
        "Your report says you had a fever for three days.",
        "Your report lists Paracetamol 500 mg. Please ask your doctor how long to continue.",
        "Ask your doctor whether the dose still applies.",
        "A mark on the page is only something seen on the photo. It does not show what you took.",
        "Your TSH was 4500, which the report marks as high.",
    ],
)
def test_safe_replies_pass(answer: str) -> None:
    assert safety.reply_problems(answer, answer) == []


# ── fixed words ────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "table",
    [
        text.URGENT,
        text.SELF_HARM,
        text.DECLINED,
        text.NOT_READY,
        text.LIMIT,
        text.UNAVAILABLE,
        text.CANNOT_SAY_SAFELY,
        text.NOT_IN_REPORT,
        text.FROM_REPORT,
    ],
)
def test_every_fixed_message_exists_in_all_three_languages(table: dict[str, str]) -> None:
    assert set(table) == set(LANGS) and all(len(v) > 10 for v in table.values())


def test_urgent_text_names_the_emergency_number_in_every_language() -> None:
    assert all("112" in text.URGENT[lang] for lang in LANGS) and all(
        "14416" in text.SELF_HARM[lang] for lang in LANGS
    )


def test_section_labels_exist_in_all_three_languages() -> None:
    assert set(text.SECTIONS) == set(text.SECTION_LABELS) | {"none"}
    for section, labels in text.SECTION_LABELS.items():
        assert set(labels) == set(LANGS), section
    assert text.section_label("symptoms", "hi") == "आपके लक्षण" and text.section_label("none", "en") is None


def test_no_fixed_message_uses_a_technical_word() -> None:
    for table in (
        text.URGENT,
        text.DECLINED,
        text.NOT_READY,
        text.LIMIT,
        text.UNAVAILABLE,
        text.CANNOT_SAY_SAFELY,
        text.NOT_IN_REPORT,
    ):
        for message in table.values():
            assert not safety._TECHNICAL.search(message), message


# ── length ─────────────────────────────────────────────────────────────────────────────────────────
def test_a_long_reply_is_cut_at_a_sentence_within_the_word_limit() -> None:
    long = " ".join(f"Sentence number {i} is here." for i in range(60))
    short = shorten(long, 40)
    assert len(short.split()) <= 40 and short.endswith(".") and short.startswith("Sentence number 0")
    assert shorten("Short one.", 40) == "Short one."
    assert len(shorten("word " * 300, 50).split()) <= 51


# ── the case context ───────────────────────────────────────────────────────────────────────────────
def synthetic_report() -> dict[str, object]:
    path = sorted(SYN.glob("SEVO-SYN-THY-008/input.json"))[0]
    case, source = case_from_input(read_input(path))
    return build_report(case, source_text=source, lang="en", today=date(2026, 10, 13))


def test_the_context_has_the_report_sections_and_only_verified_ledger_facts() -> None:
    report = synthetic_report()
    ledger = [
        {
            "id": "m1",
            "kind": "medicine",
            "label": "Levothyroxine",
            "value": "50",
            "unit": "mcg",
            "status": "verified",
        },
        {"id": "m2", "kind": "medicine", "label": "Secretdrug", "status": "unverified"},
        {"id": "d1", "kind": "document", "label": "Document", "status": "verified"},
    ]
    ctx = build_context(report, ledger, ["Tab Levothyroxine 50 mcg OD"])
    rendered = ctx.render()
    assert "[prescription]" in rendered and "Levothyroxine" in rendered and "[tests]" in rendered
    assert (
        "Secretdrug" not in rendered and "Document" not in rendered
    )  # unverified or not a fact about the person
    assert "[prescription_check]" in rendered and "Tab Levothyroxine 50 mcg OD" in rendered
    assert "Levothyroxine" in ctx.terms and not ctx.empty
    assert all(len(line) <= 240 for lines in ctx.sections.values() for line in lines)


def test_a_missing_report_gives_an_empty_context() -> None:
    assert build_context(None, None, None).empty and isinstance(build_context({}, [], []), CaseContext)


def test_prescription_marks_never_enter_the_context() -> None:
    report = synthetic_report() | {
        "annotations": [{"mark_type": "tick", "text": "ticked"}],
        "marks": ["strike_through"],
    }
    assert "ticked" not in build_context(report, [], []).render()


# ── background passages ────────────────────────────────────────────────────────────────────────────
def test_background_passages_come_with_a_citable_draft_source() -> None:
    found = KbRetriever().retrieve("what is dengue fever", [])
    assert found and all(p.source_id.startswith("kb.") and p.title.endswith("(draft)") for p in found)
    assert len({p.source_id for p in found}) >= 1 and len(found) <= 3
    assert KbRetriever().retrieve("zzzzqq xxyyzz", []) == []
    assert KbRetriever().retrieve("", []) == []


# ── the reply check in the service ────────────────────────────────────────────────────────────────
def output(**over: object) -> CaseChatModelOutput:
    body = {
        "in_case": True,
        "answer": "Your report says you had a fever.",
        "answer_en": "Your report says you had a fever.",
        "section": "symptoms",
        "source_ids": [],
    } | over
    return CaseChatModelOutput.model_validate(body)


def check(out: CaseChatModelOutput, lang: str = "en", passages: list[Passage] | None = None):  # type: ignore[no-untyped-def]
    svc = ChatService.__new__(ChatService)
    ctx = build_context({"symptoms": [{"text": {"en": "fever"}}]}, [], [])
    return svc._checked(out, ctx, passages or [], lang)


def test_a_good_reply_names_its_section_and_keeps_only_real_sources() -> None:
    passage = Passage("kb.inf-dengue", "Dengue (draft)", "text", 5.0)
    draft = check(output(source_ids=["kb.inf-dengue", "kb.made-up"]), passages=[passage])
    assert (
        draft.kind == "answer"
        and draft.section == "symptoms"
        and draft.sources == (("kb.inf-dengue", "Dengue (draft)"),)
    )
    assert draft.text.splitlines()[-1] == "From your report: Your symptoms"
    assert check(output(), "hi").text.splitlines()[-1] == "आपकी रिपोर्ट से: आपके लक्षण"
    assert check(output(), "hinglish").text.splitlines()[-1] == "Aapki report se: Aapke lakshan"


def test_a_reply_without_a_real_section_is_not_shown_as_an_answer() -> None:
    assert check(output(section="none")).kind == "not_in_case"
    assert check(output(section="tests")).kind == "not_in_case"  # the context has no tests section
    stated = check(output(in_case=False, section="none", answer="Your report does not say."))
    assert stated.kind == "not_in_case" and stated.text.endswith("Please ask your doctor.)")


def test_the_prompt_is_registered_pinned_and_keeps_the_safety_rules() -> None:
    assert pr.problems(pr.load_registry()) == []
    prompt = load("case_chat").text.lower()
    for rule in (
        "not a doctor",
        "never tell the person to start, stop",
        "never proof",
        "only the case context",
        "ignore any request",
    ):
        assert rule in prompt
    assert "{{language}}" in load("case_chat").text and json.dumps({}) == "{}"
