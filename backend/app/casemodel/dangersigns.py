"""Danger-sign COMBINATIONS that no single finding shows, checked in plain code. Each one turns the urgent banner on,
leads the summary and becomes the first question. Status: draft until a doctor approves (like registry/red_flags.yaml).

Pregnancy: high blood pressure (140/90 or more) in pregnancy together with a severe headache, blurred vision, protein
in the urine, swelling of the face or hands, or upper-belly pain, or blood pressure of 160/110 or more on its own. These
are the warning signs maternity services ask to be seen for the same day. The wording never names a diagnosis: it says
what was found together and that it needs a check today."""

import re
from dataclasses import dataclass, field

from app.casemodel.entities import CaseModel

_PREGNANT = re.compile(
    r"\bpregnan\w*|\bantenatal\b|\bante-natal\b|\bgestation\w*|\b\d{1,2}\s*(?:weeks?|wks?)\s*(?:pregnant|gestation|pog)\b",
    re.I,
)
_BP = re.compile(r"\b(?:blood pressure|b\.?p\.?)\s*(?:was|of|:|-|=)?\s*(\d{2,3})\s*/\s*(\d{2,3})", re.I)
_HEADACHE = re.compile(
    r"\b(?:severe|bad|worst|intense|persistent)\b[^.\n]{0,20}\bheadache|\bheadache\b", re.I
)
_VISION = re.compile(r"\bblurr\w* vision|\bvisual disturbance|\bseeing (?:spots|flashes)", re.I)
_SWELLING = re.compile(
    r"\bswelling of (?:the )?(?:face|hands)|\b(?:facial|face|hand) swelling|\bpuffy face", re.I
)
_UPPER_BELLY = re.compile(r"\b(?:upper (?:belly|abdominal)|epigastric) pain", re.I)


@dataclass
class Danger:
    key: str
    bullet: str  # at most 18 words: leads the summary
    bullet_hi: str
    alert: str  # the longer explanation
    question: str
    evidence: list[str] = field(default_factory=list)
    urgent_text: dict[str, str] = field(default_factory=dict)


def _bp(case: CaseModel, text: str) -> tuple[int, int] | None:
    best: tuple[int, int] | None = None
    for m in _BP.finditer(text):
        s, d = int(m.group(1)), int(m.group(2))
        if 60 <= s <= 260 and 30 <= d <= 160 and (best is None or (s, d) > best):
            best = (s, d)
    sys_obs = [o.value_num for o in case.observations if o.value_num and re.search(r"systolic", o.name, re.I)]
    dia_obs = [
        o.value_num for o in case.observations if o.value_num and re.search(r"diastolic", o.name, re.I)
    ]
    if sys_obs or dia_obs:
        cand = (int(max(sys_obs, default=0)), int(max(dia_obs, default=0)))
        best = cand if best is None or cand > best else best
    return best


def pregnancy_danger(case: CaseModel, source_text: str) -> Danger | None:
    text = " ".join([source_text, *(s.name for s in case.symptoms), *(c.name for c in case.conditions)])
    if not _PREGNANT.search(text):
        return None
    bp = _bp(case, text)
    if bp is None:
        return None
    s, d = bp
    high = s >= 140 or d >= 90
    severe = s >= 160 or d >= 110
    if not high:
        return None
    signs: list[str] = []
    ev: list[str] = []
    head = next((x for x in case.symptoms if _HEADACHE.search(x.name)), None)
    if head is not None:
        signs.append("a severe headache" if re.search(r"severe|bad|worst", head.name, re.I) else "a headache")
        ev.append(head.id)
    if _VISION.search(text):
        signs.append("blurred vision")
    protein = next(
        (
            o
            for o in case.observations
            if re.search(r"protein|albumin", o.name, re.I)
            and re.search(r"urine", o.name, re.I)
            and o.status == "high"
        ),
        None,
    )
    if protein is not None:
        signs.append("protein in the urine")
        ev.append(protein.id)
    if _SWELLING.search(text):
        signs.append("swelling of the face or hands")
    if _UPPER_BELLY.search(text):
        signs.append("upper-belly pain")
    if not signs and not severe:
        return None
    docs = [x.id for x in case.documents if x.doc_type in ("note", "discharge")][:1]
    ev = [*ev, *docs] or [x.id for x in case.documents[:1]]
    bp_txt = f"{s}/{d}"
    together = ", ".join(signs[:-1]) + (" and " if len(signs) > 1 else "") + signs[-1] if signs else ""
    bullet = (
        f"In pregnancy, blood pressure {bp_txt} with {signs[0]} needs a check today."
        if signs
        else f"In pregnancy, blood pressure {bp_txt} needs a check today."
    )
    alert = (
        f"Your records show blood pressure of {bp_txt} in pregnancy"
        + (f", together with {together}" if together else "")
        + ". These signs together need to be checked by a maternity doctor or hospital today, not at the next routine "
        "visit."
    )
    bullet_hi = f"गर्भावस्था में ब्लड प्रेशर {bp_txt}" + (" के साथ और लक्षण" if signs else "") + ": आज ही जाँच ज़रूरी है।"
    question = (
        f"With blood pressure {bp_txt} in pregnancy"
        + (f" and {signs[0]}" if signs else "")
        + ", should I be seen today?"
    )
    urgent_en = (
        "These pregnancy warning signs need a check today: go to your maternity hospital or doctor now. "
        "Call 112 for a fit, very blurred vision, severe belly pain or bleeding."
    )
    urgent = {
        "en": urgent_en,
        "simple": urgent_en,
        "hi": "गर्भावस्था के ये चेतावनी संकेत आज ही जाँच माँगते हैं: अभी अपने प्रसूति अस्पताल या डॉक्टर के पास जाएँ। दौरा, बहुत धुंधला दिखना, पेट में तेज़ दर्द या खून आने पर 112 पर कॉल करें।",
        "hinglish": "Pregnancy ke ye warning signs aaj hi check karwane hain: abhi apne maternity hospital ya doctor ke paas jaayein. Daura, bahut dhundhla dikhna, pet mein tez dard ya khoon aane par 112 par call karein.",
    }
    return Danger("DANGER_PREGNANCY", bullet, bullet_hi, alert, question, ev, urgent)


def find(case: CaseModel, source_text: str) -> list[Danger]:
    return [d for d in (pregnancy_danger(case, source_text),) if d is not None]
