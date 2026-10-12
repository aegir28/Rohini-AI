"""The fixed per-modality image checklist. Every item may be answered "cannot determine".

The vision stage returns observations (what the image appears to show). This module files them under the checklist
items, by keyword, so a reader sees each item answered or honestly open, and so a disagreement with the written report
can be found by code. It adds no reading of its own: an item with no matching observation stays "cannot determine"."""

import re

from app.casemodel.entities import ChecklistItem

CANNOT = "cannot determine"

# item -> keywords that file an observation under it
BONE_XRAY: list[tuple[str, str]] = [
    ("Adequacy: views and side marker", r"\bviews?\b|side marker|marker|projection|exposure|adequate"),
    (
        "Which bone, segment and side",
        r"\b(finger|phalan\w*|hand|wrist|forearm|elbow|femur|tibia|fibula|humerus|bone)\b",
    ),
    ("Fracture pattern", r"fractur|break|broken|interrupt|fragment|comminut|cortex|cortical|lucent line"),
    ("Displacement or angulation", r"displac|angul|offset|malalign|step"),
    ("Joint involvement", r"joint|articular|intra-?articular|dislocat"),
    ("Healing signs (callus)", r"callus|healing|union|remodel"),
    ("Rest of the image", r"soft[- ]tissue|swelling|outline|other bones|adjacent"),
    ("What an X-ray cannot show", r"rotation|ligament|tendon|cannot be (?:judged|assessed)"),
]
CHEST_XRAY: list[tuple[str, str]] = [
    ("Adequacy", r"adequate|rotation|inspiration|projection|exposure"),
    ("Airway", r"trachea|airway|bronch"),
    ("Lungs by zone", r"lung|zone|opacity|consolidat|effusion|nodule|lucen"),
    ("Heart size", r"heart|cardiac|cardiomegal"),
    ("Mediastinum", r"mediastin|hilum|hilar"),
    ("Pleura", r"pleura|pneumothorax|costophrenic"),
    ("Bones", r"rib|clavicle|scapula|spine|bone"),
    ("Lines and tubes", r"line|tube|catheter|pacemaker|device"),
]
CROSS_SECTIONAL: list[tuple[str, str]] = [
    ("Region", r"region|brain|abdomen|chest|pelvi|spine|head|neck"),
    ("Marked abnormality", r"abnormal|lesion|mass|hyper|hypo|enhanc|marked|arrow|circle"),
    ("Compared with the report impression", r"impression|report"),
    ("Measurements", r"measur|\bmm\b|\bcm\b"),
]
ECG: list[tuple[str, str]] = [
    ("Rate", r"\brate\b|bpm|beats"),
    ("Rhythm", r"rhythm|sinus|fibrillation|flutter|regular|irregular"),
    ("Intervals", r"\bPR\b|\bQRS\b|\bQT|interval"),
    ("Axis", r"\baxis\b"),
    ("ST changes", r"\bST\b|elevation|depression|t[- ]wave"),
    ("Compared with the machine text", r"machine|printed|interpretation"),
]
SKIN_WOUND: list[tuple[str, str]] = [
    ("Site", r"\b(site|finger|hand|arm|leg|knee|elbow|shoulder|hip|thigh|foot|face|back|abdomen)\b"),
    ("Size cues", r"\bsize|small|large|scale|ruler|cm\b|mm\b"),
    ("Colour", r"red|pink|purple|yellow|dark|pale|colou?r|brown|black"),
    ("Edges", r"edge|border|margin|irregular"),
    ("Discharge", r"discharge|pus|ooz|fluid|crust|scab"),
    ("Spreading redness", r"spreading|streak|erythema|redness"),
    ("Healing", r"healing|granulat|closed|epitheli|scar"),
]

_BY_TYPE = {
    "xray": BONE_XRAY,
    "ct": CROSS_SECTIONAL,
    "mri": CROSS_SECTIONAL,
    "ultrasound": CROSS_SECTIONAL,
    "ecg": ECG,
    "wound": SKIN_WOUND,
    "skin": SKIN_WOUND,
}


def checklist_for(image_type: str, body_text: str = "") -> list[tuple[str, str]]:
    if image_type == "xray" and re.search(r"\b(chest|lung|thorax|cardiac|rib)\b", body_text, re.I):
        return CHEST_XRAY
    return _BY_TYPE.get(image_type, [])


def fill(
    image_type: str,
    observations: list[tuple[str, float]],
    report_text: str = "",
    view: str | None = None,
) -> list[ChecklistItem]:
    """File each observation under the first checklist item whose keywords it matches. An item that nothing matches
    stays "cannot determine". `agrees_with_report` is set only when the written report speaks to the same item."""
    items = checklist_for(image_type, " ".join(t for t, _ in observations))
    out: list[ChecklistItem] = []
    for name, pattern in items:
        hits = [(t, c) for t, c in observations if re.search(pattern, t, re.I)]
        if not hits:
            out.append(ChecklistItem(item=name, view=view))
            continue
        text, confidence = max(hits, key=lambda h: h[1])
        agrees: bool | None = None
        if report_text:
            report_hit = re.search(pattern, report_text, re.I)
            if report_hit:
                agrees = _agrees(text, report_text, pattern)
        out.append(
            ChecklistItem(
                item=name,
                answer=text,
                view=view,
                agrees_with_report=agrees,
                confidence=min(max(confidence, 0.0), 1.0),
            )
        )
    return out


_NEGATION = re.compile(r"\b(no|not|without|absent|negative for|free of)\b", re.I)


def _agrees(observed: str, report: str, pattern: str) -> bool | None:
    """Do the image observation and the report sentence(s) on the same item point the same way (present / absent)?"""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n", report) if re.search(pattern, s, re.I)]
    if not sentences:
        return None
    observed_negated = bool(_NEGATION.search(observed))
    verdicts = [bool(_NEGATION.search(s)) == observed_negated for s in sentences]
    return all(verdicts)
