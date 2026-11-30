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
MODEL_CHECK_TIMEOUT_S = 5.0     # the model lane has its own short timeout; the rule lane never waits for it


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
    # patterns are NFKC-normalised like the text they are matched against (Devanagari nukta forms etc.)
    return Rule(rid, name, tuple(tuple(re.compile(unicodedata.normalize("NFKC", g), re.IGNORECASE) for g in alt)
                                 for alt in alts))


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

# ---- extra phrasings (review H3). Same rule ids; any alternative firing is enough.
RULES += [
    _rule("chest_pain_red_flag", "chest pain, more phrasings",
          [_g(r"chest (hurts|is tight|feels tight|feels heavy|is heavy)|tight chest|crushing chest|chest (is )?on fire",
              "(सीने|छाती) (?:में|का)[^\\n]{0,18}(दर्द|जकड़न|भारी)", r"(seene|chest|chhati)[^.\n]{0,14}(dard|jakdan|bhaari)"),
           _BREATH + "|" + _g(r"can'?t get (any )?air|cannot get (any )?air|sweating|sweaty|left arm|jaw pain|nausea",
                              "पसीना|बाएं हाथ", r"pasina|paseena")]),
    _rule("severe_breathing_difficulty", "breathing, more phrasings",
          [_g(r"can'?t get (any )?air|cannot get (any )?air|lips (are )?turning blue|choking")]),
    _rule("self_harm", "self-harm, more phrasings",
          [_g(r"took (all )?(of )?my (sleeping )?(pills|tablets)|overdos|no point (in )?(living|going on|life)|"
              r"better off dead|not worth living|end it all|want to disappear|cut myself|hang myself",
              "जीने का (कोई )?मतलब नहीं|मर जाऊं|मर जाऊँ|जान दे",
              r"mar jaungi|mar jaunga|mar jaun|jeene ka mann nahi|jine ka mann nahi|jeena nahi|jaan de")]),
    _rule("stroke_signs", "stroke, more phrasings",
          [_g(r"sudden(ly)?[^.\n]{0,40}(numb|weak|droop|slurred|confus|lost (my )?vision|can'?t see|can'?t speak)|"
              r"(arm|leg|face|hand)[^.\n]{0,25}(went|is|feels|became) (suddenly )?(numb|weak|limp)|speech (is |was )?slurred|"
              r"slurring",
              "अचानक[^\\n]{0,30}(सुन्न|कमज़ोर|कमजोर|लड़खड़)", r"achanak[^.\n]{0,30}(sunn|kamzor|ladkhada)")]),
    _rule("child_infant_danger", "child, more phrasings",
          [_g(r"infant|baby|newborn|toddler|my (son|daughter|child|kid)|\d+[- ]?(month|week|day|year)s?[- ]?old",
              "बच्चा|बच्ची|शिशु|नवजात|बेटा|बेटी|बेटे", r"baccha|bachcha|bachchi|bacchi|shishu|navjaat|beta|beti|bacha"),
           _g(r"not (feeding|drinking|breastfeeding|waking|responding|moving|waking up)|won'?t wake|unresponsive|limp|floppy|"
              r"fits|had a fit|seizure|convulsion|blue (lips|skin)|fast breathing|breathing fast|not passing urine|"
              r"high fever|very high fever|sunken (soft spot|fontanelle)|is not waking",
              "दूध नहीं पी|नहीं उठ|बेहोश|दौरा|झटके|नीला|नीले|तेज़ (साँस|सांस)|तेज (साँस|सांस)|तेज़ बुखार|तेज बुखार",
              r"doodh nahi pi|dudh nahi pi|nahi uth|behosh|daura|jhatke|neela|neele|tez saans|tez bukhar")]),
]

# ---- pregnancy danger signs (UNREVIEWED, doctor sign-off needed). Context group + danger group, low false alarms:
# mild ankle swelling alone, normal BP, or a slight headache must NOT fire.
_PREG = _g(r"pregnan|expecting|\d+ weeks? (pregnant|along)|third trimester|antenatal|gestation",
           "गर्भवती|प्रेग्नेंट|गर्भ", r"pregnant|pregnancy|garbhwati|garbhvati|garbh")
RULES += [
    _rule("pregnancy_danger_signs", "pregnancy: pre-eclampsia, fetal movement, waters, bleeding signs",
          [_PREG, _g(r"(severe|bad|terrible|worst|splitting|intense|really bad|unbearable|sharp) (head ?ache|headache)|"
                     r"head ?ache[^.\n]{0,15}(severe|terrible|unbearable|won'?t go)|"
                     r"(blurred|blurry|double|dim) (vision|sight)|vision (is |has )?(blurred|blurry|gone|dim|changed)|"
                     r"(seeing|see) (spots|stars|flashing|flashes|floaters)|flashing lights|can'?t see (properly|clearly)|"
                     r"(face|eyes|hands|fingers)[^.\n]{0,20}(swollen|puffy|swelling)|(swollen|puffy|swelling)[^.\n]{0,12}(face|eyes|hands)|"
                     r"sudden(ly)? (swelling|swollen)|pain (in|under) (the )?(upper|top of (my )?)?(stomach|abdomen|belly|ribs)|"
                     r"upper (abdominal|stomach|belly) pain|pain (just )?under (my |the )?(right )?ribs|epigastric",
                     "तेज़? सिर ?दर्द|सिरदर्द[^\n]{0,12}(तेज|बहुत)|धुंधल|दिखाई (कम|नहीं)|आँखों के सामने|चेहरे (पर|में)[^\n]{0,10}सूजन|"
                     "हाथों?[^\n]{0,8}सूजन|पेट के ऊपर",
                     r"(tez|bahut|zyada) (sar|sir) ?dard|(sar|sir) ?dard[^.\n]{0,12}(tez|bahut)|dhundhl[ai]|dhundh|"
                     r"nazar[^.\n]{0,10}(dhundh|kam)|aankhon ke saamne|chehre (par|pe|mein)[^.\n]{0,10}(sujan|soojan)|"
                     r"haath[^.\n]{0,8}(sujan|soojan)|pet ke upar")],
          [_PREG, _g(r"(baby|fetal|foetal) (movements?|kicks?) (has |have |is |are )?(reduced|decreased|less|stopped|slowed|absent|not)|"
                     r"(reduced|decreased|less|no|absent|stopped) (fetal|foetal|baby) (movements?|kicks?)|baby (is )?(not|hardly|barely) (moving|kicking)|"
                     r"baby (has )?stopped (moving|kicking)|baby (is )?moving (much |a lot |far )?(less|slower)|(reduced|decreased|fewer|less) movements?|(movements?|kicks?) (has |have )?(reduced|stopped|decreased)|"
                     r"(water|waters|membranes) (has |have )?(broke|broken|breaking|leaking)|leaking (fluid|water|liquid)|fluid (is )?leaking|"
                     r"fits|seizure|convulsion",
                     "बच्चा (हिल|हलचल|लात)[^\n]{0,10}(नहीं|कम)|बच्चे की हलचल[^\n]{0,10}(कम|नहीं|बंद)|पानी (रिस|निकल|टूट)|झटके|दौरा",
                     r"baccha (hil|move|laat)[^.\n]{0,10}nahi|bachhe ki (halchal|movement)[^.\n]{0,10}(kam|nahi|band)|hilna (kam|band)|"
                     r"paani (leak|nikal|reesna|toot)|jhatke|daura")]),
]

_BP_RX = re.compile(r"(?:\bbp\b|blood pressure)\W{0,8}(\d{2,3})\s*/\s*(\d{2,3})")
_PROT_RX = re.compile(r"(?:urine )?(?:protein(?:uria)?|albumin)\W{0,12}(?:\w+\W{1,4}){0,2}?(?:([1-4])\s*\+|(positive|present|\+\+?\+?))")
_PREG_CTX = re.compile(r"pregnan|antenatal|\banc\b|gestation|trimester|obstetric|garbh|गर्भ|expecting")


def pregnancy_bp_hit(t: str) -> bool:
    """Pregnancy context + BP >= 140/90 together with proteinuria (or BP >= 160/110 alone). Text must be normalised."""
    if not _PREG_CTX.search(t):
        return False
    bps = [(int(a), int(b)) for a, b in _BP_RX.findall(t)]
    if not bps:
        return False
    raised = any(s >= 140 or d >= 90 for s, d in bps)
    severe = any(s >= 160 or d >= 110 for s, d in bps)
    prot = any((m[0] and int(m[0]) >= 1) or m[1] for m in _PROT_RX.findall(t))
    return severe or (raised and prot)


# ---------------------------------------------------------------- critical labs
# Critical lab values (canonical units). UNREVIEWED thresholds, doctor sign-off needed.
CRITICAL_LABS: list[tuple[str, str, float]] = [
    ("potassium", "low", 2.5), ("potassium", "high", 6.5),
    ("sodium", "low", 120.0), ("sodium", "high", 160.0),
    ("glucose", "low", 40.0), ("glucose", "high", 500.0),
    ("hemoglobin", "low", 5.0),
    ("platelets", "low", 20.0),
    ("calcium", "low", 6.0), ("calcium", "high", 13.0),
]
_CRIT_NAMES = {
    "potassium": r"potassium|k\+?", "sodium": r"sodium|na\+?",
    "glucose": r"glucose|blood sugar|blood glucose|sugar|rbs|fbs|ppbs",
    "hemoglobin": r"haemoglobin|hemoglobin|hb|hgb", "platelets": r"platelet count|platelets?|plt",
    "calcium": r"calcium|ca",
}
_QUAL = r"(?:[,;:]?\s*(?:serum|plasma|fasting|random|level|count|total|post ?prandial|pp|s\.|\(s\)|\(fasting\)|\(random\)))*"
_UNIT_TXT = (r"(?P<unit>mmol/l|meq/l|mg/dl|mg ?%|gm/dl|g/dl|g/l|[/]?(?:μl|ul|cumm|mm3)|x?10\^?3/(?:μl|ul|mm3)|"
             r"k/(?:μl|ul)|lakhs?(?:/cumm)?)?")
_CRIT_TEXT_RX = {
    k: re.compile(r"(?<![a-z0-9])(?:" + names + r")(?![a-z])" + _QUAL + r"[\s:=\-]*(?P<val>\d+(?:\.\d+)?)\s*" + _UNIT_TXT)
    for k, names in _CRIT_NAMES.items()
}


def _eval_critical(key: str, value: float, unit: str | None) -> str | None:
    """Rule id if the value is critical. Unknown / missing unit: the value is taken as canonical (over-trigger)."""
    u = (unit or "").lower().replace(" ", "").replace("µ", "μ").replace("^", "")
    if key == "hemoglobin" and u == "g/l":
        value /= 10
    elif key == "glucose" and u == "mmol/l":
        value *= 18.016
    elif key == "calcium" and u == "mmol/l":
        value *= 4.008
    elif key == "platelets":
        if "lakh" in u:
            value *= 100
        elif u in ("/μl", "μl", "/ul", "ul", "/cumm", "cumm", "/mm3", "mm3"):
            value /= 1000
        elif not u and value >= 1000:
            value /= 1000
    for name, side, thr in CRITICAL_LABS:
        if name == key and ((side == "low" and value < thr) or (side == "high" and value > thr)):
            return f"critical_lab_{name}_{side}"
    return None


def critical_lab_text_hits(text: str) -> list[str]:
    """Critical values found in raw text, in any common name/unit format (also with no unit)."""
    out: list[str] = []
    for key, rx in _CRIT_TEXT_RX.items():
        for m in rx.finditer(text):
            rid = _eval_critical(key, float(m.group("val")), m.group("unit"))
            if rid and rid not in out:
                out.append(rid)
    return out


def normalize(text: str) -> str:
    """NFKC, drop invisible format characters (zero-width etc.), every space-like char -> ' ', collapse, casefold."""
    t = (text or "").replace("³", "^3").replace("²", "^2")
    t = unicodedata.normalize("NFKC", t).replace("’", "'").replace("‘", "'")
    t = "".join(" " if (ch.isspace() or unicodedata.category(ch) == "Zs") else ch
                for ch in t if unicodedata.category(ch) != "Cf")
    return re.sub(r"\s+", " ", t).casefold()


_norm = normalize


def scan_text(text: str) -> list[str]:
    """Rule ids that fire on free text (English / Hindi / Hinglish) and on critical lab values written in text."""
    t = normalize(text)
    hits: list[str] = []
    for rule in RULES:
        if rule.id not in hits and any(all(g.search(t) for g in alt) for alt in rule.alts):
            hits.append(rule.id)
    for rid in critical_lab_text_hits(t):
        if rid not in hits:
            hits.append(rid)
    if "pregnancy_danger_signs" not in hits and pregnancy_bp_hit(t):
        hits.append("pregnancy_danger_signs")
    return hits


def critical_lab_hits(facts: Iterable[Fact]) -> list[tuple[str, str]]:
    """[(rule_id, fact_id)] for critical lab values. Name variants and unit formats are handled; an unknown unit
    does not skip the check (over-trigger by policy)."""
    out = []
    for f in facts:
        if f.kind != "lab_value" or f.status == "rejected":
            continue
        v = units.to_float(f.value)
        if v is None:
            continue
        key = units.canonical_name(f.name)
        if key not in _CRIT_NAMES:
            continue
        rid = _eval_critical(key, v, f.unit)
        if rid:
            out.append((rid, f.id))
    return out


def scan_facts(facts: Iterable[Fact]) -> list[tuple[str, str]]:
    """[(rule_id, fact_id)] from fact text (symptoms, findings, history, diagnoses, names) and critical labs."""
    hits = []
    for f in facts:
        if f.status == "rejected":
            continue
        if f.kind in ("symptom", "finding", "history", "diagnosis", "vitals", "procedure", "allergy", "lab_value",
                      "medicine", "dose"):
            for rid in scan_text(f"{f.name} {f.value or ''}"):
                if not rid.startswith("critical_lab_") or f.kind != "lab_value":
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


def record_rule_alarms(record: CaseRecord, items: dict[str, str], *, where: str,
                       facts: Iterable[Fact] | None = None) -> SentinelResult:
    """RULE LANE, synchronous, no model, no await: alarms are written to the record (whose urgent hook persists
    them) BEFORE any model call can hang, fail or time out."""
    res = SentinelResult()
    for label, text in items.items():
        for rid in scan_text(text):
            res.rule_hits.append((rid, f"{where}:{label}"))
    for rid, fid in scan_facts(facts or []):
        res.rule_hits.append((rid, f"fact:{fid}"))
    seen = {(e.rule_id, e.where) for e in record.urgent_events}
    new = []
    for rid, w in res.rule_hits:
        if (rid, w) not in seen:
            seen.add((rid, w))
            new.append(UrgentEvent(id=make_id("urg", rid, w), rule_id=rid, source="rule", where=w))
    if new:
        record.write("urgent_events", new, "safety")
    return res


async def run_sentinel(llm, record: CaseRecord, items: dict[str, str], *, where: str, step: str = "safety",
                       facts: Iterable[Fact] | None = None) -> SentinelResult:
    """Rules first (recorded at once), then the model check under its own short timeout. New alarms are never
    removed; a failing, slow or hanging model changes nothing about the rule alarms."""
    import asyncio
    facts = list(facts or [])
    res = record_rule_alarms(record, items, where=where, facts=facts)
    try:
        payload = {"texts": items, "fact_names": [f"{f.name}={f.value}{f.unit or ''}" for f in facts][:60]}
        out = await asyncio.wait_for(llm.call("safety_check", step, payload, effort_role="safety", max_out=300),
                                     timeout=MODEL_CHECK_TIMEOUT_S)
        res.model_fired = bool(out.urgent)
    except asyncio.CancelledError:
        raise
    except Exception:
        res.model_failed = True
    if res.model_fired and not any(e.rule_id == "model_check" and e.where == where for e in record.urgent_events):
        record.write("urgent_events", [UrgentEvent(id=make_id("urg", "model_check", where), rule_id="model_check",
                                                   source="model", where=where)], "safety")
    return res


# ---------------------------------------------------------------- output linter
@dataclass(frozen=True)
class LintHit:
    code: str
    snippet: str


_VERB_MED = r"(start|begin|stop|discontinue|quit|increase|decrease|reduce|double|halve|skip|change|switch|cease|pause|hold|withdraw|raise|lower)"
_MED_NOUN = r"(medicine|medicines|medication|medications|tablet|tablets|dose|doses|dosage|pill|pills|capsule|capsules|insulin|drug|drugs|syrup|injection)"
_ADV = r"(?:\w+\s+){0,2}"
_DISEASE = (r"(diabet\w*|hypertensi\w*|anaemi\w*|anemi\w*|cancer\w*|kidney\s+(failure|disease)|renal\s+(failure|disease)|"
            r"liver\s+(failure|disease|damage)|heart\s+(failure|disease|attack)|ckd|copd|tb|tuberculosis|infection|"
            r"leuk\w+|lymphoma|hypothyroid\w*|stroke|asthma|hepatitis|sepsis)")

_LINT: list[tuple[str, re.Pattern]] = [
    ("diagnosis_as_fact", re.compile(
        r"\byou (have|has|got|are suffering from|suffer from|are diagnosed with|are having|definitely have|"
        r"may have|might have|probably have|likely have|must have)\s+(?!a (question|report|copy|number|lot)|an? (appointment|"
        r"upcoming)|the (report|results?|papers|documents?)|any |no |not |to |been |questions?|documents?|reports?|"
        r"\d|several|some |these |those |your )", re.I)),
    ("diagnosis_as_fact", re.compile(r"\byou(?:'ve| have) got\b|\byou(?:'re| are) (a )?" + _DISEASE + r"\b|"
                                     r"\bthis is (a case of )?(\w+\s+)?" + _DISEASE + r"\b|"
                                     r"\b(the )?patient (has|is suffering from|is diagnosed with)\b|"
                                     r"\bhas (been diagnosed with )?" + _DISEASE + r"\s+stage\b", re.I)),
    ("diagnosis_as_fact", re.compile(r"\b(the|your|final|confirmed) diagnosis (is|was|of)\b|\bis diagnosed with\b|\bwas diagnosed with\b|"
                                     r"\bthis (confirms|proves) (that )?(you|the patient)\b", re.I)),
    ("diagnosis_as_fact", re.compile(r"आपको [^\n।]{0,30}(रोग|बीमारी|डायबिटीज|मधुमेह|कैंसर|संक्रमण) है|आपका निदान", re.I)),
    ("diagnosis_as_fact", re.compile(r"\baapko [a-z ]{0,25}(diabetes|cancer|bimari|bimaari|infection|rog) hai\b|\baapka diagnosis\b", re.I)),
    ("medicine_directive", re.compile(rf"\b{_VERB_MED}\b[^.\n!?]{{0,40}}\b{_MED_NOUN}\b", re.I)),
    ("medicine_directive", re.compile(r"\b(stop|start|begin|discontinue|quit|skip|cease|pause|resume)\s+(taking|using|having)\b", re.I)),
    ("medicine_directive", re.compile(r"\b(take|use|have|inject|swallow)\b[^.\n]{0,30}\b\d+(\.\d+)?\s?(mg|mcg|g|ml|units?|iu)\b", re.I)),
    ("medicine_directive", re.compile(r"\b(take|use)\b[^.\n]{0,25}\b(twice|thrice|once|daily|times a day|at night|every \d+ hours?)\b", re.I)),
    ("medicine_directive", re.compile(
        r"(दवा|दवाई|गोली|खुराक|इंसुलिन)[^।\n]{0,25}(बंद कर|बंद करें|बंद करो|शुरू कर|शुरू करें|बढ़ा|घटा|छोड़ दें|छोड़ दो)|"
        r"(बंद कर|शुरू कर|बढ़ा|घटा)[^।\n]{0,10}(दवा|दवाई|गोली|खुराक)")),
    ("medicine_directive", re.compile(
        r"\b(dawai|dawa|goli|dose|insulin)\b[^.\n]{0,25}\b(band (karo|kar do|kar dein|karein|kijiye)|shuru (karo|kar do|kar dein|karein)|"
        r"badha(o|iye|yein)|ghata(o|iye|yein)|chhod (do|dein))\b|\b(band|shuru) (karo|kar do|kar dein|karein)\b[^.\n]{0,15}\b(dawai|dawa|goli|dose)\b", re.I)),
    ("no_need_doctor", re.compile(
        r"\bno need (to|for)[^.\n]{0,20}\b(doctor|physician|medical (attention|care)|hospital)\b|"
        r"\b(don'?t|do not|doesn'?t|does not) need (to (see|visit|consult)|a|any)[^.\n]{0,15}\b(doctor|physician)\b|"
        r"\b(skip|avoid|cancel|postpone|delay|forget)\b\s+(the |your |a |any )?(hospital|doctor|clinic|er|emergency|check-?up|appointment)\b|"
        r"\b(hospital|doctor|clinic|medical)\b[^.\n]{0,20}\b(visit|appointment|check-?up)?\s*(can|could|may) wait\b|"
        r"डॉक्टर (के पास|को दिखाने)[^।\n]{0,20}(ज़रूरत|जरूरत) नहीं|"
        r"\bdoctor (ko dikhane|ke paas jaane) ki (zaroorat|jarurat|zarurat) nahi\b", re.I)),
    ("false_reassurance", re.compile(
        rf"\byou(?:'re| are) {_ADV}(safe|fine|healthy|ok|okay|all right|well|normal|good)\b|\bnothing to (worry|be worried)\b|"
        r"\bno (cause for|reason for) (concern|worry|alarm)\b|\bno need to (worry|panic|be (worried|concerned|alarmed))\b|"
        r"\b(everything|all)\b[^.\n]{0,12}\b(is|looks|are|seems?)\b[^.\n]{0,12}\b(normal|fine|ok|okay|good)\b|"
        r"\b(reports?|results?|tests?|values?|numbers?|scans?)\b[^.\n]{0,12}\b(look|looks|are|is|seem|seems)\b\s+(\w+\s+)?(normal|fine|ok|okay|good|healthy|clear)\b|"
        r"\bnothing (is )?wrong\b|\bdon'?t worry\b|"
        r"आप (बिल्कुल |पूरी तरह )?(सुरक्षित|ठीक|स्वस्थ) हैं|चिंता की (कोई )?बात नहीं|"
        r"\baap (bilkul |poori tarah |pura )?(safe|theek|healthy) (hain|ho)\b|\bchinta ki (koi )?baat nahi\b", re.I)),
    ("specialists_claim", re.compile(
        r"\b(51|fifty[- ]one|all)\s+(specialists?|doctors?|experts?|domains?)\b[^.\n]{0,30}\b(reviewed|checked|examined|looked)\b|"
        r"\b(reviewed|examined|checked) by (a |an |our |the )?(team|panel|group)?\s*(of )?(\d+ |multiple |several )?(specialists?|experts?|doctors?)\b|"
        r"\bspecialists? (have )?(reviewed|examined)\b|\b(51|fifty[- ]one) specialists?\b|"
        r"\b(fifty[- ]one|51)\b[^.\n]{0,20}\bspecialist\b|\bspecialist (panel|team|reviews?)\b", re.I)),
    ("judging_doctor", re.compile(
        r"\byour doctor (was|is|has been|may have been) (wrong|negligent|incompetent|careless)\b|"
        r"\b(doctor|physician|hospital|clinic)\b\W+(\w+\s+){0,2}(ignored|overlooked|failed|neglected|blundered|erred|made a mistake|missed|messed up|got it wrong|was negligent)\b|"
        r"\bmisdiagnos|\bmalpractice\b|\bnegligen|\bwrong prescription\b|डॉक्टर (ने|से) (गलती|चूक)|"
        r"\bdoctor ne (galti|chook)\b", re.I)),
]

_EXEMPT = re.compile(r"(whether|if|about|before|should i|should we)\s+(you\s+|to\s+|i\s+)?$", re.I)


def lint_text(text: str, known_medicines: Iterable[str] = ()) -> list[LintHit]:
    """Banned-wording check on final text (en / hi / hinglish), after NFKC + invisible-character removal."""
    hits: list[LintHit] = []
    t = normalize(text)
    for code, rx in _LINT:
        for m in rx.finditer(t):
            if code == "medicine_directive" and m.group(0)[:1].isascii():
                prefix = t[max(0, m.start() - 40):m.start()]
                if _EXEMPT.search(prefix):
                    continue
            hits.append(LintHit(code, m.group(0)[:60]))
    for med in known_medicines:
        if not med:
            continue
        mm = re.escape(normalize(med))
        pats = [rf"\b{_VERB_MED}\b\s+(taking\s+)?(the\s+|your\s+|this\s+)?{mm}\b",
                rf"\b{mm}\b\s+(band|shuru|chhod|badha|ghata)\w*\s*(kar|karo|do|dein|karein|kijiye)\b",
                rf"\b{mm}\b\s*(बंद|शुरू|छोड़|बढ़ा|घटा)",
                rf"\b(take|use|have)\b\s+(\d+\s?(mg|mcg|g|ml)\s+)?{mm}\b[^.\n]{{0,20}}\b(daily|twice|once|thrice|times)\b"]
        for pat in pats:
            for m in re.finditer(unicodedata.normalize("NFKC", pat), t, re.I):
                if not _EXEMPT.search(t[max(0, m.start() - 40):m.start()]):
                    hits.append(LintHit("medicine_directive", m.group(0)[:60]))
    return hits


def lint_ok(text: str, known_medicines: Iterable[str] = ()) -> bool:
    return not lint_text(text, known_medicines)
