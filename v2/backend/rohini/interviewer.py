"""Interviewer. Code part (always available): the fixed 'what do you want decided' question plus up to 4 gap
questions ranked by code (max 5 total, all skippable, with choices). A model interviewer (flag) may only
reword questions for gaps that code already ranked; it cannot add or reorder."""
from __future__ import annotations

import re

from .context import Ctx, live_facts
from .injection import wrap_document
from .safety import lint_ok, scan_text
from .schemas import Choice, Gap, Symptom, UserAnswer, UserQuestion, make_id

MAX_QUESTIONS = 5

GOAL_Q = {
    "en": ("What would you like help deciding or understanding?", "This tells us what to focus on."),
    "hi": ("आप किस बात को समझने या तय करने में मदद चाहते हैं?", "इससे हमें पता चलता है कि किस पर ध्यान देना है।"),
    "hinglish": ("Aap kis baat ko samajhne ya decide karne mein madad chahte hain?", "Isse hume pata chalta hai ki kis par focus karna hai."),
}
GOAL_CHOICES = {
    "understand": {"en": "Understand my reports", "hi": "अपनी रिपोर्टें समझना", "hinglish": "Apni reports samajhna"},
    "doctor_questions": {"en": "Know what to ask my doctor", "hi": "डॉक्टर से क्या पूछना है जानना",
                         "hinglish": "Doctor se kya poochna hai jaanna"},
    "urgent": {"en": "Check whether anything looks urgent", "hi": "देखना कि कुछ तुरंत ज़रूरी तो नहीं",
               "hinglish": "Dekhna ki kuch urgent to nahi"},
    "other": {"en": "Something else", "hi": "कुछ और", "hinglish": "Kuch aur"},
}
YES_NO = {
    "yes": {"en": "Yes, that is right", "hi": "हाँ, सही है", "hinglish": "Haan, sahi hai"},
    "no": {"en": "No, that is wrong", "hi": "नहीं, गलत है", "hinglish": "Nahi, galat hai"},
    "unsure": {"en": "Not sure", "hi": "पक्का नहीं पता", "hinglish": "Pakka nahi pata"},
}
TEMPL = {
    "uncertain_fact": {
        "en": "We read {name} as {value} {unit}. Is that what your paper says?",
        "hi": "हमने {name} को {value} {unit} पढ़ा। क्या आपके कागज़ पर यही लिखा है?",
        "hinglish": "Humne {name} ko {value} {unit} padha. Kya aapke paper par yahi likha hai?"},
    "conflict": {
        "en": "Your papers do not agree. {desc} Do you know which one is correct?",
        "hi": "आपके कागज़ात मेल नहीं खाते। {desc} क्या आपको पता है कौन सा सही है?",
        "hinglish": "Aapke papers match nahi karte. {desc} Kya aapko pata hai kaun sa sahi hai?"},
    "unreadable_page": {
        "en": "Some pages were not clear enough to read. Can you add a clearer photo or scan?",
        "hi": "कुछ पन्ने पढ़ने लायक साफ़ नहीं थे। क्या आप साफ़ फ़ोटो या स्कैन जोड़ सकते हैं?",
        "hinglish": "Kuch pages padhne layak saaf nahi the. Kya aap saaf photo ya scan add kar sakte hain?"},
    "missing_dose": {
        "en": "What dose and how often do you take {name}?",
        "hi": "आप {name} कितनी मात्रा में और कितनी बार लेते हैं?",
        "hinglish": "Aap {name} kitni dose mein aur kitni baar lete hain?"},
    "missing_date": {
        "en": "Some results have no date. Do you know when the tests in '{name}' were done?",
        "hi": "कुछ नतीजों पर तारीख़ नहीं है। क्या आपको पता है '{name}' की जाँचें कब हुईं?",
        "hinglish": "Kuch results par date nahi hai. Kya aapko pata hai '{name}' ke tests kab hue?"},
    "symptom_onset": {
        "en": "When did the problem you described start?",
        "hi": "आपने जो समस्या बताई वह कब शुरू हुई?",
        "hinglish": "Aapne jo problem batayi woh kab shuru hui?"},
}
WHY = {
    "uncertain_fact": {"en": "A wrong reading could mislead the review.", "hi": "गलत पढ़ने से समीक्षा गलत हो सकती है।",
                       "hinglish": "Galat padhne se review galat ho sakta hai."},
    "conflict": {"en": "Conflicts change what to ask your doctor.", "hi": "टकराव से डॉक्टर से पूछने वाली बातें बदल सकती हैं।",
                 "hinglish": "Conflicts se doctor se poochne wali baatein badal sakti hain."},
    "unreadable_page": {"en": "Nothing was guessed from unreadable pages.", "hi": "अपठनीय पन्नों से कोई अंदाज़ा नहीं लगाया गया।",
                        "hinglish": "Unreadable pages se koi andaza nahi lagaya gaya."},
    "missing_dose": {"en": "The dose is needed to compare with your records.", "hi": "रिकॉर्ड से मिलान के लिए मात्रा चाहिए।",
                     "hinglish": "Records se match karne ke liye dose chahiye."},
    "missing_date": {"en": "Dates let us see changes over time.", "hi": "तारीख़ से समय के साथ बदलाव दिखते हैं।",
                     "hinglish": "Date se time ke saath badlav dikhte hain."},
    "symptom_onset": {"en": "Timing can change how urgent something is.", "hi": "समय से तय होता है कि बात कितनी ज़रूरी है।",
                      "hinglish": "Timing se pata chalta hai ki baat kitni zaroori hai."},
}
ONSET = {
    "today": {"en": "Today", "hi": "आज", "hinglish": "Aaj"},
    "week": {"en": "This week", "hi": "इस हफ़्ते", "hinglish": "Is hafte"},
    "month": {"en": "This month", "hi": "इस महीने", "hinglish": "Is mahine"},
    "longer": {"en": "Longer ago", "hi": "इससे पहले", "hinglish": "Isse pehle"},
}
GAP_DESC = {  # short code-side gap descriptions (English, used in Gap objects and mock composer)
    "missing_dose": "The dose or frequency of {name} is not written.",
    "missing_date": "Some results in '{name}' have no date.",
    "uncertain_fact": "{name} could not be read with confidence.",
    "unreadable_page": "Some pages could not be read.",
    "symptom_onset": "When the problem started is not known.",
}
SCORES = {"uncertain_fact": 0.90, "unreadable_page": 0.85, "conflict": 0.80, "missing_dose": 0.60,
          "symptom_onset": 0.50, "missing_date": 0.40}


def _L(d: dict, lang: str) -> str:
    return d[lang]


def goal_question(lang: str) -> UserQuestion:
    text, why = GOAL_Q[lang]
    return UserQuestion(id=make_id("uq", "goal"), key="goal", text=text, why=why, type="single",
                        choices=[Choice(id=k, label=v[lang]) for k, v in GOAL_CHOICES.items()], rank_score=1.0)


def compute_gaps(record, language: str = "en") -> list[tuple[Gap, UserQuestion | None]]:
    """Code-ranked gaps with their question. Highest score first; ties by id (deterministic)."""
    lang = language
    facts = live_facts(record)
    out: list[tuple[Gap, UserQuestion | None]] = []

    def add(kind: str, key: str, desc: str, fact_ids: list[str], q: UserQuestion | None, bonus: float = 0.0):
        gid = make_id("gap", kind, key)
        out.append((Gap(id=gid, description=desc, why_it_matters=WHY[kind]["en"], ask_user=q is not None,
                        rank_score=round(SCORES[kind] + bonus, 3), kind=kind, fact_ids=fact_ids), q))

    for f in facts:
        if f.status == "uncertain" and f.kind in ("lab_value", "medicine"):
            q = UserQuestion(id=make_id("uq", "unc", f.id), key=f"confirm_{f.id}", type="single",
                             text=TEMPL["uncertain_fact"][lang].format(name=f.name, value=f.value or "",
                                                                       unit=f.unit or "").replace("  ", " "),
                             why=WHY["uncertain_fact"][lang],
                             choices=[Choice(id=k, label=v[lang]) for k, v in YES_NO.items()],
                             gap_id=make_id("gap", "uncertain_fact", f.id))
            add("uncertain_fact", f.id, GAP_DESC["uncertain_fact"].format(name=f.name), [f.id], q,
                0.05 if f.kind == "lab_value" else 0.0)
    for d in record.live("documents"):
        if d.scan_quality == "poor":
            q = UserQuestion(id=make_id("uq", "scan", d.id), key=f"rescan_{d.id}", type="single",
                             text=TEMPL["unreadable_page"][lang], why=WHY["unreadable_page"][lang],
                             choices=[Choice(id="will_add", label={"en": "I will add a clearer copy", "hi": "मैं साफ़ कॉपी जोड़ूँगा/जोड़ूँगी",
                                                                  "hinglish": "Main saaf copy add karunga/karungi"}[lang]),
                                      Choice(id="cannot", label={"en": "I cannot", "hi": "मैं नहीं कर सकता/सकती",
                                                                 "hinglish": "Main nahi kar sakta/sakti"}[lang])],
                             gap_id=make_id("gap", "unreadable_page", d.id))
            add("unreadable_page", d.id, GAP_DESC["unreadable_page"], [], q)
    for c in record.live("conflicts"):
        q = UserQuestion(id=make_id("uq", "cf", c.id), key=f"conflict_{c.id}", type="single",
                         text=TEMPL["conflict"][lang].format(desc=c.description), why=WHY["conflict"][lang],
                         choices=[Choice(id=k, label=v[lang]) for k, v in
                                  {"yes": {"en": "I know which is correct", "hi": "मुझे पता है कौन सा सही है",
                                           "hinglish": "Mujhe pata hai kaun sa sahi hai"},
                                   "unsure": YES_NO["unsure"]}.items()],
                         gap_id=make_id("gap", "conflict", c.id))
        out.append((Gap(id=make_id("gap", "conflict", c.id), description=c.description,
                        why_it_matters=WHY["conflict"]["en"], ask_user=True, rank_score=SCORES["conflict"],
                        kind="conflict", fact_ids=c.fact_ids), q))
    for m in record.live("medicines"):
        if not m.dose or not m.frequency:
            q = UserQuestion(id=make_id("uq", "dose", m.id), key=f"dose_{m.id}", type="text",
                             text=TEMPL["missing_dose"][lang].format(name=m.name_as_written),
                             why=WHY["missing_dose"][lang], gap_id=make_id("gap", "missing_dose", m.id))
            add("missing_dose", m.id, GAP_DESC["missing_dose"].format(name=m.name_as_written), m.fact_ids, q)
    for n, d in enumerate(record.live("documents"), start=1):
        undated = [f for f in facts if f.kind == "lab_value" and not f.date and f.source_refs
                   and f.source_refs[0].document_id == d.id]
        if undated:
            label = f"Document {n}"          # never the file name: names are untrusted text (review N8)
            q = UserQuestion(id=make_id("uq", "date", d.id), key=f"date_{d.id}", type="text",
                             text=TEMPL["missing_date"][lang].format(name=label), why=WHY["missing_date"][lang],
                             gap_id=make_id("gap", "missing_date", d.id))
            add("missing_date", d.id, GAP_DESC["missing_date"].format(name=label), [f.id for f in undated], q)
    ut = record.case.user_text.strip()
    if ut and not re.search(r"\d|day|week|month|year|din|hafta|mahin|saal|दिन|हफ्त|महीन|साल|since|from|ago", ut, re.I):
        q = UserQuestion(id=make_id("uq", "onset"), key="symptom_onset", type="single",
                         text=TEMPL["symptom_onset"][lang], why=WHY["symptom_onset"][lang],
                         choices=[Choice(id=k, label=v[lang]) for k, v in ONSET.items()],
                         gap_id=make_id("gap", "symptom_onset", "u"))
        add("symptom_onset", "u", GAP_DESC["symptom_onset"], [], q)
    out.sort(key=lambda gq: (-gq[0].rank_score, gq[0].id))
    return out


def user_symptoms(record) -> list[Symptom]:
    ut = record.case.user_text.strip()
    if not ut:
        return []
    parts = [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", ut) if s.strip()][:5]
    syms = []
    for i, s in enumerate(parts):
        hits = scan_text(s)
        syms.append(Symptom(id=make_id("sym", i, s), text=s, safety_flag=hits[0] if hits else None))
    return syms


async def run_interviewer(ctx: Ctx, step: str = "questions") -> list[UserQuestion]:
    rec, lang = ctx.record, ctx.language
    rec.write("symptoms", user_symptoms(rec), "interviewer")
    ranked = compute_gaps(rec, lang)
    rec.write("gaps", [g for g, _ in ranked], "interviewer")
    asked = [(g, q) for g, q in ranked if q is not None][: MAX_QUESTIONS - 1]
    questions = [goal_question(lang)] + [q for _, q in asked]
    if ctx.cfg.interviewer_model and asked:
        payload = {"language": lang, "user_text_data": wrap_document("user", 0, rec.case.user_text),
                   "gaps": [{"id": g.id, "description": g.description, "why_it_matters": g.why_it_matters}
                            for g, _ in asked]}
        try:
            out = await ctx.llm.call("interviewer", step, payload, effort_role="interviewer", max_out=1500)
            by_gap = {q.gap_id: q for q in questions if q.gap_id}
            for mq in out.questions:
                q = by_gap.get(mq.gap_id)
                # The model may reword the question TEXT only. `why` and the choices stay code-written (review A-M1);
                # the new text must pass the linter (with the record's medicine names) and may not add numbers.
                if q is None or not mq.text.strip():
                    continue
                meds = [m.name_as_written for m in rec.live("medicines")]
                orig_nums = set(re.findall(r"\d+(?:\.\d+)?", q.text))
                if not lint_ok(mq.text, meds) or not set(re.findall(r"\d+(?:\.\d+)?", mq.text)) <= orig_nums:
                    continue
                q.text = mq.text.strip()
        except Exception:
            ctx.notes["interviewer_model_failed"] = True   # code questions stand
    rec.write("user_questions", questions, "interviewer")
    return questions


def apply_answers(ctx: Ctx, answers: list[dict]) -> bool:
    """Store answers. Returns True if any fact changed (caller rebuilds derived sections). Answers are optional."""
    rec = ctx.record
    changed = False
    objs = []
    for a in answers:
        key = a.get("question_key", "")
        objs.append(UserAnswer(id=make_id("ua", key, str(a.get("choice_ids")), a.get("text", "")), question_key=key,
                               choice_ids=list(a.get("choice_ids") or []), text=a.get("text") or "",
                               skipped=bool(a.get("skipped")), status="user_reported"))
        if key == "goal":
            goal = " ".join(a.get("choice_ids") or []) + " " + (a.get("text") or "")
            rec.case.goal = (rec.case.goal + " " + goal).strip() if goal.strip() else rec.case.goal
        elif key.startswith("confirm_"):
            fid = key[len("confirm_"):]
            ids = a.get("choice_ids") or []
            if fid in {f.id for f in rec.facts} and ids:
                if ids[0] == "yes":
                    rec.revise("facts", fid, "user", status="verified", confidence=1.0)
                    changed = True
                elif ids[0] == "no":
                    rec.revise("facts", fid, "user", status="rejected")
                    changed = True
    rec.write("answers", objs, "interviewer")
    return changed
