"""Case companion chat: answers only from the record (facts + approved sources), says when it does not know,
and runs the Sentinel on the question and on the answer. Banned wording is never returned."""
from __future__ import annotations

from .context import Ctx, fact_view, live_facts
from .injection import wrap_document
from .safety import lint_text, run_sentinel
from .schemas import ChatAnswer, Urgent
from .texts import CHAT_ONLY_PAPERS, CHAT_REFUSED, CHAT_UNKNOWN, fixed, fixed_texts
from .verifier import code_check, judge, known_medicines


def _approved_sources(ctx: Ctx) -> list[dict]:
    out = []
    for p in ctx.packs:
        for s in p.approved_sources:
            out.append({"domain_id": p.domain_id, "title": s.title, "licence": s.licence, "url": s.url})
    return out   # empty until licences are checked


async def chat(ctx: Ctx, message: str, step: str = "chat") -> ChatAnswer:
    rec, lang = ctx.record, ctx.language
    facts = live_facts(rec)
    # Sentinel first, on the person's message
    res = await run_sentinel(ctx.llm, rec, {"message": message}, where="chat", step=step, facts=[])
    urgent = rec.urgent(fixed_texts())
    if res.active and urgent is not None:
        # urgent text first and always; the question is not answered as if nothing happened
        return ChatAnswer(answer=fixed("urgent", lang), source_fact_ids=[], refused=True, urgent=urgent)
    payload = {"language": lang, "message_data": wrap_document("chat", 0, message),
               "facts": [fact_view(f) for f in facts],
               "approved_sources": _approved_sources(ctx)}
    try:
        out = await ctx.llm.call("chat", step, payload, effort_role="chat", max_out=1200)
    except Exception:
        return ChatAnswer(answer=CHAT_REFUSED[lang], refused=True, urgent=rec.urgent(fixed_texts()))
    ids = [i for i in dict.fromkeys(out.source_fact_ids) if i in {f.id for f in facts}]
    answer = out.answer.strip()
    urgent = rec.urgent(fixed_texts())
    if out.unknown or not answer or not ids:
        return ChatAnswer(answer=CHAT_UNKNOWN[lang], source_fact_ids=[], refused=False, urgent=urgent)
    meds = known_medicines(rec)
    if lint_text(answer, meds) or code_check(rec, answer, ids):
        return ChatAnswer(answer=CHAT_ONLY_PAPERS[lang], source_fact_ids=[], refused=True, urgent=urgent)
    # the same fresh-context Verifier path as result claims: code checks + lint + model verdict; anything short of
    # 'supported' (including answers resting on an unconfirmed read) is replaced by the fixed text (review A-H1)
    verdict, _reasons = await judge(ctx, step, answer, ids, meds)
    if verdict != "supported":
        return ChatAnswer(answer=CHAT_ONLY_PAPERS[lang], source_fact_ids=[], refused=True, urgent=urgent)
    await run_sentinel(ctx.llm, rec, {"answer": answer}, where="chat_output", step=step, facts=[])
    urgent = rec.urgent(fixed_texts())
    return ChatAnswer(answer=answer, source_fact_ids=ids, refused=False, urgent=urgent)
