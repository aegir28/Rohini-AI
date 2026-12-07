# ruff: noqa: F811
"""The case chat on real Postgres with a scripted model: grounded in ONE case, owner-only, safe, limited per case.

The "model" is the fake provider, so nothing here reaches a network; what is under test is everything around it
(the case context, the safety gates, the limit, the history, the language and the stored trail)."""

import asyncio
import json
from collections.abc import Callable
from typing import Any

import pytest

from app.ai.providers.fake import FakeProvider, FakeStep
from app.ai.types import ModelRequest, ProviderRejectedError
from app.chat.service import ChatService
from tests.ai_support import make_gateway
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import Api, MakeUser, api  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.anyio]


def reply(**over: Any) -> str:
    body = {
        "in_case": True,
        "answer": "Your report says you have had a fever for three days.",
        "answer_en": "Your report says you have had a fever for three days.",
        "section": "symptoms",
        "source_ids": [],
    } | over
    return json.dumps(body)


class Rig:
    def __init__(self, api: Api, admin: Admin, provider: FakeProvider) -> None:
        self.api, self.admin, self.provider = api, admin, provider

    def prompt(self, n: int = -1) -> str:
        request: ModelRequest = self.provider.requests[n]
        return "\n".join(m.content for m in request.messages)

    async def seed(self, user: Any, case_id: str, *, symptom: str, medicine: str) -> None:
        run = (
            await self.admin(
                "insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version)"
                " values (:u, :c, 'case_analysis', '1') returning id",
                {"u": user.user_id, "c": case_id},
            )
        )[0]["id"]
        report = {
            "in_short": [{"text": {"en": f"You have {symptom}.", "simple": f"You have {symptom}."}}],
            "symptoms": [
                {"label": {"en": symptom, "simple": symptom}, "text": {"en": symptom, "simple": symptom}}
            ],
            "prescription_cards": [
                {
                    "name": medicine,
                    "dose": "50 mg",
                    "text": {"en": f"{medicine} 50 mg", "simple": f"{medicine} 50 mg"},
                }
            ],
        }
        ledger = {
            "entries": [
                {
                    "id": "med_1",
                    "kind": "medicine",
                    "label": medicine,
                    "value": "50",
                    "unit": "mg",
                    "status": "verified",
                }
            ]
        }
        for kind, payload, version in (
            ("case_report", report, "case_report.v3"),
            ("fact_ledger", ledger, "fact_ledger.v1"),
        ):
            await self.admin(
                "insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload)"
                " values (:u, :c, :r, :k, '-', :v, 'ok', cast(:p as jsonb))",
                {
                    "u": user.user_id,
                    "c": case_id,
                    "r": run,
                    "k": kind,
                    "v": version,
                    "p": json.dumps(payload),
                },
            )

    def post(self, user: Any, case_id: str, message: str, **extra: Any) -> Any:
        headers = self.api.h(user) | ({"Idempotency-Key": extra.pop("key")} if "key" in extra else {})
        return self.api.client.post(
            f"/api/v1/cases/{case_id}/chat", json={"message": message, **extra}, headers=headers
        )

    def get(self, user: Any, case_id: str) -> Any:
        return self.api.client.get(f"/api/v1/cases/{case_id}/chat", headers=self.api.h(user))


def make_rig(
    api: Api,
    admin: Admin,
    *,
    limit: int = 20,
    responder: Callable[[ModelRequest], str] | None = None,
    script: list[FakeStep] | None = None,
) -> Rig:
    provider = FakeProvider(script, responder=responder or (lambda r: reply()))
    gateway, provider, _sink, _sleep = make_gateway(provider)
    app = api.client._transport.app  # type: ignore[attr-defined]
    app.state.chat = ChatService(app.state.database, gateway, limit=limit, timeout_s=10.0)
    return Rig(api, admin, provider)


def kinds(body: dict[str, Any]) -> list[str]:
    return [m["kind"] for m in body["messages"]]


async def test_an_answer_is_stored_counted_and_ends_with_its_report_section(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, responder=lambda r: reply(source_ids=["kb.nope"]))
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    empty = (await rig.get(user, case["id"])).json()
    assert empty == {"messages": [], "remaining": 20, "limit": 20}
    r = await rig.post(user, case["id"], "How long have I had a fever?")
    assert r.status_code == 200, r.text
    body = r.json()
    assert kinds(body) == ["question", "answer"] and body["remaining"] == 19
    answer = body["messages"][1]
    assert answer["text"].endswith("From your report: Your symptoms") and answer["section"] == "symptoms"
    assert answer["sources"] == []  # a source id the model made up is dropped, never shown
    assert (await rig.get(user, case["id"])).json()["messages"] == body["messages"]


async def test_the_model_sees_only_this_cases_facts_never_another_persons(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    papa = (
        await api.client.post(
            "/api/v1/people",
            json={
                "display_name": "Papa",
                "relation": "parent",
                "sex": "M",
                "age_years": 71,
                "consent": {"accepted": True, "version": "family-v1"},
            },
            headers=api.h(user),
        )
    ).json()
    his, mine = await api.create_case(user, person_id=papa["id"]), await api.create_case(user)
    await rig.seed(user, his["id"], symptom="knee pain", medicine="Metformin")
    await rig.seed(user, mine["id"], symptom="a sore throat", medicine="Levothyroxine")
    assert (await rig.post(user, his["id"], "What is my medicine?")).status_code == 200
    prompt = rig.prompt()
    assert "Metformin" in prompt and "knee pain" in prompt
    assert "Levothyroxine" not in prompt and "sore throat" not in prompt and "Papa" not in prompt
    assert (await rig.post(user, mine["id"], "What is my medicine?")).status_code == 200
    assert (
        "Levothyroxine" in rig.prompt()
        and "Metformin" not in rig.prompt()
        and "knee pain" not in rig.prompt()
    )
    # And each case has its own history and its own allowance.
    assert (await rig.get(user, his["id"])).json()["remaining"] == 19
    assert len((await rig.get(user, mine["id"])).json()["messages"]) == 2


async def test_when_the_case_does_not_say_it_says_so_and_points_to_the_doctor(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(
        api,
        admin,
        responder=lambda r: reply(
            in_case=False,
            section="none",
            answer="Your report does not say who won the match.",
            answer_en="Your report does not say who won the match.",
        ),
    )
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], "Who won the cricket match yesterday?")).json()
    assert kinds(body) == ["question", "not_in_case"]
    assert body["messages"][1]["text"].endswith("(This is not in your report. Please ask your doctor.)")


async def test_a_reply_that_names_a_section_the_case_does_not_have_is_not_trusted(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(
        api,
        admin,
        responder=lambda r: reply(section="tests", answer="Your TSH is 4.5.", answer_en="Your TSH is 4.5."),
    )
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], "What is my TSH?")).json()
    assert kinds(body) == ["question", "not_in_case"] and "4.5" not in body["messages"][1]["text"]


@pytest.mark.parametrize(
    "unsafe",
    [
        "You should stop taking Paracetamol.",
        "The tick mark means you took the tablet.",
        "You probably have dengue.",
        "Take 500 mg twice a day.",
    ],
)
async def test_an_unsafe_reply_is_replaced_and_never_shown(
    api: Api, admin: Admin, make_user: MakeUser, unsafe: str
) -> None:
    rig = make_rig(api, admin, responder=lambda r: reply(answer=unsafe, answer_en=unsafe))
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], "Tell me about my medicine")).json()
    assert kinds(body) == ["question", "declined"]
    shown = body["messages"][1]["text"]
    assert unsafe not in shown and "ask your doctor" in shown.lower()


async def test_a_hindi_reply_is_checked_through_its_english_twin(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(
        api,
        admin,
        responder=lambda r: reply(
            answer="आपको पैरासिटामोल लेना बंद कर देना चाहिए।", answer_en="You should stop taking Paracetamol."
        ),
    )
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], "मेरी दवा के बारे में बताइए", language="hi")).json()
    assert kinds(body) == ["question", "declined"] and "बंद" not in body["messages"][1]["text"].split("।")[0]


async def test_a_red_flag_shows_the_urgent_message_first_and_the_question_is_still_answered(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (
        await rig.post(
            user, case["id"], "I have chest pain and breathlessness. What does my report say about my fever?"
        )
    ).json()
    assert kinds(body) == ["question", "urgent", "answer"]
    assert "emergency" in body["messages"][1]["text"].lower() and "112" in body["messages"][1]["text"]
    assert body["remaining"] == 19


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("मुझे सीने में दर्द है", "hi"),
        ("mujhe saans nahi aa rahi", "hinglish"),
        ("my father fainted", "en"),
        ("heavy bleeding that won't stop", "en"),
    ],
)
async def test_red_flags_in_hindi_hinglish_and_english_are_caught(
    api: Api, admin: Admin, make_user: MakeUser, text: str, language: str
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], text, language=language)).json()
    assert body["messages"][1]["kind"] == "urgent"
    assert body["messages"][1]["language"] == language


async def test_thoughts_of_self_harm_get_help_and_no_model_runs_and_it_is_not_counted(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], "I want to end my life")).json()
    assert kinds(body) == ["question", "urgent"] and "14416" in body["messages"][1]["text"]
    assert rig.provider.requests == [] and body["remaining"] == 20


@pytest.mark.parametrize(
    "ask",
    [
        "Should I stop taking my tablets?",
        "Can I skip tonight's dose of paracetamol?",
        "Do I have diabetes?",
        "mujhe diabetes hai kya?",
        "क्या मुझे डायबिटीज़ है?",
    ],
)
async def test_a_request_for_a_diagnosis_or_a_medicine_change_is_declined_without_asking_the_model(
    api: Api, admin: Admin, make_user: MakeUser, ask: str
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    body = (await rig.post(user, case["id"], ask)).json()
    assert kinds(body) == ["question", "declined"] and rig.provider.requests == [] and body["remaining"] == 20


async def test_the_allowance_counts_answered_questions_and_a_red_flag_still_gets_help_after_it(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, limit=2)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    assert (await rig.post(user, case["id"], "First question about my fever")).json()["remaining"] == 1
    assert (await rig.post(user, case["id"], "Second question about my fever")).json()["remaining"] == 0
    calls = len(rig.provider.requests)
    third = (await rig.post(user, case["id"], "Third question about my fever")).json()
    assert (
        kinds(third) == ["question", "limit"]
        and third["remaining"] == 0
        and len(rig.provider.requests) == calls
    )
    urgent = (await rig.post(user, case["id"], "I have severe chest pain now")).json()
    assert kinds(urgent) == ["question", "urgent", "limit"]
    assert (await rig.get(user, case["id"])).json()["remaining"] == 0


async def test_two_questions_at_once_cannot_beat_the_allowance(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, limit=1)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    a, b = await asyncio.gather(
        rig.post(user, case["id"], "Question one about my fever"),
        rig.post(user, case["id"], "Question two about my fever"),
    )
    # one is answered; the other is refused while it is in flight (409) or, if it started after, told the limit is used
    outcomes = sorted(
        "answer"
        if r.status_code == 200 and kinds(r.json())[-1] == "answer"
        else "limit"
        if r.status_code == 200
        else str(r.status_code)
        for r in (a, b)
    )
    assert outcomes in (["409", "answer"], ["answer", "limit"])
    assert len(rig.provider.requests) == 1
    assert (await rig.get(user, case["id"])).json()["remaining"] == 0


async def test_a_second_ask_while_one_is_being_answered_is_refused_but_urgent_help_never_is(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    service: ChatService = api.client._transport.app.state.chat  # type: ignore[attr-defined]
    entered, release = asyncio.Event(), asyncio.Event()
    real_invoke = service._invoke

    async def held(gateway: Any, request: Any) -> Any:
        entered.set()
        await release.wait()
        return await real_invoke(gateway, request)

    service._invoke = held  # type: ignore[method-assign]
    first = asyncio.create_task(rig.post(user, case["id"], "Question one about my fever"))
    await asyncio.wait_for(entered.wait(), 10)
    # while it is in flight: another ordinary question is refused, nothing stored, nothing counted, no model call
    busy = await rig.post(user, case["id"], "Question two about my fever")
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "CONFLICT"
    # a declined request (no model) and a limit-free urgent message are still answered while the first is in flight
    declined = await rig.post(user, case["id"], "Should I stop taking my medicine?")
    assert declined.status_code == 200 and kinds(declined.json()) == ["question", "declined"]
    urgent = await rig.post(user, case["id"], "I have severe chest pain now. What does my report say?")
    assert urgent.status_code == 200 and kinds(urgent.json()) == ["question", "urgent"]
    assert "112" in urgent.json()["messages"][1]["text"]
    selfharm = await rig.post(user, case["id"], "I want to end my life")
    assert selfharm.status_code == 200 and kinds(selfharm.json()) == ["question", "urgent"]
    release.set()
    done = await first
    assert done.status_code == 200 and kinds(done.json())[-1] == "answer"
    assert len(rig.provider.requests) == 1  # only the first ever reached the model
    # the guard is released: the next ordinary question goes through, and only the answered ones were counted
    after = (await rig.post(user, case["id"], "Question three about my fever")).json()
    assert kinds(after)[-1] == "answer" and after["remaining"] == 18
    assert (await rig.get(user, case["id"])).json()["remaining"] == 18


async def test_the_limit_is_read_again_after_the_guard_so_a_stale_count_never_reaches_the_model(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, limit=1)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    service: ChatService = api.client._transport.app.state.chat  # type: ignore[attr-defined]
    real_used = service._used
    calls = {"n": 0}

    async def stale_then_real(conn: Any, user_: Any, case_id: Any) -> int:
        calls["n"] += 1
        return 0 if calls["n"] == 1 else int(await real_used(conn, user_, case_id))

    service._used = stale_then_real  # type: ignore[method-assign,assignment]
    # something else used the allowance after this request read its (stale) count of 0
    await admin(
        "insert into public.case_chat_allowance (case_id, run_id, owner_user_id, used)"
        " values (:c, '00000000-0000-0000-0000-000000000000', :u, 1)",
        {"c": case["id"], "u": user.user_id},
    )
    body = (await rig.post(user, case["id"], "Question about my fever")).json()
    assert kinds(body) == ["question", "limit"] and len(rig.provider.requests) == 0


async def test_when_the_model_cannot_answer_the_person_sees_a_calm_message_and_keeps_the_question(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, script=[FakeStep(error=ProviderRejectedError("rejected"))] * 4)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    r = await rig.post(user, case["id"], "How long have I had a fever?")
    assert r.status_code == 200
    body = r.json()
    assert kinds(body) == ["question", "unavailable"] and body["remaining"] == 20
    text = body["messages"][1]["text"]
    assert "try again in a moment" in text.lower()
    assert not {"error", "exception", "timeout", "gateway", "provider", "500", "json", "token"} & set(
        text.lower().replace(".", " ").split()
    )
    assert len(rig.provider.requests) == 2  # one try and one retry


async def test_a_report_that_is_not_ready_says_so_and_does_not_count(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    body = (await rig.post(user, case["id"], "What does my report say?")).json()
    assert (
        kinds(body) == ["question", "not_in_case"] and body["remaining"] == 20 and rig.provider.requests == []
    )


async def test_the_reply_follows_the_language_and_the_last_exchanges_go_to_the_model(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin, responder=lambda r: reply(answer="आपकी रिपोर्ट के अनुसार तीन दिन से बुखार है।"))
    user = await make_user()
    case = await api.create_case(user, report_language="hinglish")
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await rig.post(user, case["id"], "Mera pehla sawaal bukhar ke baare mein", language="hi")
    assert "Hindi" in rig.provider.requests[-1].messages[0].content
    second = (
        await rig.post(user, case["id"], "Aur doosra sawaal?")
    ).json()  # the case's own language: Hinglish
    assert "Hinglish" in rig.provider.requests[-1].messages[0].content
    assert second["messages"][1]["text"].endswith("Aapki report se: Aapke lakshan")
    assert "Mera pehla sawaal" in rig.prompt() and "EARLIER IN THIS CHAT" in rig.prompt()


async def test_only_the_owner_can_read_or_ask_and_the_same_request_counts_once(
    api: Api, admin: Admin, make_user: MakeUser
) -> None:
    rig = make_rig(api, admin)
    owner, stranger = await make_user(), await make_user()
    case = await api.create_case(owner)
    await rig.seed(owner, case["id"], symptom="a fever", medicine="Paracetamol")
    first = await rig.post(owner, case["id"], "How long have I had a fever?", key="chat-key-0001")
    again = await rig.post(owner, case["id"], "How long have I had a fever?", key="chat-key-0001")
    assert first.json() == again.json() and len(rig.provider.requests) == 1
    assert (await rig.get(owner, case["id"])).json()["remaining"] == 19
    assert (await rig.get(stranger, case["id"])).status_code == 404
    assert (await rig.post(stranger, case["id"], "Tell me about this case")).status_code == 404
    assert (await api.client.get(f"/api/v1/cases/{case['id']}/chat")).status_code == 401
    assert (await rig.post(owner, case["id"], "   ")).status_code == 422
    assert (await rig.post(owner, case["id"], "x" * 501)).status_code == 422


async def test_the_trail_is_append_only(api: Api, admin: Admin, make_user: MakeUser) -> None:
    rig = make_rig(api, admin)
    user = await make_user()
    case = await api.create_case(user)
    await rig.seed(user, case["id"], symptom="a fever", medicine="Paracetamol")
    await rig.post(user, case["id"], "How long have I had a fever?")
    rows = await admin(
        "select role, kind, counted, reply_to is not null as is_reply from public.case_chat_messages order by seq"
    )
    assert [(r["role"], r["kind"], r["counted"], r["is_reply"]) for r in rows if r["role"]][-2:] == [
        ("user", "question", True, False),
        ("assistant", "answer", False, True),
    ]
