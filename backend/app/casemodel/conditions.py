"""What doctors usually consider: 2-4 conditions that fit the symptoms AND the records, ranked by fit, each with one
simple line on why it fits and one on what would confirm or rule it out. Decision support, never a diagnosis.

The Interim Doctor decides (it has the whole case and every specialist's findings): its differentials are used when they
pass the checks below. Without it (offline, or the model is unavailable) a code baseline names a condition only when
TWO OR MORE separate signals of the case fit it, never one keyword. No rare or frightening condition is named unless a
record already names it, a neurological condition or brain imaging is named only with a red-flag sign, and there are at
most four. Red-flag symptoms are shown first by the report."""

import re
from datetime import date
from typing import Any

from app.casemodel import glossary, quality, registries
from app.casemodel.cards import from_say, tx
from app.casemodel.entities import CaseModel, Symptom
from app.casemodel.symptoms import aligned_days, duration_say

MAX_CONDITIONS = 3
# Named only when a record already names them.
FRIGHTENING = re.compile(
    r"cancer|carcinoma|tumou?r|malignan|leuka?emia|lymphoma|stroke|heart attack|myocardial|heart failure|"
    r"meningitis|sepsis|tuberculosis|\btb\b|\bhiv\b|aids|dementia|parkinson|multiple sclerosis|aneurysm|embolism|"
    r"encephalitis|brain|neuro|epilep|seizure",
    re.I,
)
DISCLAIMER = tx(
    "These are possibilities to discuss with your doctor, not a diagnosis.",
    "ये ऐसी संभावनाएँ हैं जिन पर अपने डॉक्टर से बात करें, निदान नहीं।",
    "Yeh aisi sambhavnaayein hain jin par apne doctor se baat karein, diagnosis nahin.",
)


def _name(key: str) -> dict[str, Any]:
    return from_say(glossary.say(glossary.explanations()["conditions"][key]["name"]))


def _short(key: str) -> dict[str, Any]:
    return from_say(glossary.say(glossary.explanations()["conditions"][key]["short"]))


def _confirm(key: str) -> dict[str, Any]:
    return from_say(glossary.say(glossary.explanations()["conditions"][key]["confirm"]))


def _sym(case: CaseModel, key: str) -> Symptom | None:
    return next((s for s in case.symptoms if s.key == key), None)


def _join(parts: list[str], word: str) -> str:
    """Fragments of a "why" line: the last one joins with the word, unless it is an aside ("with ...", "which ...")."""
    if len(parts) == 1:
        return parts[0]
    glue = ", " if parts[-1].startswith(("with ", "which ")) else word
    return ", ".join(parts[:-1]) + glue + parts[-1]


def _days_phrase(n: int) -> str:
    return duration_say(n)[0].replace("about ", "")


def _nm(s: Symptom) -> str:
    spec = glossary.explanations()["symptoms"].get(s.key) if s.key else None
    return str(spec["name"]["en"]).lower() if spec else s.name.lower()


def _obs(case: CaseModel, key: str) -> Any:
    return next((o for o in case.observations if glossary.match("tests", o.name) == key), None)


def baseline(case: CaseModel, today: date) -> list[dict[str, Any]]:
    """Conditions that two or more separate signals of this case fit, best fit first."""
    out: list[dict[str, Any]] = []
    fever, cough, cold = _sym(case, "fever"), _sym(case, "cough"), _sym(case, "cold")
    nose, head, face = _sym(case, "blocked_nose"), _sym(case, "headache"), _sym(case, "facial_pressure")
    sore = _sym(case, "sore_throat")
    days = aligned_days(case, today)  # one timeline: the same number everywhere
    fever_d = days.get(fever.id) if fever else None
    cough_d = days.get(cough.id) if cough else None
    if cough and cough.duration_days and not cough_d:
        cough_d = cough.duration_days
    crp = _obs(case, "crp")
    crp_high = crp is not None and crp.status == "high"

    def add(key: str, signals: list[Any]) -> None:
        if len(signals) < 2:
            return
        why_en = _join([s[0] for s in signals[:3]], " and ")
        why_hi = _join([s[1] for s in signals[:3]], " और ")
        why_hing = _join([s[2] for s in signals[:3]], " aur ")
        out.append(
            {
                "key": key,
                "name": _name(key),
                "short": _short(key),
                "why": tx(f"Because {why_en}.", f"क्योंकि {why_hi}।", f"Kyunki {why_hing}."),
                "confirm": _confirm(key),
                "fit": len(signals),
                "_ev": list(dict.fromkeys(e for s in signals for e in _ids(s))),
            }
        )

    def sig(en: str, hi: str, hing: str, *ents: Any) -> tuple[str, str, str, list[str]]:
        return (en, hi, hing, [e.id for e in ents if e is not None])

    # a lasting viral-type illness: fever with a cold-type symptom, lasting a week or more
    cold_like = [x for x in (cough, cold, nose, sore) if x]
    if fever and cold_like and (fever_d or 0) >= 7:
        s = [
            sig(
                f"the fever has lasted about {_days_phrase(fever_d or 7)}",
                f"बुखार लगभग {_days_phrase(fever_d or 7)} से है",
                f"bukhar lagbhag {_days_phrase(fever_d or 7)} se hai",
                fever,
            ),
            sig(
                f"{_nm(cold_like[0])} is also there",
                "साथ में सर्दी-खाँसी जैसे लक्षण भी हैं",
                "saath mein sardi-khansi jaise lakshan bhi hain",
                *cold_like[:1],
            ),
        ]
        if crp_high:
            s.append(sig("CRP is raised", "सीआरपी बढ़ा हुआ है", "CRP badha hua hai", crp))
        add("viral_infection", s)
    # a sinus infection: two or more of blocked nose, headache, pressure in the face (with a cold or fever)
    nasal = [x for x in (nose, head, face, cold) if x]
    if len(nasal) >= 2 and (fever or nose or cold):
        names = _join([_nm(x) for x in nasal[:3]], " and ")
        add(
            "sinus_infection",
            [
                sig(
                    f"there is {names}",
                    "नाक बंद/सिरदर्द/चेहरे में दबाव जैसे लक्षण हैं",
                    f"{names} jaise lakshan hain",
                    *nasal[:3],
                ),
                sig(
                    "which often go together in sinus problems",
                    "बंद नाक और सिरदर्द अक्सर साइनस की समस्या में साथ आते हैं",
                    "band naak aur sirdard aksar sinus ki samasya mein saath aate hain",
                    *nasal[:2],
                ),
            ],
        )
    # a chest infection: a cough of two weeks or more, or a cough with trouble breathing / a raised CRP and fever
    breath, cpain = _sym(case, "breathless"), _sym(case, "chest_pain")
    chest_sigs = []
    if cough and (cough_d or 0) >= 14:
        chest_sigs.append(
            sig(
                f"the cough has lasted about {_days_phrase(cough_d or 14)}",
                f"खाँसी लगभग {_days_phrase(cough_d or 14)} से है",
                f"khansi lagbhag {_days_phrase(cough_d or 14)} se hai",
                cough,
            )
        )
    if cough and (breath or cpain):
        chest_sigs.append(
            sig(
                "the cough comes with chest symptoms",
                "खाँसी के साथ छाती के लक्षण हैं",
                "khansi ke saath seene ke lakshan hain",
                cough,
                breath,
                cpain,
            )
        )
    if cough and fever and crp_high:
        chest_sigs.append(
            sig(
                "with fever and a raised CRP",
                "खाँसी के साथ बुखार और बढ़ा हुआ सीआरपी है",
                "khansi ke saath bukhar aur badha hua CRP hai",
                fever,
                crp,
            )
        )
    wrote_chest = next(
        (
            c
            for c in case.conditions
            if re.search(r"chest infection|pneumonia|bronchitis|lower respiratory", c.name, re.I)
        ),
        None,
    )
    if wrote_chest is not None and cough:
        chest_sigs.append(
            sig(
                "your doctor wrote a chest infection",
                "आपके डॉक्टर ने छाती का संक्रमण लिखा है",
                "aapke doctor ne seene ka infection likha hai",
                wrote_chest,
            )
        )
    add("chest_infection", chest_sigs[:3])
    # an infection of the nose and throat
    if sore and (fever or cold or cough):
        add(
            "throat_infection",
            [
                sig("the throat is sore", "गले में खराश है", "gale mein kharash hai", sore),
                sig(
                    "there is also a cold, cough or fever",
                    "साथ में सर्दी, खाँसी या बुखार है",
                    "saath mein sardi, khansi ya bukhar hai",
                    fever or cold or cough,
                ),
            ],
        )
    # an allergy: sneezing / runny nose / itching with no fever
    itch, rash = _sym(case, "itching"), _sym(case, "rash")
    allergic = [x for x in (cold, itch, rash) if x]
    if len(allergic) >= 2 and not fever:
        add(
            "allergy",
            [
                sig(
                    "there is a runny nose, itching or a rash",
                    "बहती नाक, खुजली या दाने हैं",
                    "behti naak, khujli ya daane hain",
                    *allergic[:2],
                ),
                sig("there is no fever", "बुखार नहीं है", "bukhar nahin hai", None),
            ],
        )
    # a stomach and gut infection
    gut = [
        x
        for x in (
            _sym(case, "vomiting"),
            _sym(case, "diarrhoea"),
            _sym(case, "stomach_pain"),
            _sym(case, "nausea"),
        )
        if x
    ]
    if len(gut) >= 2:
        add(
            "stomach_infection",
            [
                sig("there are stomach symptoms", "पेट के लक्षण हैं", "pet ke lakshan hain", *gut[:3]),
                sig(
                    "more than one of them is there together",
                    "एक से ज़्यादा साथ में हैं",
                    "ek se zyada saath mein hain",
                    *gut[:2],
                ),
            ],
        )
    # a urine infection
    burn = _sym(case, "burning_urine")
    if burn and (fever or _sym(case, "frequent_urine") or _sym(case, "back_pain")):
        add(
            "urine_infection",
            [
                sig("burning when passing urine", "पेशाब में जलन है", "peshab mein jalan hai", burn),
                sig(
                    "there is also fever, back pain or passing urine often",
                    "साथ में बुखार, पीठ दर्द या बार-बार पेशाब",
                    "saath mein bukhar, peeth dard ya baar-baar peshab",
                    fever or _sym(case, "frequent_urine") or _sym(case, "back_pain"),
                ),
            ],
        )
    # low blood
    hb = _obs(case, "hemoglobin")
    if hb is not None and hb.status == "low" and _sym(case, "weakness"):
        add(
            "low_haemoglobin",
            [
                sig(
                    "the haemoglobin is below the lab's range",
                    "हीमोग्लोबिन लैब की सीमा से कम है",
                    "haemoglobin lab ki seema se kam hai",
                    hb,
                ),
                sig(
                    "there is weakness or tiredness",
                    "आपको कमज़ोरी या थकान है",
                    "aapko kamzori ya thakan hai",
                    _sym(case, "weakness"),
                ),
            ],
        )
    # blood sugar above the target (needs the record to show diabetes care: a diabetes medicine or condition)
    a1c, glu = _obs(case, "hba1c"), _obs(case, "glucose")
    sugar = (
        a1c
        if (a1c is not None and a1c.status == "high")
        else (glu if (glu is not None and glu.status == "high") else None)
    )
    cares: list[Any] = [
        m for m in case.medications if glossary.match("medicines", m.name) in ("metformin", "glimepiride")
    ] or [c for c in case.conditions if re.search(r"diabet", c.name, re.I)]
    if sugar is not None and cares:
        add(
            "diabetes_control",
            [
                sig(
                    "the sugar test is above the lab's target",
                    "शर्करा की जाँच लक्ष्य से ऊपर है",
                    "sugar ki jaanch target se upar hai",
                    sugar,
                ),
                sig(
                    "your records show diabetes treatment",
                    "आपका डायबिटीज़ का इलाज चल रहा है",
                    "aapka diabetes ka ilaaj chal raha hai",
                    cares[0],
                ),
            ],
        )
    # a healing broken bone / a joint injury
    injury = next((e for e in case.events if e.event_type == "injury"), None)
    fracture = next(
        (c for c in case.conditions if re.search(r"fractur|break|broken|crack", c.name, re.I)), None
    )
    xray = next((i for i in case.imaging), None)
    pain = [
        x
        for x in (
            _sym(case, "pain_injury"),
            _sym(case, "swelling"),
            _sym(case, "stiffness"),
            _sym(case, "joint_pain"),
        )
        if x
    ]
    if fracture is not None and (injury or xray or pain):
        add(
            "finger_fracture",
            [
                sig(
                    "a fracture is written in your records",
                    "आपके रिकॉर्ड में फ्रैक्चर लिखा है",
                    "aapke record mein fracture likha hai",
                    fracture,
                ),
                sig(
                    "there was an injury and an X-ray",
                    "चोट के बाद, एक्स-रे के साथ",
                    "chot ke baad, X-ray ke saath",
                    injury or xray,
                ),
            ],
        )
    elif injury is not None and len(pain) >= 1 and fracture is None:
        add(
            "soft_tissue_injury",
            [
                sig("there was an injury", "चोट लगी थी", "chot lagi thi", injury),
                sig(
                    "there is pain, swelling or stiffness",
                    "दर्द, सूजन या अकड़न के साथ",
                    "dard, sujan ya akdan ke saath",
                    *pain[:2],
                ),
            ],
        )
    out.sort(key=lambda c: -c["fit"])
    return out


def _ids(s: tuple[str, str, str, list[str]]) -> list[str]:
    return s[3] if len(s) > 3 else []


def _supported(text: str, case: CaseModel) -> bool:
    """A condition the Interim Doctor named must share words with what this case actually has."""
    have = quality.stems(
        " ".join(
            [
                *(s.name for s in case.symptoms),
                *(c.name for c in case.conditions),
                *(o.name for o in case.observations),
                *(m.name for m in case.medications),
                *(e.label for e in case.events),
            ]
        )
    )
    return bool(quality.stems(text) & have)


RULE_OUT = re.compile(r"\b(?:needs? to be|must be|should be) ruled out\b|\brule[sd]? out\b", re.I)


def from_interim(
    interim: list[dict[str, Any]], case: CaseModel, red_flags: bool, urgent: bool = False
) -> list[dict[str, Any]]:
    """The Interim Doctor's possible conditions, kept only when the whole case supports them.

    A serious ("frightening") condition is kept without a record naming it only under the must-not-miss rule: the case
    shows an emergency warning sign (`urgent`) and the item is worded as something a doctor must rule out."""
    record_text = " ".join(e.quote or "" for e in case.entities()).lower()
    out: list[dict[str, Any]] = []
    for c in interim:
        name = str(c.get("name", "")).strip()[:80]
        why = str(c.get("why", "")).strip()[:240]
        confirm = str(c.get("confirm", "")).strip()[:240]
        if not name or not why:
            continue
        must_not_miss = urgent and bool(RULE_OUT.search(name))
        if (
            FRIGHTENING.search(name)
            and not must_not_miss
            and not re.search(re.escape(name.lower().split()[0]), record_text)
        ):
            continue  # a rare or frightening condition needs a record that names it
        if quality.NEURO.search(name + " " + confirm) and not (red_flags or must_not_miss):
            continue
        if not _supported(f"{name} {why}", case):
            continue
        out.append(
            {
                "key": re.sub(r"\W+", "_", name.lower())[:30],
                "name": tx(name),
                "why": tx(
                    why
                    if why.lower().startswith(("because", "as "))
                    else "Because " + why[0].lower() + why[1:]
                ),
                "confirm": tx(confirm) if confirm else None,
                "fit": 10 - len(out),
                "_ev": [s.id for s in case.symptoms[:2]],
            }
        )
    return out


MAX_MUST_NOT_MISS = 2  # a third slot is always left for the likely explanation


def _case_words(case: CaseModel) -> str:
    """The person's own words and every document quote: what a must-not-miss rule is matched against."""
    parts = [*case.patient_concerns, *(s.name for s in case.symptoms)]
    parts += [e.quote or "" for e in case.entities()]
    return " ".join(p for p in parts if p)


def must_not_miss(case: CaseModel) -> list[dict[str, Any]]:
    """The reviewed must-not-miss conditions this case's warning signs and critical results point to (most dangerous
    first, no repeats, at most MAX_MUST_NOT_MISS). Each is worded as something a doctor must rule out, never a diagnosis.
    The caller decides whether the case is urgent enough to show them."""
    reg = registries.must_not_miss()
    text = _case_words(case)
    found: list[tuple[dict[str, Any], list[str]]] = []
    # the more specific rule (more signs that must all be present) first: "sickle cell + chest pain" before "chest pain"
    for rule in sorted(reg["rules"].values(), key=lambda r: -len(r["all"])):
        hits = [m.group(0) for rx in rule["all"] if (m := rx.search(text))]
        if len(hits) == len(rule["all"]) and not any(rx.search(text) for rx in rule["none"]):
            found += [
                (c, hits)
                for c in rule["conditions"]
                if all(rx.search(text) for rx in c.get("requires_rx") or [])
            ]
    for o in case.observations:
        if not o.critical or o.status not in ("high", "low"):
            continue
        for lab in reg["labs"]:
            c = lab.get(o.status)
            if c and lab["match"].search(o.name):
                found.insert(0, (c, [f"a {o.status} {o.name} result ({o.value})"]))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for c, hits in found:
        if c["medical"].lower() in seen:
            continue
        seen.add(c["medical"].lower())
        why = "Because the record mentions " + _join([h.strip() for h in dict.fromkeys(hits)], " and ")
        out.append(
            {
                "key": "mnm_" + re.sub(r"\W+", "_", c["medical"].lower())[:26],
                "name": tx(
                    f"{c['name'][0].upper()}{c['name'][1:]} ({c['medical']}) needs to be ruled out urgently",
                    hi=f"{c['hi']['name']} ({c['medical']}) की तुरंत जाँच ज़रूरी है ताकि इसे रद्द किया जा सके",  # reviewed: false
                ),
                "why": tx(why),
                "confirm": tx(
                    f"A doctor may want {c['check']}.",
                    hi=f"डॉक्टर शायद {c['hi']['check']} करवाना चाहें।",  # reviewed: false
                ),
                "fit": 20 - len(out),
                "must_not_miss": True,
                "_ev": [s.id for s in case.symptoms[:2]],
            }
        )
        if len(out) == MAX_MUST_NOT_MISS:
            break
    return out


def possible_conditions(
    case: CaseModel,
    today: date,
    interim: list[dict[str, Any]] | None,
    red_flags_neuro: bool,
    urgent: bool = False,
) -> list[dict[str, Any]]:
    """Up to four, best fit first: the Interim Doctor's when it gave any that pass, else the code baseline."""
    chosen = from_interim(interim, case, red_flags_neuro, urgent) if interim else []
    if not chosen:
        chosen = baseline(case, today)
    if not urgent:
        return chosen[:MAX_CONDITIONS]
    # the must-not-miss rule: with an emergency warning sign, the reviewed dangerous possibilities come first, then the
    # best-fitting other possibilities (one at least, so the likely explanation is never pushed out)
    first = must_not_miss(case)
    words = " ".join(str((c.get("name") or {}).get("en", "")) for c in first).lower()
    rest = [
        c
        for c in chosen
        if not (RULE_OUT.search(str((c.get("name") or {}).get("en", ""))) and _overlaps(c, words))
    ]
    return [*first, *rest][: max(MAX_CONDITIONS, len(first) + 1)]


def _overlaps(c: dict[str, Any], words: str) -> bool:
    """An Interim Doctor rule-out item that names a condition already in the reviewed list (any shared long word)."""
    name = str((c.get("name") or {}).get("en", "")).lower()
    return any(w in words for w in re.findall(r"[a-z]{6,}", name) if w not in {"needs", "urgently", "ruled"})
