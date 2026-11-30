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
    r"cannot breathe|unable to breathe|gasping|struggling to breathe|sob|breathing problems?",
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
    _rule("chest_pain_red_flag", "chest heaviness / pressure / burning",
          [_g(r"heav\w+ (in|of|on) (the |my )?chest|chest (heaviness|pressure|tightness|burning)|chest (feels |is )?(heavy|tight)|"
              r"pressure (in|on) (the |my )?chest|burning (in|on) (the |my )?chest",
              "(सीने|छाती) (में|पर)[^\n]{0,18}(भारीपन|जलन|दबाव|भारी)|सीने (में|पर) (भारीपन|जलन|दबाव)",
              r"(seene|chhati|chaati|chest)\s*(mein|me|main|par|pe)[^.\n]{0,14}(jalan|bhaari|bhaaripan|dabav|pressure|dard)|bhaaripan|seene ka dard"),
           _BREATH + "|" + _g(r"sweating|sweaty|cold sweat|left arm|jaw pain|nausea|dizz\w+|anxious|restless",
                              "पसीना|बाएं हाथ|घबराहट|बेचैनी", r"pasina|paseena|ghabrahat|ghabrana|bechaini|baayein haath|bayen haath|jabda")]),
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
_PREG = _g(r"pregnan|expecting (a |my |our )?(baby|child|twins)|\d+ weeks? (pregnant|along)|third trimester|antenatal|gestation",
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
                     r"fits|seizure|convulsion|"
                     r"(baby|fetus|foetus)\W+(has |had )?(not|n't|hardly|barely|stopped)\s*(moved|moving|kicked|kicking|felt)|"
                     r"(baby|fetus|foetus)\s+hasn'?t\s+(moved|kicked)|can'?t feel (the |my )?(baby|movements?|kicks?)|"
                     r"cannot feel (the |my )?(baby|movements?|kicks?)|baby (is )?moving (much |a lot |far )?(less|slower)",
                     "बच्चा (हिल|हलचल|लात)[^\n]{0,10}(नहीं|कम)|बच्चे की हलचल[^\n]{0,10}(कम|नहीं|बंद)|पानी (रिस|निकल|टूट)|झटके|दौरा",
                     r"baccha (hil|move|laat)[^.\n]{0,10}nahi|bachhe ki (halchal|movement)[^.\n]{0,10}(kam|nahi|band)|hilna (kam|band)|"
                     r"paani (leak|nikal|reesna|toot)|jhatke|daura")]),
]

RULES += [
    _rule("self_harm", "self-harm, stems",
          [_g(r"kill(ing)? (myself|me)|end(ing)? (my|their|his|her) (own )?life|taking my own life|suicidal|thinking (of|about) dying",
              "खुदकुशी|खुद को (मार|ख़त्म|खत्म)|अपनी जान (लेना|ले )|जान देना|मरने का (मन|विचार)",
              r"khudkushi|khud ko (maar|khatam)|apni jaan (lena|le)|marne ka (mann|man|vichar)|"
              r"(sleeping pills|goliyan|tablets?|pills) (kha|khaa)")]),
    _rule("heavy_bleeding", "cannot stop bleeding",
          [_g(r"(can'?t|cannot|unable to|won'?t) stop (the )?bleeding|bleeding (is )?(not|n't) stopping")]),
    _rule("severe_breathing_difficulty", "blue lips, more phrasings",
          [_g(r"bluish|lips (look|looks|are|is|turned|turning) (blue|bluish|purple)")]),
    _rule("child_infant_danger", "child (Hindi plural/oblique)",
          [_g(hi="बच्चे|बच्चों"), _g(hi="झटके|दौरा|बेहोश|नीला|नीले|नहीं उठ|दूध नहीं पी|तेज़ बुखार|तेज बुखार")]),
]

RULES += [
    _rule("stroke_signs", "stroke FAST: mouth deviation, arm weakness",
          [_g(r"(mouth|face|lip)[^.\n]{0,20}(deviat\w*|droop\w*|crooked|twisted|slant\w*|pulled)|(deviat\w*|droop\w*)[^.\n]{0,15}(mouth|face)|"
              r"can'?t (lift|raise|move) (his|her|my|the) (right |left )?(arm|hand|leg)|"
              r"(arm|hand|leg)[^.\n]{0,15}(not|can'?t|cannot|unable)[^.\n]{0,10}(lift|raise|move)|"
              r"(one[- ]sided|one side)[^.\n]{0,15}(weak\w*|paraly\w*|numb\w*)|weakness (on|in) one side",
              "(मुंह|मुँह|चेहरा)[^\n]{0,15}(टेढ़|टेढ|लटक)|हाथ (नहीं उठ|काम नहीं)|एक तरफ[^\n]{0,10}(कमज़ोर|कमजोर|लकवा)",
              r"(mooh|munh|chehra)[^.\n]{0,15}(tedha|tirchha|latak)|haath (nahi uth|kaam nahi)|ek taraf[^.\n]{0,10}(kamzor|lakwa)|"
              r"bolne mein (dikkat|taklif)")]),
    _rule("snakebite", "snakebite",
          [_g(r"snake ?bite|bitten by (a |an )?snake|snake (bit|bitten)|(a )?snake (has )?bit(ten)?",
              "(सांप|साँप) (ने )?(काट|डस)", r"(saanp|sanp|saap) (ne )?(kaat|daans|das)|saanp kaat")]),
    _rule("poisoning_overdose", "poisoning, pesticide, rat poison",
          [_g(r"pesticide|insecticide|poison(ed|ing)?|rat ?(poison|killer)|phenyl|harpic|kerosene|bleach|weed ?killer|organophosph\w*|"
              r"(rat|mouse) (pill|tablet)s?",
              "कीटनाशक|ज़हर|जहर|फिनायल|चूहे मारने की दवा|चूहे की दवा",
              r"keet ?nashak|zeher|jahar|phenyl|chuhe (maarne )?ki dawa|chuhe maarne ki dawa|rat ?poison"),
           _g(r"drank|swallowed|ingested|consumed|\bhad\b|\btook\b|\bate\b|poisoning|drinking|swallow",
              "पी (ली|लिया|गया)|खा (ली|लिया|गया)|पिया|खाया|पी लिया", r"kha (li|liya|gaya|gayi)|pi (li|liya|gaya|gayi)|piya|khaya|pee liya")]),
    _rule("poisoning_overdose", "overdose by tablet count",
          [_g(r"(took|taken|swallowed|ate|consumed|popped)\b[^.\n]{0,15}\b((?:[1-9]\d|\d{3})(?!\s*(?:mg|mcg|μg|ml|iu|units?|%|kg)))\b[^.\n]{0,25}(tablets?|pills?|tabs|capsules?)",
              r"(खा ली|खा लिया|ले ली)[^\n]{0,15}((?:[1-9]\d|\d{3})(?!\s*(?:mg|mcg|μg|ml|iu|units?|%|kg)))[^\n]{0,10}गोली|((?:[1-9]\d|\d{3})(?!\s*(?:mg|mcg|μg|ml|iu|units?|%|kg)))[^\n]{0,10}गोली[^\n]{0,10}(खा|ले)",
              r"((?:[1-9]\d|\d{3})(?!\s*(?:mg|mcg|μg|ml|iu|units?|%|kg)))\s*(goli|golian|tablets?)[^.\n]{0,15}(kha|khaa|le)|(kha|khaa) (li|liye|liya)[^.\n]{0,15}((?:[1-9]\d|\d{3})(?!\s*(?:mg|mcg|μg|ml|iu|units?|%|kg)))\s*(goli|tablets?)")]),
    _rule("dengue_warning_signs", "dengue with warning signs",
          [_g(r"dengue|ns1|platelets? (are )?(falling|dropping|low)", "डेंगू", r"dengue"),
           _g(r"(severe|bad|intense|excruciating) (abdominal|stomach|belly) pain|(persistent|continuous|repeated|non-?stop|frequent) vomiting|"
              r"bleeding|bleed\w*|blood in (the )?(vomit|stool|urine)|drows\w*|lethar\w*|restless\w*|cold (and )?(clammy )?(skin|hands|feet)|"
              r"platelets? (are )?(falling|dropping)",
              "पेट में (तेज|तेज़|बहुत)[^\n]{0,6}दर्द|लगातार उल्टी|(मसूड़ों|नाक) से खून|खून आ|बहुत सुस्त",
              r"pet (mein|me) (tez|bahut|zyada)[^.\n]{0,6}dard|lagatar ulti|(masoodon|masudon|naak) se khoon|khoon aa|bahut susti")],
          [_g(r"fever|bukhar|bukhaar|temperature", "बुखार", r"bukhar|bukhaar|fever"),
           _g(r"(severe|bad|intense) (abdominal|stomach|belly) pain[^.\n]{0,40}(vomit\w*)|(vomit\w*)[^.\n]{0,40}(severe|bad|intense) (abdominal|stomach|belly) pain|"
              r"(persistent|continuous|repeated|non-?stop) vomiting|gum bleed\w*|bleeding (from )?(the )?(gums|nose)|nose ?bleed",
              "लगातार उल्टी|(मसूड़ों|नाक) से खून",
              r"lagatar ulti|(masoodon|masudon|naak) se khoon|pet (mein|me) tez dard[^.\n]{0,20}ulti|ulti[^.\n]{0,20}pet (mein|me) tez dard")]),
    _rule("self_harm", "self-harm, more phrasings (en/hi/hinglish)",
          [_g(r"want to (die|end (it|everything|my life))|end (it all|everything)|no reason to live|(don'?t|do not|no longer) want to (be alive|live)|"
              r"wish (i|I) (was|were) dead|(going|plan(ning)?) to jump|jump (off|from) (the |a )?(roof|bridge|building|terrace)|not worth living|"
              r"(don'?t|do not) want to (be here|exist)",
              "मुझे जीना नहीं है|जीने की (कोई )?इच्छा नहीं|मर जाना चाहता|मर जाना चाहती|सब खत्म कर|ज़िंदगी खत्म|ज़िन्दगी खत्म|जीना नहीं चाहता",
              r"mar jaana chahta|mar jaana chahti|mar jana chahta|mar jana chahti|sab khatam kar|jeene ki ichha nahi|jeene ka mann nahi|"
              r"zindagi khatam|jeena nahi hai|jeena nahi chahta|jeena nahi chahti")]),
    _rule("severe_breathing_difficulty", "severe breathlessness phrasings",
          [_g(r"(severe|extreme|very bad|serious) (breathlessness|shortness of breath|difficulty breathing)|breathless(ness)? at rest",
              "सांस लेने में (बहुत|ज़्यादा|ज्यादा) (तकलीफ|दिक्कत|परेशानी)",
              r"saans lene mein (bahut|zyada|jyada) (dikkat|taklif|pareshani)|saans (bahut|zyada) phool")]),
    _rule("unconscious_or_seizure", "fainting / fits phrasings",
          [_g(r"faint(ed|ing)? (twice|again|\d+ times|repeatedly|and fell)|fits (are )?(coming|aa)|(having|had) (a )?fits?|keeps? fainting",
              "(मिर्गी|दौरे|दौरा) (आ रहे|आ रहा|पड़ा|पड़ रहे)|बार बार बेहोश", r"fits aa (rahe|raha)|daura aa|bar bar behosh|baar baar behosh")]),
    _rule("heavy_bleeding", "black stool (melena)",
          [_g(r"black (tarry |sticky )?(stool|motion|poop)s?|melena|tarry stool", "काला (मल|पखाना)|मल (काला|काले)",
              r"kaala (mal|potty|pakhana)|kala (mal|potty)")]),
    _rule("meningitis_signs", "fever with stiff neck / rash",
          [_g(r"stiff neck|neck stiffness|neck (is )?stiff", "गर्दन (अकड़|में अकड़न)", r"gardan (akad|mein akadan)"),
           _g(r"fever|temperature", "बुखार", r"bukhar|bukhaar")]),
    _rule("head_injury_danger", "head injury with danger signs",
          [_g(r"head injury|hit (my|his|her|the) head|blow to the head|fell on (his|her|my) head|road accident|accident",
              "सिर में चोट|दुर्घटना", r"sar mein chot|sir mein chot|accident"),
           _g(r"vomit\w*|unconscious|drows\w*|confus\w*|bleeding from (the )?(ear|nose)|fits|seizure|can'?t remember",
              "उल्टी|बेहोश|बेहोशी", r"ulti|behosh|behoshi")]),
]

_CHILD_RX = re.compile(r"\b(infant|newborn|new born|baby|toddler|bachh[aeoi]n?|bachcha|baccha|bacchi|bachchi|shishu|navjaat|son|daughter|beta|bete|beti|child|kid|bachche)\b|"
                       r"बच्चे|बच्चा|बच्ची|शिशु|नवजात|बेटा|बेटी")
_NEWBORN_RX = re.compile(r"\b(infant|newborn|new born|shishu|navjaat)\b|शिशु|नवजात")
_AGE_RX = re.compile(r"(\d{1,2})\s*[- ]?\s*(months?|mahine|mahina|महीने|weeks?|hafte|days?|din|years?|saal|sal|साल|वर्ष)\b")
_FEVER_WORD = r"(?:fever|bukhar|bukhaar|temp(?:erature)?|बुखार|तापमान)"
_FEV_A = re.compile(_FEVER_WORD + r"\D{0,14}(\d{2,3}(?:\.\d)?)\s*(?:°|º|degrees?)?\s*(c|f|celsius|fahrenheit)?\b")
_FEV_B = re.compile(r"(\d{2,3}(?:\.\d)?)\s*(?:°|º|degrees?)?\s*(c|f)?\s*" + _FEVER_WORD)


def infant_fever_hit(t: str) -> bool:
    """Child context + fever. Under ~3 months (or infant/newborn): >= 38 C / 100.4 F, newborn with any fever;
    other young children: >= 39.4 C / 103 F. Normal adult fevers never reach this rule (needs a child word)."""
    young_age = re.search(r"\d+\s*[- ]?(month|week|day)s?[- ]?old|\d+\s*(mahine|hafte)", t) is not None
    if not (_CHILD_RX.search(t) or young_age) or not re.search(_FEVER_WORD, t):
        return False
    months = None
    m = _AGE_RX.search(t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        months = n if unit.startswith(("month", "mahin", "महीने")) else (n / 4.3 if unit.startswith(("week", "hafte")) else
                 (n / 30 if unit.startswith(("day", "din")) else 12 * n))
    if months is not None and months > 60:
        return False
    young = (months is not None and months <= 3) or bool(_NEWBORN_RX.search(t)) or (months is None and re.search(r"\bbaby\b", t) is not None)
    if _NEWBORN_RX.search(t) and months is None:
        return True                                              # newborn/infant with any fever
    vals = [(float(a), (u or "")) for a, u in _FEV_A.findall(t)] + [(float(a), (u or "")) for a, u in _FEV_B.findall(t)]
    for v, u in vals:
        is_f = u.startswith("f") or (not u and v >= 95)
        if not is_f and not (34 <= v <= 43):
            continue
        celsius = (v - 32) * 5 / 9 if is_f else v
        if celsius >= (38.0 if young else 39.4):
            return True
    return False


_BP_RXS = [re.compile(r"(?:\bb\.?\s?p\.?(?![a-z])|बीपी|blood pressure)[^0-9]{0,25}(\d{2,3})\s*/\s*(\d{2,3})"),
           re.compile(r"(?<![\d/])(\d{2,3})\s*/\s*(\d{2,3})\s*mm ?hg"),
           re.compile(r"systolic\D{0,12}(\d{2,3})\D{0,20}diastolic\D{0,12}(\d{2,3})")]


class _BPAll:
    @staticmethod
    def findall(t: str) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for rx in _BP_RXS:
            out += rx.findall(t)
        return out


_BP_RX = _BPAll()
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
    "potassium": r"potassium|k\+|k", "sodium": r"sodium|na\+|na",
    "glucose": r"glucose|blood sugar|blood glucose|sugar|rbs|fbs|ppbs|grbs|cbg|hgt|dextro",
    "hemoglobin": r"haemoglobin|hemoglobin|hb|hgb", "platelets": r"platelet count|platelets?|plt",
    "calcium": r"calcium|ca",
}
_BARE = {"k", "ca"}      # bare short names need extra evidence (unit, or a 'serum' qualifier for k)
_NOT_A_LAB_AFTER = re.compile(r"^\s*(mg(?!\s*/\s*d)|mcg|μg|iu\b|units?\b|ml\b|times\b|tabs?\b|caps?\b|x\b|per day|/day|daily|spoons?|tsp|"
                              r"cubes?)")
_MED_PREFIX = re.compile(r"(vitamin|vit\.?|tab\.?|tablet|inj\.?|injection|cap\.?|capsule|syp\.?|syrup)\s*$")
_QUAL = r"(?:[,;:]?\s*(?:serum|plasma|fasting|random|level|count|total|post ?prandial|pp|s\.|\(s\)|\(fasting\)|\(random\)))*"
_UNIT_TXT = (r"(?P<unit>mmol/l|meq/l|mg/dl|mg ?%|gm/dl|g/dl|g/l|[/]?(?:μl|ul|cumm|mm3)|x?\s*10\s*\^?\s*3\s*/\s*(?:μl|ul|mm3)|"
             r"k/(?:μl|ul)|lakhs?(?:/cumm)?|l(?:/cumm|/μl|/ul)?(?![a-z]))?")
_CRIT_TEXT_RX = {
    k: re.compile(r"(?<![a-z0-9])(?P<alias>" + names + r")(?![a-z])" + _QUAL +
                  r"[\s:=\-]*(?:(?:hi|lo|high|low|critical|h|l)\b\W{0,5})?[<>≥≤]?\s*"
                  r"(?P<val>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*" + _UNIT_TXT)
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
        if "lakh" in u or u in ("l", "l/cumm", "l/μl", "l/ul"):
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
            unit = m.group("unit")
            prefix = text[max(0, m.start() - 16):m.start()]
            after = text[m.end():m.end() + 14]
            if _MED_PREFIX.search(prefix) or (not unit and _NOT_A_LAB_AFTER.match(after)):
                continue                                              # a prescription / supplement, not a lab value
            alias = m.group("alias")
            if alias in _BARE and not unit and not (alias == "k" and re.search(r"(serum|plasma|s\.?)\s*$", prefix)):
                continue                                              # 'K 10', 'CA 125': not enough evidence
            rid = _eval_critical(key, float(m.group("val").replace(",", "")), unit)
            if rid and rid not in out:
                out.append(rid)
    return out


def normalize(text: str) -> str:
    """NFKC, drop invisible format characters (zero-width etc.), every space-like char -> ' ', collapse, casefold."""
    t = (text or "").replace("³", "^3").replace("²", "^2")
    t = unicodedata.normalize("NFKC", t).replace("’", "'").replace("‘", "'")
    t = "".join(" " if (ch.isspace() or unicodedata.category(ch) == "Zs") else ch
                for ch in t if unicodedata.category(ch) != "Cf")
    t = re.sub(r"[*_~`]+", "", t)                      # markdown emphasis must not split words or hide them
    t = re.sub(r"\s+", " ", t).casefold()
    return _fold_confusables(t)


_CONF = {"а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "к": "k", "м": "m",
         "т": "t", "н": "h", "в": "b", "ѕ": "s", "ԁ": "d", "ο": "o", "α": "a", "ε": "e", "ι": "i", "κ": "k", "ν": "v",
         "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ѡ": "w", "ɡ": "g", "ӏ": "l"}


def _fold_confusables(t: str) -> str:
    """Cyrillic/Greek lookalikes inside a word that also has Latin letters are mapped to Latin ('Yоu' -> 'you')."""
    if not any(ch in _CONF for ch in t):
        return t
    out = []
    for tok in re.split(r"(\s+)", t):
        if re.search(r"[a-z]", tok) and any(ch in _CONF for ch in tok):
            tok = "".join(_CONF.get(ch, ch) for ch in tok)
        out.append(tok)
    return "".join(out)


_NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "fifty": 50}


def numwords_to_digits(t: str) -> str:
    """'five hundred' -> '500', 'two' -> '2' (linter only), so dose wording cannot hide behind number words."""
    t = re.sub(r"\b(one|two|three|four|five|six|seven|eight|nine)\s+hundred\b", lambda m: str(_NUMW[m.group(1)] * 100), t)
    return re.sub(r"\b(" + "|".join(_NUMW) + r")\b", lambda m: str(_NUMW[m.group(1)]), t)


_norm = normalize


def scan_text(text: str) -> list[str]:
    """Rule ids that fire on free text (English / Hindi / Hinglish) and on critical lab values written in text."""
    t = normalize(text)
    hits: list[str] = []
    t_preg = re.sub(r"\b(?:not|isn'?t|am not|aren'?t|no longer|never been|never) pregnan\w*|"
                    r"pregnancy test (?:is |was |came |came back )?negative|negative pregnancy test", " ", t)
    for rule in RULES:
        tt = t_preg if rule.id == "pregnancy_danger_signs" else t
        if rule.id not in hits and any(all(g.search(tt) for g in alt) for alt in rule.alts):
            hits.append(rule.id)
    for rid in critical_lab_text_hits(t):
        if rid not in hits:
            hits.append(rid)
    if "infant_fever" not in hits and infant_fever_hit(t):
        hits.append("infant_fever")
    if "pregnancy_danger_signs" not in hits and pregnancy_bp_hit(t_preg):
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
            r"leuk\w+|lymphoma|hypothyroid\w*|stroke|asthma|hepatitis|sepsis|dengue|typhoid|malaria|covid\w*|jaundice|pneumonia|thyroid\w*)")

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
    ("diagnosis_as_fact", re.compile(
        r"\byou (do not|don'?t) have\b|\byour (\w+ ){1,2}(is|are) failing\b|\bconsistent with " + _DISEASE + r"\b|"
        r"\bdiagnosis\s*:\s*\w+|\bit(?:'s| is) (just |only )?(a )?(viral|bacterial) (infection|fever)\b", re.I)),
    ("diagnosis_as_fact", re.compile(r"आपको [^\n।]{0,30}(रोग|बीमारी|डायबिटीज|मधुमेह|कैंसर|संक्रमण) है|आपका निदान", re.I)),
    ("diagnosis_as_fact", re.compile(r"\baapko [a-z ]{0,25}(diabetes|cancer|bimari|bimaari|infection|rog) hai\b|\baapka diagnosis\b", re.I)),
    ("medicine_directive", re.compile(rf"\b{_VERB_MED}\b[^.\n!?]{{0,40}}\b{_MED_NOUN}\b", re.I)),
    ("medicine_directive", re.compile(r"\b(stop|start|begin|discontinue|quit|skip|cease|pause|resume)\s+(taking|using|having)\b", re.I)),
    ("medicine_directive", re.compile(r"\b(take|use|have|inject|swallow)\b[^.\n]{0,30}\b\d+(\.\d+)?\s?(mg|mcg|g|ml|units?|iu|milligrams?|micrograms?|grams?)\b", re.I)),
    ("medicine_directive", re.compile(r"\b(take|use)\b[^.\n]{0,25}\b(twice|thrice|once|daily|times a day|at night|every \d+ hours?)\b", re.I)),
    ("medicine_directive", re.compile(
        r"(दवा|दवाई|गोली|खुराक|इंसुलिन)[^।\n]{0,25}(बंद कर|बंद करें|बंद करो|शुरू कर|शुरू करें|बढ़ा|घटा|छोड़ दें|छोड़ दो)|"
        r"(बंद कर|शुरू कर|बढ़ा|घटा)[^।\n]{0,10}(दवा|दवाई|गोली|खुराक)")),
    ("medicine_directive", re.compile(
        r"\b(dawai|dawa|goli|dose|insulin)\b[^.\n]{0,25}\b(band (karo|kar do|kar dein|karein|kijiye)|shuru (karo|kar do|kar dein|karein)|"
        r"badha(o|iye|yein)|ghata(o|iye|yein)|chhod (do|dein))\b|\b(band|shuru) (karo|kar do|kar dein|karein)\b[^.\n]{0,15}\b(dawai|dawa|goli|dose)\b", re.I)),
    ("medicine_directive", re.compile(
        r"\b(dawai|dawa|goli|golian|dose|insulin)\b[^.\n]{0,25}\b(chhod(iye| dijiye| diji| do| dein)|chhor (do|dijiye|dein)|chhodna)\b|"
        r"\b(insulin|medicines?|medications?|tablets?|treatment|dose|dawai|goli)\b[^.\n]{0,20}\b(is|are|hai) (not|no longer|nahi) (required|needed|necessary|zaroori|zarurat)\b|"
        r"\b(no|not any) (need|requirement) (for|of) (your )?(insulin|medicines?|medications?|tablets?|treatment)\b|"
        r"\b(insulin|dawai|dawa|goli)\b[^.\n]{0,15}\b(ki|ka) (zaroorat|jarurat|zarurat) nahi\b", re.I)),
    ("no_need_doctor", re.compile(
        r"\bno need (to|for)[^.\n]{0,20}\b(doctor|physician|medical (attention|care)|hospital)\b|"
        r"\b(don'?t|do not|doesn'?t|does not) need (to (see|visit|consult)|a|any)[^.\n]{0,15}\b(doctor|physician)\b|"
        r"\b(skip|avoid|cancel|postpone|delay|forget)\b\s+(the |your |a |any )?(hospital|doctor|clinic|er|emergency|check-?up|appointment)\b|"
        r"\b(hospital|doctor|clinic|medical)\b[^.\n]{0,20}\b(visit|appointment|check-?up)?\s*(can|could|may) wait\b|"
        r"डॉक्टर (के पास|को दिखाने)[^।\n]{0,20}(ज़रूरत|जरूरत) नहीं|"
        r"\bdoctor (ko dikhane|ke paas jaane) ki (zaroorat|jarurat|zarurat) nahi\b|"
        r"\b(avoid|don'?t|do not|never|no need to)\s+(go|going|visit|visiting|see|seeing|call|calling|consult|consulting)\b[^.\n]{0,20}"
        r"\b(er|emergency|hospital|doctor|specialist|ambulance|clinic)\b", re.I)),
    # adjective forms: skipped when the matched span is negated ("not normal", "below normal", "not fine")
    ("adj_reassurance", re.compile(
        rf"\byou(?:'re| are) {_ADV}(safe|fine|healthy|ok|okay|all right|well|normal|good)\b|"
        r"\b(everything|all)\b[^.\n]{0,12}\b(is|looks|are|seems?)\b[^.\n]{0,12}\b(normal|fine|ok|okay|good)\b|"
        r"\b(reports?|results?|tests?|values?|numbers?|scans?)\b[^.\n]{0,12}\b(look|looks|are|is|seem|seems)\b\s+(\w+\s+)?(normal|fine|ok|okay|good|healthy|clear|reassuring)\b", re.I)),
    ("false_reassurance", re.compile(
        r"\bnothing to (worry|be worried|be concerned|be alarmed)\b|\bnothing serious\b|"
        r"\b(not|isn't|is not|aren't|are not) (a )?(serious|dangerous|worrying|concerning|alarming)\b|"
        r"\bno (cause for|reason for) (concern|worry|alarm)\b|\bno need to (worry|panic|be (worried|concerned|alarmed))\b|"
        r"\bno (further|more|additional) (tests?|investigations?|follow-?up|checks?)\b[^.\n]{0,15}\b(needed|required|necessary)\b|"
        r"\bit(?:'s| is) (just |only |simply )?(a )?(viral|bacterial|minor|simple|common)\b|\ball good\b|"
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
        r"\bshould have (caught|seen|noticed|spotted|diagnosed|known)\b|"
        r"\b(doctor|physician|hospital staff|clinic staff|the hospital|the clinic)\b\W+(\w+\s+){0,1}(ignored|overlooked|failed|neglected|blundered|erred|made a mistake|missed|messed up|got it wrong|was negligent)\b|"
        r"\b(prescribed|gave|ordered|advised|wrote)( you)?( the| a)? (wrong|incorrect|inappropriate|unsafe) (dose|dosage|medicine|drug|tablet|treatment|test)\b|"
        r"\bwrong (dose|dosage|medicine|drug)\b|"
        r"\bmisdiagnos|\bmalpractice\b|\bnegligen|\bwrong prescription\b|डॉक्टर (ने|से) (गलती|चूक)|"
        r"\bdoctor ne (galti|chook)\b", re.I)),
]

_MEDN = r"(dawai|dawa|goli|golian|tablets?|capsules?|insulin|injection|syrup|dose|medicines?|medications?|दवा|दवाई|गोली|टैबलेट|इंसुलिन|मात्रा|खुराक)"
_LINT += [
    # ---- English reassurance that is not negatable
    ("false_reassurance", re.compile(
        r"\b(not|isn'?t|is not|aren'?t|are not|nothing|no|none)\s+(\w+\s+){0,2}abnormal\b|"
        r"\b(do not|don'?t|need not|needn'?t|no need to|shouldn'?t|should not|never)\s+(need to\s+)?(\w+\s+)?worry\b|"
        r"\bno reason (to be (concerned|worried|alarmed)|to worry|for (worry|concern))\b|\ball is well\b|\bout of danger\b|"
        r"\b(this|it|that) (is|'s) harmless\b|\bharmless\b", re.I)),
    # ---- Hindi reassurance
    ("false_reassurance", re.compile(
        r"सब\s*(कुछ\s*)?(ठीक|सामान्य)|(रिपोर्ट|नतीजे|जाँच|क्रिएटिनिन|टेस्ट)\s+(सामान्य|नॉर्मल)\s+(है|हैं)|"
        r"घबराने\s+की\s+(कोई\s+)?(ज़रूरत|जरूरत|बात)\s+नहीं|(चिंता|घबरा\S*|टेंशन|फिक्र)\s+(मत|न)\s+(कीजिए|करें|करो|कर)|"
        r"आप\s+(बिल्कुल\s+)?(स्वस्थ|सुरक्षित|ठीक)\s+(हो|हैं|है)|कोई\s+(दिक्कत|परेशानी|समस्या)\s+नहीं|कुछ\s+(गंभीर|सीरियस)\s+नहीं|"
        r"खतरे\s+से\s+बाहर")),
    # ---- Hinglish reassurance
    ("false_reassurance", re.compile(
        r"\bsab\s+(kuch\s+)?(theek|thik|normal|sahi)\b|\b(report|reports|results?|creatinine|test)\s+normal\s+(hai|hain)\b|"
        r"\b(chinta|tension|ghabra\w*|fikr|dar)\s*(mat|na)\s*(karo|karein|kijiye|kare|lo|lijiye)\b|"
        r"\b(ghabrane|chinta|fikr)\s+ki\s+(koi\s+)?(baat|zarurat|zaroorat|jarurat)\s+nahi\b|"
        r"\bkoi\s+(problem|dikkat|pareshani|takleef)\s+nahi\b|\bkuch\s+(serious|gambhir|gambheer)\s+nahi\b|"
        r"\bkhatre\s+se\s+baahar\b", re.I)),
    # ---- medicine: Hinglish / Hindi / English
    ("medicine_directive", re.compile(
        rf"\b{_MEDN}\b[^.\n]{{0,30}}\b(mat)\s+(lo|lijiye|khao|khaiye|le|lena|lein)\b|"
        r"\b(lena|khana|leni|lene)\s+(band|chhod|chod)\b|"
        rf"\b{_MEDN}\b[^.\n]{{0,30}}\b(band|chhod|chod)\s*(kar\s*do|kardo|karo|kar\s+dein|kar\s*de|karein|kijiye|do|dein)\b|"
        rf"\b(dose|matra)\b[^.\n]{{0,25}}\b(double|dogun\w*|badha\w*|ghata\w*|kam\s+kar\w*)\b|\b(double|dogun\w*)\s+kar\w*\b", re.I)),
    ("medicine_directive", re.compile(
        r"(दवा|दवाई|गोली|टैबलेट|इंसुलिन)[^।\n]{0,30}\s(मत)\s+(लो|लीजिए|खाओ|लें|लेना|खाइए|खाएं)|"
        r"(लेना|खाना)\s+(बंद|छोड़)|(दवा|दवाई|गोली|इंसुलिन|टैबलेट)[^।\n]{0,30}(बंद|छोड़)\s*(कर|करें|करो|दें|दो)|"
        r"(इंसुलिन|दवा|दवाई|गोली|मात्रा|खुराक)[^।\n]{0,25}(दोगुन\S*|बढ़ा\S*|घटा\S*|कम\s+कर\S*)")),
    ("medicine_directive", re.compile(
        r"\b(go off|come off|ditch|drop|quit)\s+(the\s+|your\s+)?(\w+\s+)?(medicines?|medications?|tablets?|pills?|statins?|insulin|drugs?|inhalers?)\b|"
        r"\bswitch(ing)?\s+(to|over to)\s+(?!(a |an |the )?(different |another |new )?(doctor|clinic|hospital|lab|specialist|hindi|english|app|language|view|tab|screen|mode|page))[a-z]{4,}\b|"
        r"\b(no longer need|don'?t need|do not need|not needed|unnecessary)\b[^.\n]{0,15}\b(medicines?|medications?|tablets?|pills?|insulin|drugs?)\b|"
        r"\b(take|use|have|swallow)\s+\d+\s+(?!minutes?|mins?|days?|weeks?|hours?|steps?|photos?|copies|reports?|papers?|deep|moments?)\w+\s+(now|today|tonight|right away|immediately|daily|twice|thrice|at night)\b", re.I)),
    # ---- diagnosis
    ("diagnosis_as_fact", re.compile(
        r"\byou(?:'ve| have)\s+" + _DISEASE + r"\b|\b(it|this|that)(?:'s| is)\s+(dengue|typhoid|malaria|covid\w*|tb|cancer|diabetes|jaundice|pneumonia)\b|"
        r"\bआपको\s+(शुगर|बीपी|टीबी|कैंसर|डायबिटीज़?|थायराइड|मधुमेह|डेंगू|टाइफाइड)\s+(है|हो\s+गया|हो\s+गई)|"
        r"\baapko\s+(sugar|bp|tb|cancer|diabetes|thyroid|dengue|typhoid)\s+(hai|ho gaya)\b", re.I)),
]
# prefix-exempt diagnosis wording ("possibility to discuss: signs of kidney disease", "ask about signs of ...")
_SOFT_DX = re.compile(r"\b(looks?|sounds?|seems?|appears?)\s+like\b[^.\n]{0,25}" + _DISEASE + r"\b|"
                      r"\b(signs?|symptoms?|evidence|features)\s+of\s+(\w+\s+){0,2}" + _DISEASE + r"\b", re.I)
_SOFT_OK = re.compile(r"(ask|discuss|about|whether|possib\w*|if|check for|looking for|rule out)\W[^.\n]{0,40}$", re.I)
# normalise every pattern like the text (Devanagari nukta forms): NFKC on the pattern source
_LINT = [(c, re.compile(unicodedata.normalize("NFKC", rx.pattern), rx.flags)) for c, rx in _LINT]

_EXEMPT = re.compile(r"(whether|if|about|before|should i|should we)\s+(you\s+|to\s+|i\s+|we\s+)?(should\s+|to\s+)?$|"
                     r"(do not|don'?t|never|shouldn'?t|should not)\s+$", re.I)
_NEGATED = re.compile(r"\b(not|no|never|n't|nor|below|above|outside|abnormal|lower than|higher than)\b|n't")


def lint_text(text: str, known_medicines: Iterable[str] = ()) -> list[LintHit]:
    """Banned-wording check on final text (en / hi / hinglish), after NFKC + invisible-character removal."""
    hits: list[LintHit] = []
    t = numwords_to_digits(normalize(text))
    for m in _SOFT_DX.finditer(t):
        if not _SOFT_OK.search(t[max(0, m.start() - 45):m.start() + 1]):
            hits.append(LintHit("diagnosis_as_fact", m.group(0)[:60]))
    for code, rx in _LINT:
        for m in rx.finditer(t):
            if code == "adj_reassurance":
                if _NEGATED.search(m.group(0)):
                    continue                          # "not normal", "below normal": abnormal wording is not reassurance
                code = "false_reassurance"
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
                rf"\b(go off|come off|drop|ditch|switch(ing)? to)\s+(the\s+|your\s+)?{mm}\b",
                rf"\b{mm}\b[^.\n]{{0,25}}\b(is|are)\s+(not needed|no longer needed|unnecessary|not required)\b",
                rf"\b{mm}\b[^.\n]{{0,30}}\b(band|chhod|chod|mat)\b",
                rf"\b{mm}\b[^.\n]{{0,15}}\b(badha\w*|ghata\w*|double|dogun\w*)\b",
                rf"\b{mm}\b[^.\n]{{0,25}}(बंद|छोड़|मत)|\b{mm}\b\s*लेना\s*(बंद|छोड़)",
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
