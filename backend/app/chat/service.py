"""The case chat: owner-only, grounded in one case, short, safe, limited per case.

Flow of `ask` (the order matters, and every step before the model is plain code):
  1. the case must be the caller's (row-level security; another person's case is "not found");
  2. a red-flag message gets the urgent-help message FIRST (self-harm: that message only, no model);
  3. a request for a diagnosis, or to start / stop / change a medicine, is declined (no model, not counted);
  4. past the per-case limit: the "used all questions" reply (no model);
  5. otherwise the model (task `case_chat`, routed by registry/models.yaml) answers from the case context and background passages; the reply is
     checked (output lint + chat gate) before it is stored or shown; a reply that fails is replaced, never shown;
  6. question and replies are appended in ONE transaction under a per-case lock that re-checks the limit, so the
     count cannot be beaten by two requests at once.
Spend guard (before the model): one model answer per case at a time (a second non-urgent ask while one is in flight is
refused with 409, nothing is stored), and the limit is read again after that guard is taken, so a burst of requests
cannot all reach the model on a stale count. The guard lives in this process; across several backend processes the
database take in step 6 still caps what is COUNTED, and the overshoot in model calls is at most one per process.
Urgent help is never held back by the guard: an urgent message is answered (uncounted) at the limit and while in flight.
A question counts when a model answered it (an answer, a "your report does not say", or a safe replacement). Urgent-only,
declined, limit, not-ready and unavailable replies never count.

Nothing here logs or returns the person's text; users never see an error or a technical word.
"""

import asyncio
import logging
import re
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.ai.gateway import AIGateway, GatewayRequest, PromptSegment
from app.ai.types import CallContext, GatewayError
from app.auth.dependencies import CurrentUser
from app.casemodel import voice
from app.chat import context as case_context
from app.chat import safety
from app.chat.contracts import CaseChatModelOutput
from app.chat.retrieval import NoRetriever, Retriever
from app.chat.text import (
    CANNOT_SAY_SAFELY,
    DECLINED,
    FROM_REPORT,
    LIMIT,
    NOT_IN_REPORT,
    NOT_READY,
    SELF_HARM,
    UNAVAILABLE,
    URGENT,
    pick,
    section_label,
)
from app.core.errors import AppError
from app.db import cases as case_repo
from app.db.database import Database
from app.orchestration.promptstore import load
from app.safety import warning_signs
from app.schemas.chat import AskRequest, ChatHistory, ChatMessage, ChatReply
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found

logger = logging.getLogger("advisorai.chat")

LANGUAGE_NAMES: Final = {
    "en": "English",
    "hi": "Hindi (Devanagari script)",
    "hinglish": "Hinglish (Hindi in Roman letters)",
}
# The product's follow-up allowance per analysis. The database function `chat_allowance_take` caps the limit it is given at
# this same number (20261201000002), so a configured value above it is lowered here to match what the database enforces.
MAX_FOLLOW_UPS: Final = 20
MAX_ANSWER_WORDS: Final = 110
MAX_OUTPUT_TOKENS: Final = 700
HISTORY_MESSAGES: Final = 10
_SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")
# The reply when the model said the case contains the answer but named a section the case does not have.
_NOT_SAID: Final = {
    "en": "Your report does not say.",
    "hi": "आपकी रिपोर्ट में यह नहीं बताया गया है।",
    "hinglish": "Aapki report mein yeh nahin bataya gaya hai.",
}


@dataclass(frozen=True, slots=True)
class Draft:
    """One reply about to be stored."""

    kind: str
    text: str
    section: str | None = None
    sources: tuple[tuple[str, str], ...] = ()


def shorten(answer: str, max_words: int = MAX_ANSWER_WORDS) -> str:
    """At most `max_words` words, ending at a full sentence when one fits."""
    words = answer.split()
    if len(words) <= max_words:
        return answer.strip()
    cut = " ".join(words[:max_words])
    sentences = _SENTENCE_END.split(cut)
    if len(sentences) > 1:
        return " ".join(sentences[:-1]).strip()
    return cut.rstrip(",;:") + "…"


def _ended_with_section(answer: str, section: str | None, lang: str, in_case: bool) -> str:
    """The reply always ends by saying which report section it came from (or that it is not in the report)."""
    label = section_label(section, lang) if in_case else None
    tail = pick(FROM_REPORT, lang).format(label=label) if label else pick(NOT_IN_REPORT, lang)
    return f"{answer}\n\n{tail}"


class ChatService:
    def __init__(
        self,
        database: Database,
        gateway: AIGateway | None,
        *,
        limit: int,
        retriever: Retriever | None = None,
        timeout_s: float = 25.0,
    ) -> None:
        self._db = database
        self._gw = gateway
        self._limit = min(limit, MAX_FOLLOW_UPS)
        self._inflight: dict[
            uuid.UUID, object
        ] = {}  # case -> the request producing its answer in this process
        self._timeout_s = timeout_s
        self._retriever: Retriever = retriever if retriever is not None else NoRetriever()

    @property
    def limit(self) -> int:
        return self._limit

    # ── reads ───────────────────────────────────────────────────────────────────────────────────────────────
    async def history(self, user: CurrentUser, case_id: uuid.UUID) -> ChatHistory:
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            rows = await self._rows(conn, user, case_id)
            used = await self._used(conn, user, case_id)
        return ChatHistory(
            messages=[self._message(r) for r in rows], remaining=max(0, self._limit - used), limit=self._limit
        )

    @staticmethod
    async def _rows(conn: AsyncConnection, user: CurrentUser, case_id: uuid.UUID, **where: Any) -> list[Any]:
        extra = " and reply_to = :reply_to" if "reply_to" in where else ""
        res = await conn.execute(
            text(
                "select id, role, kind, content, language, section, sources, created_at from "
                "public.case_chat_messages where case_id = :c and owner_user_id = :o"
                + extra
                + " order by seq"
            ),
            {"c": case_id, "o": user.user_id, **where},
        )
        return list(res.mappings().all())

    @staticmethod
    async def _current_run(conn: AsyncConnection, user: CurrentUser, case_id: uuid.UUID) -> uuid.UUID | None:
        """The analysis the questions belong to: the case's newest finished one. A new analysis (re-analysis) is a new
        run and so a new allowance; the old one keeps its own count."""
        row = (
            await conn.execute(
                text(
                    "select id from public.workflow_runs where case_id = :c and owner_user_id = :o"
                    " and definition = 'case_analysis' and status in ('complete', 'partial')"
                    " order by finished_at desc nulls last, created_at desc limit 1"
                ),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
        return None if row is None else row[0]

    @staticmethod
    async def _used(conn: AsyncConnection, user: CurrentUser, case_id: uuid.UUID) -> int:
        """Questions already counted for the case's CURRENT analysis (the counter row, written only by the database
        function `chat_allowance_take`)."""
        run_id = await ChatService._current_run(conn, user, case_id)
        row = (
            await conn.execute(
                text(
                    "select used from public.case_chat_allowance where case_id = :c and owner_user_id = :o"
                    " and run_id = coalesce(cast(:r as uuid), '00000000-0000-0000-0000-000000000000'::uuid)"
                ),
                {"c": case_id, "o": user.user_id, "r": run_id},
            )
        ).scalar()
        return int(row or 0)

    @staticmethod
    def _message(row: Any) -> ChatMessage:
        created: datetime = row["created_at"]
        body: dict[str, Any] = {
            "id": str(row["id"]),
            "role": row["role"],
            "kind": row["kind"],
            "text": row["content"],
            "created_at": created.isoformat(),
            "language": row["language"],
        }
        if row["section"]:
            body["section"] = row["section"]
        sources = row["sources"] or []
        if sources:
            body["sources"] = [{"id": s["id"], "title": s["title"]} for s in sources]
        return ChatMessage.model_validate(body)

    # ── ask ─────────────────────────────────────────────────────────────────────────────────────────────────
    async def ask(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        body: AskRequest,
        request_key: str | None,
        *,
        paused: bool = False,
    ) -> ChatReply:
        async with self._db.user_session(user) as conn:
            case = await case_repo.get_case(conn, user.user_id, case_id)
            if case is None:
                raise case_not_found()
            lang = body.language or case.report_language
            if request_key is not None:
                prior = (
                    await conn.execute(
                        text(
                            "select id from public.case_chat_messages where owner_user_id = :o and request_key = :k"
                        ),
                        {"o": user.user_id, "k": request_key},
                    )
                ).first()
                if (
                    prior is not None
                ):  # the same request again: the stored thread, nothing new, nothing counted
                    rows = [
                        r
                        for r in await self._rows(conn, user, case_id)
                        if str(r["id"]) == str(prior[0]) or r.get("reply_to") == prior[0]
                    ]
                    thread = await self._thread(conn, user, case_id, prior[0])
                    del rows
                    used = await self._used(conn, user, case_id)
                    return ChatReply(messages=thread, remaining=max(0, self._limit - used), limit=self._limit)
            used = await self._used(conn, user, case_id)
        token = (
            object()
        )  # names this request as the holder of the case's in-flight claim (released after the store)
        try:
            drafts, counted = await self._decide(
                user, case_id, lang, body.message, used, token, paused=paused
            )
            return await self._store(user, case_id, lang, body.message, request_key, drafts, counted)
        finally:
            if self._inflight.get(case_id) is token:
                del self._inflight[case_id]

    async def _thread(
        self, conn: AsyncConnection, user: CurrentUser, case_id: uuid.UUID, question_id: Any
    ) -> list[ChatMessage]:
        res = await conn.execute(
            text(
                "select id, role, kind, content, language, section, sources, created_at from "
                "public.case_chat_messages where case_id = :c and owner_user_id = :o and (id = :q or reply_to = :q)"
                " order by seq"
            ),
            {"c": case_id, "o": user.user_id, "q": question_id},
        )
        return [self._message(r) for r in res.mappings().all()]

    async def _decide(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        lang: str,
        message: str,
        used: int,
        token: object,
        *,
        paused: bool = False,
    ) -> tuple[list[Draft], bool]:
        urgent = warning_signs.urgent_category(message)
        if urgent == "self_harm":
            return [Draft("urgent", f"{pick(URGENT, lang)}\n\n{pick(SELF_HARM, lang)}")], False
        first = [Draft("urgent", pick(URGENT, lang))] if urgent else []
        if paused:  # kill switch on: an urgent-help message is still shown, nothing else is answered
            return first, False
        if safety.ask_kind(message) is not None:
            return [*first, Draft("declined", pick(DECLINED, lang), "questions")], False
        if used >= self._limit:
            return [*first, Draft("limit", pick(LIMIT, lang))], False
        if case_id in self._inflight:
            # One model answer per case at a time. An urgent message was already answered above and is still shown.
            if first:
                return first, False
            raise AppError(
                ErrorCode.CONFLICT,
                "Your last question is still being answered. Please wait a moment.",
                status_code=409,
            )
        self._inflight[case_id] = (
            token  # no await between the check and this line: the claim is atomic; `ask` releases it
        )
        # The count read at the start of the request may be stale by now (an earlier answer may have finished while this
        # one waited): read it again, cheaply, before spending on the model.
        async with self._db.user_session(user) as conn:
            fresh = await self._used(conn, user, case_id)
        if fresh >= self._limit:
            return [*first, Draft("limit", pick(LIMIT, lang))], False
        answered, counted = await self._answer(user, case_id, lang, message)
        return [*first, answered], counted

    async def _answer(
        self, user: CurrentUser, case_id: uuid.UUID, lang: str, message: str
    ) -> tuple[Draft, bool]:
        try:
            async with self._db.user_session(user) as conn:
                ctx = await case_context.load_context(conn, user, case_id)
                case_row = await case_repo.get_case(conn, user.user_id, case_id)
            relation = getattr(case_row, "person_relation", None)
            if ctx is None or ctx.empty:
                return Draft("not_in_case", pick(NOT_READY, lang)), False
            ctx = replace(ctx, reviewed_lines=await self._reviewed_lines(user, case_id))
            if self._gw is None:
                return Draft("unavailable", pick(UNAVAILABLE, lang)), False
            async with self._db.user_session(user) as conn:
                recent = await self._recent(conn, user, case_id)
            passages = self._retriever.retrieve(message, ctx.terms)
            background = "\n".join(f"[{p.source_id}] {p.title}: {p.text}" for p in passages) or "(none)"
            system = load("case_chat").text.replace("{{language}}", LANGUAGE_NAMES.get(lang, "English"))
            earlier = "\n".join(recent) or "(none)"
            prompt = (
                f"{_about(relation)}\n\n"
                f"EARLIER IN THIS CHAT (oldest first):\n{earlier}\n\nQUESTION:\n{message}\n\n"
                f"CASE CONTEXT:\n{ctx.render()}\n\nBACKGROUND (general, draft):\n{background}"
            )
            request = GatewayRequest(
                schema=CaseChatModelOutput,
                system=system,
                segments=[PromptSegment(prompt, "free_text")],
                task="case_chat",
                max_output_tokens=MAX_OUTPUT_TOKENS,
                context=CallContext(
                    case_id=str(case_id),
                    owner_user_id=str(user.user_id),
                    purpose="case_chat",
                    node_id="case_chat",
                ),
            )
            result = await self._invoke(self._gw, request)
        except Exception as exc:  # the person never sees why; the code is enough for the log
            logger.warning("chat_unavailable error=%s", getattr(exc, "code", type(exc).__name__))
            return Draft("unavailable", pick(UNAVAILABLE, lang)), False
        return self._checked(result.output, ctx, passages, lang), True

    async def _invoke(self, gateway: AIGateway, request: GatewayRequest[CaseChatModelOutput]) -> Any:
        """One try with a time limit, and one more try after a timeout or a failed try (never after a privacy or
        budget stop, which a second try cannot change)."""
        for attempt in (1, 2):
            try:
                return await asyncio.wait_for(gateway.invoke(request), timeout=self._timeout_s)
            except (TimeoutError, GatewayError) as exc:
                code = getattr(exc, "code", "timeout")
                if attempt == 2 or code in ("pii_blocked", "budget_exceeded"):
                    raise
                logger.warning("chat_retry reason=%s", code)
        raise RuntimeError("unreachable")

    @staticmethod
    async def _recent(conn: AsyncConnection, user: CurrentUser, case_id: uuid.UUID) -> list[str]:
        """The last few exchanges (questions and answers only), oldest first, as short plain lines."""
        res = await conn.execute(
            text(
                "select role, content from (select role, content, seq from public.case_chat_messages"
                " where case_id = :c and owner_user_id = :o and kind in ('question', 'answer', 'not_in_case')"
                " order by seq desc limit :n) t order by seq"
            ),
            {"c": case_id, "o": user.user_id, "n": HISTORY_MESSAGES},
        )
        return [
            f"{'Person' if r[0] == 'user' else 'You'}: {str(r[1]).split(chr(10) + chr(10))[0][:400]}"
            for r in res
        ]

    def _checked(
        self, out: CaseChatModelOutput, ctx: case_context.CaseContext, passages: list[Any], lang: str
    ) -> Draft:
        problems = safety.reply_problems(out.answer, out.answer_en)
        if problems:
            logger.warning("chat_reply_replaced problems=%s", ",".join(problems))
            return Draft("declined", pick(CANNOT_SAY_SAFELY, lang), "questions")
        known = set(ctx.sections) | ({"prescription_check"} if ctx.reviewed_lines else set())
        section = out.section if out.section != "none" else None
        answer = shorten(out.answer)
        if out.in_case and (section is None or section not in known):
            # It says the case answers this but names no section the case has: nothing it says can be traced.
            return Draft("not_in_case", _ended_with_section(pick(_NOT_SAID, lang), None, lang, False))
        if not out.in_case:
            return Draft("not_in_case", _ended_with_section(answer, None, lang, False))
        by_id = {p.source_id: p.title for p in passages}
        cited = tuple(dict.fromkeys((sid, by_id[sid]) for sid in out.source_ids if sid in by_id))
        return Draft("answer", _ended_with_section(answer, section, lang, True), section, cited)

    async def _reviewed_lines(self, user: CurrentUser, case_id: uuid.UUID) -> list[str]:
        """Printed prescription lines the person confirmed or corrected (never a mark)."""
        from app.services.evidence_review import EvidenceReviewService

        try:
            data = await EvidenceReviewService(self._db).get(user, case_id, None)
        # broad on purpose: chat is optional; a failure gives a fixed fallback reply
        except Exception:
            return []
        lines: list[str] = []
        for doc in data.documents:
            for page in doc.pages:
                for line in page.lines:
                    if line.review.status == "confirmed":
                        lines.append(line.text)
                    elif line.review.status == "corrected" and line.review.corrected:
                        lines.append(" ".join(str(v) for v in line.review.corrected.values()))
        return lines

    # ── persist ─────────────────────────────────────────────────────────────────────────────────────────────
    async def _store(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        lang: str,
        message: str,
        request_key: str | None,
        drafts: list[Draft],
        counted: bool,
    ) -> ChatReply:
        async with self._db.user_session(user) as conn:
            # One writer per case at a time, so the allowance cannot be beaten by two requests at once.
            await conn.execute(
                text("select pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"chat:{case_id}"}
            )
            run_id = await self._current_run(conn, user, case_id)
            used = await self._used(conn, user, case_id)
            if counted:
                # The counter row is taken from in the SAME transaction as the question (the function re-checks the limit
                # under the case lock and caps it at 20): the count cannot be beaten by two requests, lowered by a client or reset by
                # reopening. A new analysis has its own row.
                taken = int(
                    (
                        await conn.execute(
                            text("select public.chat_allowance_take(:c, cast(:r as uuid), :n)"),
                            {"c": case_id, "r": run_id, "n": self._limit},
                        )
                    ).scalar_one()
                )
                if taken < 0:
                    first = [d for d in drafts if d.kind == "urgent"]
                    drafts, counted = [*first, Draft("limit", pick(LIMIT, lang))], False
                    used = self._limit
                else:
                    used = taken
            question_id = (
                await conn.execute(
                    text(
                        "insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, language,"
                        " counted, request_key, run_id) values (:o, :c, 'user', 'question', :t, :l, :n, :k,"
                        " cast(:r as uuid)) returning id"
                    ),
                    {
                        "o": user.user_id,
                        "c": case_id,
                        "t": message,
                        "l": lang,
                        "n": counted,
                        "k": request_key,
                        "r": run_id,
                    },
                )
            ).scalar_one()
            for d in drafts:
                await conn.execute(
                    text(
                        "insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, language,"
                        " section, sources, reply_to) values (:o, :c, 'assistant', :kind, :t, :l, :s,"
                        " cast(:src as jsonb), :q)"
                    ),
                    {
                        "o": user.user_id,
                        "c": case_id,
                        "kind": d.kind,
                        "t": d.text,
                        "l": lang,
                        "s": d.section,
                        "src": _json([{"id": i, "title": t} for i, t in d.sources]),
                        "q": question_id,
                    },
                )
            thread = await self._thread(conn, user, case_id, question_id)
        logger.info("chat_asked kinds=%s counted=%s", ",".join(d.kind for d in drafts), counted)
        return ChatReply(messages=thread, remaining=max(0, self._limit - used), limit=self._limit)


def _about(relation: str | None) -> str:
    """Who the case is about, so the reply speaks about the right person. Only "yourself or someone else" is told to
    the model: the relation and the name never reach a prompt."""
    if voice.subject_for(relation) is None:
        return 'WHO THE CASE IS ABOUT: the person asking. Speak to them as "you".'
    return (
        "WHO THE CASE IS ABOUT: someone the person asking looks after (the person asking is not the patient). "
        'Never say "you" for the patient: say "the patient" or "they". "You" is only the person asking.'
    )


def _json(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False)


__all__ = ["ChatService", "Draft", "NoRetriever", "shorten"]
