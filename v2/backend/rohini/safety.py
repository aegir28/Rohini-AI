"""Safety Sentinel (separate lane, cannot be switched off) and output linter.

RULES ARE UNREVIEWED - needs doctor sign-off. Rules over-trigger on purpose (no negation handling): an alarm
for 'no chest pain' is acceptable, a missed alarm is not. A model verdict can NEVER cancel a rule alarm.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable

from . import units
from .schemas import CaseRecord, Fact, UrgentEvent, make_id
from .texts import fixed

RULES_STATUS = "unreviewed - needs doctor sign-off"


def _g(en: str = "", hi: str = "", hg: str = "") -> str:
    """One group: alternatives in English, Hindi (Devanagari) and Hinglish (Latin)."""
    parts = []
    if en:
        parts.append(r"\b(?:%s)" % en)
    if hi:
        parts.append(r"(?:%s)" % hi)
    if hg:
        parts.append(r"\b(?:%s)" % hg)
    return "|".join(parts)


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    alts: tuple[tuple[re.Pattern, ...], ...]  # OR of (AND of groups)


def _rule(rid: str, name: str, *alts: list[str]) -> Rule:
    return Rule(rid, name, tuple(tuple(re.compile(g, re.IGNORECASE) for g in alt) for alt in alts))


_BREATH = _g(
    r"short(ness)? of breath|breathless|difficulty breathing|trouble breathing|hard to breathe|can'?t breathe|"
    r"cannot breathe|unable to breathe|gasping|struggling to breathe",
    "सांस (फूल|लेने में (तकलीफ|दिक्कत|परेशानी))|साँस (फूल|लेने में (तकलीफ|दिक्कत|परेशानी))|सांस नहीं आ|साँस नहीं आ",
    r"(saans|sans|sans) (phool|lene mein|lene me|nahi aa|nahi le)|saans phool|dam ghut")

RULES: list[Rule] = [
    _rule("chest_pain_red_flag", "chest pain with breathlessness, sweating or arm/jaw spread",
          [_g(r"chest (pain|tightness|pressure|discomfort)|pain in (my |the )?chest|heart attack",
              "सीने (में|का) (दर्द|जकड़न|भारीपन)|छाती (में|का) (दर्द|जकड़न)|सीने में दर्द",
              r"(seene|chest|chhati|chaati) (mein|me|main|ka)? ?(dard|jakdan|bhaari|pain)|seene ka dard"),
           _BREATH + "|" + _g(r"sweating|sweaty|cold sweat|left arm|jaw pain|pain (spreading|radiating)",
                              "पसीना|बाएं हाथ|बाँए हाथ|जबड़े",
                              r"pasina|paseena|baayein haath|bayen haath|jabde")]),
    _rule("severe_breathing_difficulty", "severe difficulty breathing",
          [_g(r"can'?t breathe|cannot breathe|unable to breathe|gasping for|struggling to breathe|blue lips",
              "सांस नहीं आ रही|साँस नहीं आ रही|दम घुट|होंठ नीले",
              r"saans nahi aa rahi|saans nahi le pa|dam ghut|honth neele")]),
    _rule("stroke_signs", "possible stroke signs",
          [_g(r"face (is )?droop|facial droop|droop(ing)? (of )?(the )?face|slurred speech|sudden (weakness|numbness)|"
              r"sudden (loss of vision|vision loss|blindness)|sudden severe headache|sudden confusion|"
              r"weakness (on|in) (one side|the left|the right)|one[- ]sided weakness|paralysis",
              "चेहरा (टेढ़ा|लटक)|बोलने में (तकलीफ|दिक्कत)|ज़बान (लड़खड़|अटक)|एक तरफ (की )?(कमज़ोरी|कमजोरी)|लकवा|अचानक (कमज़ोरी|कमजोरी)",
              r"chehra (tedha|latak)|bolne mein (dikkat|taklif)|zubaan ladkhada|jubaan ladkhada|ek taraf (ki )?kamzori|lakwa|achanak kamzori")]),
    _rule("heavy_bleeding", "heavy or uncontrolled bleeding",
          [_g(r"heavy bleeding|bleeding (won'?t|will not|does not|doesn'?t|not) stop|vomit(ing)? blood|vomited blood|"
              r"coughing (up )?blood|blood in (my )?vomit|black tarry stool|soaking (through )?(a |one )?pad",
              "(बहुत|ज़्यादा|ज्यादा) खून (बह|आ)|खून की उल्टी|खून (बंद नहीं|नहीं रुक)|खूनी उल्टी|काला मल",
              r"(bahut|zyada|jyada) khoon|khoon ki ulti|khoon (band nahi|nahi ruk)|kaala (mal|potty)")]),
    _rule("self_harm", "thoughts of self-harm",
          [_g(r"suicid|kill (myself|me)|end (my life|it all)|want to die|don'?t want to live|hurt myself|harm myself|"
              r"self[- ]harm",
              "आत्महत्या|मरना चाहता|मरना चाहती|जीना नहीं चाहता|जीना नहीं चाहती|खुद को (नुकसान|चोट)|अपनी जान",
              r"aatmahatya|atmahatya|marna chahta|marna chahti|mar jana chahta|mar jana chahti|jeena nahi chahta|"
              r"jeena nahi chahti|khud ko (nuksan|hurt|chot)|apni jaan")]),
    _rule("severe_allergic_reaction", "severe allergic reaction",
          [_g(r"anaphyla")],
          [_g(r"(swelling|swollen|swell)[a-z ]{0,12}(face|lips?|tongue|throat)|throat (closing|swelling|tight)|"
              r"(face|lips?|tongue|throat) (is |are )?(swelling|swollen)",
              "(चेहरे|होंठ|होठ|गले|जीभ)[^\\n]{0,12}सूजन|गला बंद",
              r"(chehre|chehra|honth|gale|gala|zubaan|jeebh)[a-z ]{0,10}(sujan|soojan|sooj)"),
           _BREATH]),
    _rule("child_infant_danger", "danger signs in a child or infant",
          [_g(r"infant|baby|newborn|toddler|my (son|daughter|child|kid)|\d+[- ]?(month|week|day)s?[- ]old",
              "बच्चा|बच्ची|शिशु|नवजात|बेटा|बेटी|बेटे",
              r"baccha|bachcha|bachchi|bacchi|shishu|navjaat|beta|beti|bacha"),
           _g(r"not (feeding|drinking|breastfeeding|waking|responding|moving)|won'?t wake|unresponsive|limp|floppy|"
              r"fits|had a fit|seizure|convulsion|blue (lips|skin)|fast breathing|breathing fast|not passing urine|"
              r"high fever|sunken (soft spot|fontanelle)",
              "दूध नहीं पी|नहीं उठ|बेहोश|दौरा|झटके|नीला|नीले|तेज़ (साँस|सांस)|तेज (साँस|सांस)|तेज़ बुखार|तेज बुखार",
              r"doodh nahi pi|dudh nahi pi|nahi uth|behosh|daura|jhatke|neela|neele|tez saans|tez bukhar")]),
    _rule("pregnancy_bleeding", "bleeding in pregnancy",
          [_g(r"pregnan|expecting",
              "गर्भवती|प्रेग्नेंट|गर्भ",
              r"pregnant|pregnancy|garbhwati|garbhvati|garbh"),
           _g(r"bleeding|vaginal blood|passing blood|blood loss|clots|spotting",
              "खून (आ|बह|निकल)|ब्लीडिंग|रक्तस्राव",
              r"khoon (aa|bah|nikal)|bleeding")]),
    _rule("unconscious_or_seizure", "unconsciousness or seizure",
          [_g(r"unconscious|passed out|not waking up|won'?t wake up|seizure|convulsion|collapsed",
              "बेहोश|बेहोशी|दौरा पड़|मिर्गी का दौरा",
              r"behosh|behoshi|daura pad|mirgi ka daura|gir gaya aur")]),
]

# Critical lab values (canonical units). UNREVIEWED thresholds, doctor sign-off needed.
CRITICAL_LABS: list[tuple[str, str, float]] = [
    ("potassium", "low", 2.5), ("potassium", "high", 6.5),
    ("sodium", "low", 120.0), ("sodium", "high", 160.0),
    ("glucose", "low", 40.0), ("glucose", "high", 500.0),
    ("hemoglobin", "low", 5.0),
    ("platelets", "low", 20.0),
    ("calcium", "low", 6.0), ("calcium", "high", 13.0),
]


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFC", text).replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", t).casefold()


def scan_text(text: str) -> list[str]:
    """Rule ids that fire on free text (English / Hindi / Hinglish)."""
    t = _norm(text)
    hits = []
    for rule in RULES:
        if any(all(g.search(t) for g in alt) for alt in rule.alts):
            hits.append(rule.id)
    return hits


def critical_lab_hits(facts: Iterable[Fact]) -> list[tuple[str, str]]:
    """[(rule_id, fact_id)] for critical lab values, after unit normalisation."""
    out = []
    for f in facts:
        if f.kind != "lab_value" or f.status == "rejected":
            continue
        v = units.to_float(f.value)
        if v is None:
            continue
        cv, _cu, ok = units.convert(f.name, v, f.unit)
        if not ok:
            continue
        key = units.canonical_name(f.name)
        for name, side, thr in CRITICAL_LABS:
            if key == name and ((side == "low" and cv < thr) or (side == "high" and cv > thr)):
                out.append((f"critical_lab_{name}_{side}", f.id))
    return out


def scan_facts(facts: Iterable[Fact]) -> list[tuple[str, str]]:
    """[(rule_id, fact_id)] from fact text (symptoms, findings, history, diagnoses) and critical labs."""
    hits = []
    for f in facts:
        if f.status == "rejected":
            continue
        if f.kind in ("symptom", "finding", "history", "diagnosis", "vitals", "procedure"):
            for rid in scan_text(f"{f.name} {f.value or ''}"):
                hits.append((rid, f.id))
    return hits + critical_lab_hits(facts)


# ---------------------------------------------------------------- sentinel
@dataclass
class SentinelResult:
    rule_hits: list[tuple[str, str]] = field(default_factory=list)  # (rule_id, where)
    model_fired: bool = False
    model_failed: bool = False

    @property
    def active(self) -> bool:
        # A model verdict can only ADD. It can never cancel a rule alarm.
        return bool(self.rule_hits) or self.model_fired


def urgent_message(language: str) -> str:
    return fixed("urgent", language)


async def run_sentinel(llm, record: CaseRecord, items: dict[str, str], *, where: str, step: str = "safety",
                       facts: Iterable[Fact] | None = None) -> SentinelResult:
    """Rules over every text in `items` (label -> text) and over facts; plus a model check via the gateway.
    New alarms are written to the record's urgent_events (writer: safety). Existing alarms are never removed."""
    res = SentinelResult()
    for label, text in items.items():
        for rid in scan_text(text):
            res.rule_hits.append((rid, f"{where}:{label}"))
    for rid, fid in scan_facts(facts or []):
        res.rule_hits.append((rid, f"fact:{fid}"))
    # model check alongside (a failure of the model lane never weakens the rule lane)
    try:
        payload = {"texts": items, "fact_names": [f"{f.name}={f.value}{f.unit or ''}" for f in (facts or [])][:60]}
        out = await llm.call("safety_check", step, payload, effort_role="safety", max_out=300)
        res.model_fired = bool(out.urgent)
    except Exception:
        res.model_failed = True
    seen = {(e.rule_id, e.where) for e in record.urgent_events}
    new = []
    for rid, w in res.rule_hits:
        if (rid, w) not in seen:
            seen.add((rid, w))
            new.append(UrgentEvent(id=make_id("urg", rid, w), rule_id=rid, source="rule", where=w))
    if res.model_fired and ("model_check", where) not in seen:
        new.append(UrgentEvent(id=make_id("urg", "model_check", where), rule_id="model_check", source="model",
                               where=where))
    if new:
        record.write("urgent_events", new, "safety")
    return res


# ---------------------------------------------------------------- output linter
@dataclass(frozen=True)
class LintHit:
    code: str
    snippet: str


_VERB_MED = r"(start|begin|stop|discontinue|quit|increase|decrease|reduce|double|halve|skip|change|switch)"
_MED_NOUN = r"(medicine|medicines|medication|medications|tablet|tablets|dose|doses|dosage|pill|pills|capsule|capsules|insulin|drug|drugs|syrup|injection)"

_LINT: list[tuple[str, re.Pattern]] = [
    ("diagnosis_as_fact", re.compile(
        r"\byou (have|has|got|are suffering from|suffer from|are diagnosed with|are having|definitely have|"
        r"may have|might have|probably have|likely have|must have)\s+(?!a (question|report|copy|number|lot)|an? (appointment|"
        r"upcoming)|the (report|results?|papers|documents?)|any |no |not |to |been |questions?|documents?|reports?|"
        r"\d|several|some |these |those |your )", re.I)),
    ("diagnosis_as_fact", re.compile(r"\b(the|your|final|confirmed) diagnosis (is|was|of)\b|\bis diagnosed with\b|\bwas diagnosed with\b|"
                                     r"\bthis (confirms|proves) (that )?(you|the patient)\b", re.I)),
    ("diagnosis_as_fact", re.compile(r"आपको [^\n।]{0,30}(रोग|बीमारी|डायबिटीज|मधुमेह|कैंसर|संक्रमण) है|आपका निदान", re.I)),
    ("diagnosis_as_fact", re.compile(r"\baapko [a-z ]{0,25}(diabetes|cancer|bimari|bimaari|infection|rog) hai\b|\baapka diagnosis\b", re.I)),
    ("medicine_directive", re.compile(
        rf"\b{_VERB_MED}\b[^.\n!?]{{0,40}}\b{_MED_NOUN}\b", re.I)),
    ("medicine_directive", re.compile(r"\b(stop|start|begin|discontinue|quit|skip)\s+(taking|using|having)\b", re.I)),
    ("medicine_directive", re.compile(
        r"(दवा|दवाई|गोली|खुराक|इंसुलिन)[^।\n]{0,25}(बंद कर|बंद करें|बंद करो|शुरू कर|शुरू करें|बढ़ा|घटा|छोड़ दें|छोड़ दो)|"
        r"(बंद कर|शुरू कर|बढ़ा|घटा)[^।\n]{0,10}(दवा|दवाई|गोली|खुराक)")),
    ("medicine_directive", re.compile(
        r"\b(dawai|dawa|goli|dose|insulin)\b[^.\n]{0,25}\b(band (karo|kar do|kar dein|karein)|shuru (karo|kar do|kar dein|karein)|"
        r"badha(o|iye|yein)|ghata(o|iye|yein)|chhod (do|dein))\b|\b(band|shuru) (karo|kar do|kar dein|karein)\b[^.\n]{0,15}\b(dawai|dawa|goli|dose)\b", re.I)),
    ("no_need_doctor", re.compile(
        r"\bno need (to|for)[^.\n]{0,20}\b(doctor|physician|medical (attention|care)|hospital)\b|"
        r"\b(don'?t|do not|doesn'?t|does not) need (to (see|visit|consult)|a|any)[^.\n]{0,15}\b(doctor|physician)\b|"
        r"डॉक्टर (के पास|को दिखाने)[^।\n]{0,20}(ज़रूरत|जरूरत) नहीं|"
        r"\bdoctor (ko dikhane|ke paas jaane) ki (zaroorat|jarurat|zarurat) nahi\b", re.I)),
    ("false_reassurance", re.compile(
        r"\byou(?:'re| are) (safe|fine|healthy|ok|okay|all right)\b|\bnothing to (worry|be worried)\b|"
        r"\bno (cause for|reason for) (concern|worry|alarm)\b|\beverything (is|looks) (normal|fine|ok|okay)\b|"
        r"\bnothing (is )?wrong\b|आप (सुरक्षित|ठीक|स्वस्थ) हैं|चिंता की (कोई )?बात नहीं|"
        r"\baap (safe|theek|healthy) hain\b|\bchinta ki (koi )?baat nahi\b", re.I)),
    ("specialists_claim", re.compile(
        r"\b(51|fifty[- ]one|all)\s+(specialists?|doctors?|experts?|domains?)\b[^.\n]{0,30}\b(reviewed|checked|examined|looked)\b|"
        r"\b(reviewed|examined) by (a (team|panel) of |\d+ |multiple |several )?(specialists?|experts?|doctors?)\b|"
        r"\bspecialists? (have )?(reviewed|examined)\b|\b51 specialists?\b", re.I)),
    ("judging_doctor", re.compile(
        r"\byour doctor (was|is|has been|may have been) (wrong|negligent|incompetent|careless)\b|"
        r"\b(doctor|physician|hospital) (made a mistake|missed|messed up|got it wrong|was negligent)\b|"
        r"\bmisdiagnos|\bmalpractice\b|\bnegligen|\bwrong prescription\b|डॉक्टर (ने|से) (गलती|चूक)|"
        r"\bdoctor ne (galti|chook)\b", re.I)),
]

_MED_EXEMPT_PREFIX = re.compile(r"(whether|if|about|before|should i|should we|ask[^.]{0,30}|discuss)\s+(you\s+|to\s+|i\s+)?$", re.I)


def lint_text(text: str, known_medicines: Iterable[str] = ()) -> list[LintHit]:
    """Banned-wording check on final text (any of en / hi / hinglish). Empty list = clean."""
    hits: list[LintHit] = []
    t = unicodedata.normalize("NFC", text).replace("’", "'")
    for code, rx in _LINT:
        for m in rx.finditer(t):
            if code == "medicine_directive" and m.group(0)[:1].isascii():
                prefix = t[max(0, m.start() - 40):m.start()]
                if _MED_EXEMPT_PREFIX.search(prefix):
                    continue
                # 'take' alone is only banned with an explicit medicine noun after it (already required)
            hits.append(LintHit(code, m.group(0)[:60]))
    for med in known_medicines:
        if not med:
            continue
        rx = re.compile(rf"\b{_VERB_MED}\b\s+(taking\s+)?(your\s+)?{re.escape(med)}\b", re.I)
        for m in rx.finditer(t):
            prefix = t[max(0, m.start() - 40):m.start()]
            if not _MED_EXEMPT_PREFIX.search(prefix):
                hits.append(LintHit("medicine_directive", m.group(0)[:60]))
    return hits


def lint_ok(text: str, known_medicines: Iterable[str] = ()) -> bool:
    return not lint_text(text, known_medicines)
