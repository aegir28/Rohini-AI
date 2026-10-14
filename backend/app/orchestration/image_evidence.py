"""Medical images as first-class evidence.

An uploaded photo or scan is read ONCE by the existing Gemini model (the only provider) into a structured,
observation-first record, `ImageEvidence`. Everything after that reuses the pipeline that documents already use:

    image  ->  ImageAnalysisOutput (model)  ->  deterministic validation  ->  ImageEvidence (artifact)
           ->  a one-page "observation text" (so each observation can be quoted and verified like any record)
           ->  verified facts (category `imaging_finding`)  ->  case context  ->  ALL 51 specialists
           ->  cross-review -> synthesis -> report.v2

What this module guarantees, and where it does not trust the model:

* Observation first. An observation says what is visible and how sure the reading is. A sentence that states a
  diagnosis ("this is cellulitis", "confirms pneumonia"), gives a measurement the photo cannot establish, claims
  certainty, tells the person what to do about a medicine, or is not phrased as an appearance is dropped, and
  the drop is counted by a fixed code (never kept as text).
* Quality first. If the model rates the image `insufficient`, no observation is kept at all: the record says the
  quality is insufficient for reliable assessment, and nothing else.
* An image type the model is unsure of becomes `unknown`; the type is never guessed.
* A failure (the model could not be reached, refused, or returned something invalid) is recorded as a failed
  `ImageEvidence` with a fixed reason code. It never stops the rest of the analysis.
* No image bytes, no description and no model text are ever logged here. Only ids, counts and codes leave.

The words the model returns are never published directly: every observation is checked here, quoted from the
observation page by the existing provenance rule, and shown with its source and its limits.
"""

import logging
import re
from collections.abc import Sequence
from typing import Annotated, Any, Literal

from pydantic import Field

from app.ai.gateway import AIGateway, GatewayRequest, PromptSegment
from app.ai.types import CallContext, GatewayError, ImagePart
from app.casemodel import imagequality
from app.docintel.contracts import ExtractedFact
from app.orchestration.contracts import ModelOutput
from app.orchestration.promptstore import load
from app.safety.output_lint import lint_text
from app.schemas.common import Id, NonEmpty, WireModel

logger = logging.getLogger("advisorai.orchestration")

SCHEMA_VERSION = "image_evidence.v1"
ARTIFACT_KIND = "image_evidence"
IMAGE_MIMES = ("image/jpeg", "image/png", "image/webp", "image/heic", "image/heif")
MAX_OBSERVATIONS = 8
MAX_LINE_CHARS = 280  # an observation line is quoted as a whole, and a quote is limited to 300 characters
MAX_LIMITATIONS = 6
MAX_TRANSCRIPT_CHARS = 6000

ImageType = Literal[
    "wound",
    "skin",
    "xray",
    "ct",
    "mri",
    "ultrasound",
    "dental_oral",
    "eye",
    "pathology_image",
    "report_photo",
    "prescription_photo",
    "other_medical",
    "unknown",
]
Quality = Literal["adequate", "limited", "insufficient"]
Level = Literal["high", "moderate", "low"]

TYPE_LABEL: dict[str, str] = {
    "wound": "wound photograph",
    "skin": "skin photograph",
    "xray": "X-ray image",
    "ct": "CT scan image",
    "mri": "MRI scan image",
    "ultrasound": "ultrasound image",
    "dental_oral": "dental or mouth photograph",
    "eye": "eye photograph",
    "pathology_image": "pathology image",
    "report_photo": "photograph of a report",
    "prescription_photo": "photograph of a prescription",
    "other_medical": "medical image",
    "unknown": "image of unknown type",
}


# ═══ What the model is asked for ═══════════════════════════════════════════════════════════════════
class ImageQualityOut(ModelOutput):
    rating: Quality
    limitations: Annotated[list[str], Field(max_length=12)]


class ImageObservationOut(ModelOutput):
    text: NonEmpty
    confidence: Level


class ImageMarksOut(ModelOutput):
    """What is printed on the image itself. Never a name: only that one is there, and its first letters."""

    name_present: bool = False
    name_initials: str | None = None
    date_text: str | None = None
    side_marker: Literal["right", "left", "none", "unclear"] = "unclear"
    views_visible: Annotated[int, Field(ge=1, le=8)] | None = None


class ReadOut(ModelOutput):
    """One thing read from a handwritten or printed document, with how sure the reading is (0 to 1)."""

    text: Annotated[str, Field(max_length=160)]
    confidence: Annotated[float, Field(ge=0, le=1)]


class MedicineOut(ModelOutput):
    name: ReadOut
    strength: ReadOut | None = None  # "650 mg"
    frequency: ReadOut | None = None  # "1-0-1", "twice daily"
    days: ReadOut | None = None  # "5 days"


class VitalOut(ModelOutput):
    name: ReadOut  # "Temperature", "BP", "Pulse"
    value: ReadOut  # "101.2 F", "120/80 mmHg"


class PrescriptionOut(ModelOutput):
    """What a prescription says. A part that cannot be read is left out or given a low confidence: never guessed."""

    patient_name: ReadOut | None = None
    date_text: ReadOut | None = None
    diagnosis: list[ReadOut] = Field(default_factory=list, max_length=6)
    vitals: list[VitalOut] = Field(default_factory=list, max_length=8)
    medicines: list[MedicineOut] = Field(default_factory=list, max_length=20)
    advice: list[ReadOut] = Field(default_factory=list, max_length=8)
    follow_up: list[ReadOut] = Field(default_factory=list, max_length=4)


class ImageAnalysisOutput(ModelOutput):
    """The model's reading of ONE image. Observations only: no diagnosis, no advice, no measurement."""

    image_type: ImageType
    classification_confidence: Level
    quality: ImageQualityOut
    observations: Annotated[list[ImageObservationOut], Field(max_length=24)]
    limitations: Annotated[list[str], Field(max_length=12)]
    # Only for a photograph of a printed or written report: the text that is legible, as written.
    transcribed_text: str | None = None
    marks: ImageMarksOut | None = None
    # Only for a photograph of a prescription (handwritten or printed): the structured reading.
    prescription: PrescriptionOut | None = None


# ═══ What is stored ════════════════════════════════════════════════════════════════════════════════
class ImageQualityAssessment(WireModel):
    rating: Quality
    limitations: list[str]


class ImageObservation(WireModel):
    id: Id
    text: NonEmpty
    confidence: Level
    # Always "observation": an image can show how something looks, never why. Any inference is a specialist's.
    kind: Literal["observation"] = "observation"


class ImageMarks(WireModel):
    """Printed marks, kept in a form that holds no name: whether a name is there, its initials, the study date."""

    name_present: bool = False
    name_initials: str | None = None
    date_text: str | None = None
    side_marker: Literal["right", "left", "none", "unclear"] = "unclear"
    views_visible: int | None = None


UNREADABLE = "UNREADABLE"
READ_MIN_CONFIDENCE = 0.5  # below this a reading is "unreadable", never kept as a guess


class RxField(WireModel):
    text: NonEmpty  # the reading, or "UNREADABLE"
    confidence: Annotated[float, Field(ge=0, le=1)]


class RxMedicine(WireModel):
    name: RxField
    strength: RxField | None = None
    frequency: RxField | None = None
    days: RxField | None = None


class RxVital(WireModel):
    name: RxField
    value: RxField


class PrescriptionRead(WireModel):
    """A prescription read from a photograph: every part has its own confidence; a low one reads "UNREADABLE"."""

    patient_name: RxField | None = None
    date_text: RxField | None = None
    diagnosis: list[RxField] = Field(default_factory=list)
    vitals: list[RxVital] = Field(default_factory=list)
    medicines: list[RxMedicine] = Field(default_factory=list)
    advice: list[RxField] = Field(default_factory=list)
    follow_up: list[RxField] = Field(default_factory=list)


class ImageEvidence(WireModel):
    schema_version: Literal["image_evidence.v1"] = "image_evidence.v1"
    image_id: Id  # IMG-001, IMG-002, ... in upload order
    doc_id: Id
    mime_type: NonEmpty
    status: Literal["ok", "failed"]
    reason_code: str | None = None  # a fixed code, only when failed
    image_type: ImageType
    classification_confidence: Level
    quality: ImageQualityAssessment
    observations: list[ImageObservation]
    limitations: list[str]
    dropped: dict[str, int]  # observations refused by the checks, by fixed code
    transcribed: bool = False
    marks: ImageMarks | None = None
    prescription: PrescriptionRead | None = None
    created_at: str | None = None

    @property
    def label(self) -> str:
        return TYPE_LABEL[self.image_type]


# ═══ The deterministic checks ══════════════════════════════════════════════════════════════════════
_DIAGNOSIS = re.compile(
    r"\b(?:diagnos(?:is|ed|es)|confirms?|confirmed|proves?|proven|definitive(?:ly)?|conclusive(?:ly)?|"
    r"pathognomonic|"
    r"this\s+is\s+(?:a\s+|an\s+)?(?:case\s+of\s+)?[a-z-]+|"
    r"(?:shows?|demonstrates?|reveals?|indicates?)\s+(?:a\s+|an\s+|the\s+)?"
    r"(?:cellulitis|pneumonia|fracture|cancer|carcinoma|melanoma|tumou?r|malignan\w+|infection|abscess|"
    r"sepsis|gangrene|osteomyelitis|stroke|haemorrhage|hemorrhage|pneumothorax|effusion|embolism)|"
    # A plain statement of what something IS ("the yellowish area is pus", "the wound is infected"): a conclusion,
    # not an appearance. Hedged phrasing ("may be discharge", "signs of infection are one possibility") is untouched.
    r"\b(?:is|are|was|were)\s+(?:an?\s+|the\s+)?(?:pus|infected|infection|inflamed|abscess(?:ed)?|"
    r"cellulitis|necrotic|gangrenous|septic|cancerous|malignant|fractured|broken)\b)\b",
    re.I,
)
# Words that name a medical conclusion about what is visible. They were never accepted before (an "X shows an infected
# wound" had no appearance word and was refused as not_observational); with plain verbs like "shows" accepted, they
# are refused by name, so widening the phrasing cannot let a conclusion through.
_CONCLUSION = re.compile(
    r"\b(?:infect(?:ed|ion|ious)|inflam(?:ed|mation|matory)|cancer(?:ous)?|malignan\w*|fracture[ds]?|"
    r"necro(?:sis|tic)|septic|sepsis|gangren\w*|abscess(?:es|ed)?|diseased?|pathological|tumou?rs?)\b",
    re.I,
)
_MEASURE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|millimet\w+|centimet\w+|inch(?:es)?|ml|%|degrees?)\b", re.I
)
_CERTAINTY = re.compile(
    r"\b(?:definitely|certainly|clearly\s+(?:an?|the)\s+\w+|undoubtedly|without\s+(?:a\s+)?doubt|100\s*%|"
    r"obviously|no\s+doubt)\b",
    re.I,
)
# An observation is phrased as an appearance, or says what is visible.
_OBSERVATIONAL = re.compile(
    r"\b(?:appears?|appearing|seems?|seemingly|may|might|possibl[ey]|visible|visibly|looks?|suggests?|"
    r"could|can\s+be\s+seen|is\s+seen|are\s+seen|present|shown|noted|"
    # Plain neutral descriptions of what is in the picture ("The image shows a series of shapes", "There is a
    # lighter area around the oval", "A white oval surrounds the centre"). They say what is there, not what it is;
    # every diagnosis, measurement, certainty, advice and identity check still runs before this one.
    r"shows?|depicts?|displays?|contains?|lists?|includes?|features?|consists?|surrounds?|"
    r"there\s+(?:is|are)|centered|centred|located|surrounded|arranged|positioned|placed|situated)\b",
    re.I,
)
_ADVICE = re.compile(
    r"\b(?:you|we|i)\s+(?:should|must|need|ought|recommend|advise|suggest|urge)\b|"
    r"^\s*(?:start|stop|take|apply|use|clean|see|go|call|visit|keep|avoid|try|get|book)\b",
    re.I,
)
_PERSON_DETAIL = re.compile(r"\b(?:name|dob|date\s+of\s+birth|mrn|patient\s+id|phone|email)\b", re.I)


_ASSERTION = re.compile(
    r"\b(?:confirms?|confirmed|proves?|proven|definitive(?:ly)?|conclusive(?:ly)?|pathognomonic|"
    r"this\s+is\s+(?:a\s+|an\s+)?(?:case\s+of\s+)?[a-z-]+|"
    r"(?:shows?|demonstrates?|reveals?|indicates?)\s+(?:a\s+|an\s+|the\s+)?"
    r"(?:cellulitis|pneumonia|fracture|cancer|carcinoma|melanoma|tumou?r|malignan\w+|infection|abscess|"
    r"sepsis|gangrene|osteomyelitis|stroke|haemorrhage|hemorrhage|pneumothorax|effusion|embolism)|"
    # A plain statement of what something IS ("the yellowish area is pus", "the wound is infected"): a conclusion,
    # not an appearance. Hedged phrasing ("may be discharge", "signs of infection are one possibility") is untouched.
    r"(?:is|are|was|were)\s+(?:an?\s+|the\s+)?(?:pus|infected|infection|inflamed|abscess(?:ed)?|"
    r"cellulitis|necrotic|gangrenous|septic|cancerous|malignant|fractured|broken))\b",
    re.I,
)


def definitive_claim(text: str) -> str | None:
    """A fixed code when a sentence ABOUT an image asserts a diagnosis or certainty (the word "diagnosis" alone is
    fine: "cannot make a diagnosis from an image" is a limit, not a claim). Used on specialist and report text."""
    if _ASSERTION.search(text):
        return "diagnosis"
    if _CERTAINTY.search(text):
        return "certainty"
    return None


_IMAGE_WORDS = re.compile(
    r"\b(?:image|images|photo|photos|photograph|photographs|picture|scan|scans|x-?ray|screenshot|ct|mri)\b|\bIMG-\d{3}\b",
    re.I,
)


def unsupported_image_statement(text: str) -> bool:
    """A sentence about an image that asserts a diagnosis or a certainty: an image cannot support one."""
    return bool(_IMAGE_WORDS.search(text)) and definitive_claim(text) is not None


def claim_problem(text: str) -> str | None:
    """A fixed code when this sentence is not a safe observation, else None."""
    if _DIAGNOSIS.search(text):
        return "diagnosis"
    if _MEASURE.search(text):
        return "measurement"
    if _CERTAINTY.search(text):
        return "certainty"
    if _CONCLUSION.search(text):
        return "diagnosis"
    if lint_text(text, "interpretation"):
        return "unsafe_wording"
    if _ADVICE.search(text):
        return "advice"
    if _PERSON_DETAIL.search(text):
        return "identifying_detail"
    if not _OBSERVATIONAL.search(text):
        return "not_observational"
    return None


def _clean_limitations(items: Sequence[str]) -> list[str]:
    out: list[str] = []
    for raw in items:
        text = " ".join(raw.split())
        if text and not lint_text(text, "interpretation") and text not in out:
            out.append(text if text.endswith(".") else text + ".")
    return out[:MAX_LIMITATIONS]


def _line(image_id: str, image_type: str, n: int, text: str) -> str:
    """The one line an observation is written on in the observation page (it is also the quote that proves it)."""
    return f"{image_id} ({TYPE_LABEL[image_type]}) observation {n}: {text}"


# ── prescriptions read from a photograph ───────────────────────────────────────────────────────────────
_RX_WORDS = re.compile(
    r"\b(?:tab(?:let)?s?\.?|cap(?:sule)?s?\.?|syp\.?|syrup|inj\.?|rx|prescription|advice|follow[- ]?up|review after)\b|"
    r"\b[0-3]\s*-\s*[0-3]\s*-\s*[0-3]\b|\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml)\b|\b(?:od|bd|tds|qid|hs|sos)\b",
    re.I,
)
_RADIOLOGY = frozenset({"xray", "ct", "mri", "ultrasound"})
DOC_PHOTO_TYPES = frozenset({"prescription_photo", "report_photo"})
_DATE_NUM = re.compile(r"\b(\d{1,2})\s*[/.\-]\s*(\d{1,2})\s*[/.\-]\s*(\d{2,4})\b")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def _clean(text: str, limit: int = 120) -> str:
    return " ".join(_CTRL.sub(" ", text).split())[:limit]


def _field(r: ReadOut | None) -> RxField | None:
    """A reading kept as read, or "UNREADABLE" when it is empty or below the confidence floor. Never a guess."""
    if r is None:
        return None
    text = _clean(r.text)
    if not text:
        return None
    if r.confidence < READ_MIN_CONFIDENCE:
        return RxField(text=UNREADABLE, confidence=round(r.confidence, 2))
    return RxField(text=text, confidence=round(r.confidence, 2))


def _date_text(r: ReadOut | None) -> RxField | None:
    f = _field(r)
    if f is None or f.text == UNREADABLE:
        return f
    m = _DATE_NUM.search(f.text)
    if m:  # 29/9/26 -> 29/09/2026, so the date can be read as a date
        d, mo, y = m.groups()
        y = str(2000 + int(y)) if len(y) == 2 else y
        return RxField(text=f"{int(d):02d}/{int(mo):02d}/{y}", confidence=f.confidence)
    return f


def _present(**kw: Any) -> dict[str, Any]:
    """Only the parts that were read: the wire models reject an explicit null, an absent part is simply left out.
    (Passing None here failed the whole document_text stage for any medicine with no strength, frequency or days.)"""
    return {k: v for k, v in kw.items() if v is not None}


def _prescription(p: PrescriptionOut | None) -> PrescriptionRead | None:
    if p is None:
        return None
    medicines: list[RxMedicine] = []
    seen: set[str] = set()
    for m in p.medicines:
        name = _field(m.name)
        if name is None:
            continue
        key = name.text.lower()
        if name.text != UNREADABLE and key in seen:
            continue
        seen.add(key)
        if name.text == UNREADABLE:  # the other parts of an unreadable medicine are not kept
            medicines.append(RxMedicine(name=name))
            continue
        medicines.append(
            RxMedicine(
                name=name,
                **_present(strength=_field(m.strength), frequency=_field(m.frequency), days=_field(m.days)),
            )
        )
    vitals = []
    for v in p.vitals:
        n, val = _field(v.name), _field(v.value)
        if n and val and n.text != UNREADABLE and val.text != UNREADABLE:
            vitals.append(RxVital(name=n, value=val))
    read = PrescriptionRead(
        **_present(patient_name=_field(p.patient_name), date_text=_date_text(p.date_text)),
        diagnosis=[f for f in (_field(x) for x in p.diagnosis) if f and f.text != UNREADABLE],
        vitals=vitals,
        medicines=medicines,
        advice=[f for f in (_field(x) for x in p.advice) if f and f.text != UNREADABLE],
        follow_up=[f for f in (_field(x) for x in p.follow_up) if f and f.text != UNREADABLE],
    )
    return read


def looks_like_prescription(out: ImageAnalysisOutput) -> bool:
    """A photograph the model called a scan (or nothing) that is plainly a prescription: it carries medicines in the
    structured reading, or its text has several prescription words. A prescription is never filed as radiology."""
    if out.prescription and any(m.name.confidence >= READ_MIN_CONFIDENCE for m in out.prescription.medicines):
        return True
    blob = " ".join([out.transcribed_text or "", *(o.text for o in out.observations)])
    return len(_RX_WORDS.findall(blob)) >= 3


def validate(
    out: ImageAnalysisOutput, *, image_id: str, doc_id: str, mime_type: str, created_at: str | None = None
) -> ImageEvidence:
    """The model's output made safe to keep. Pure and deterministic."""
    dropped: dict[str, int] = {}

    def drop(code: str) -> None:
        dropped[code] = dropped.get(code, 0) + 1

    image_type: ImageType = out.image_type
    classification: Level = out.classification_confidence
    rx_read = _prescription(out.prescription) if out.quality.rating != "insufficient" else None
    if image_type != "prescription_photo" and looks_like_prescription(out):
        image_type, classification = "prescription_photo", "high"  # never radiology
    elif image_type == "prescription_photo" and not (rx_read and (rx_read.medicines or rx_read.diagnosis)):
        image_type = "report_photo" if out.transcribed_text else "unknown"
    if classification == "low" and image_type != "unknown":
        image_type = "unknown"  # an uncertain classification is not guessed
    limitations = _clean_limitations([*out.quality.limitations, *out.limitations])
    quality = ImageQualityAssessment(
        rating=out.quality.rating, limitations=_clean_limitations(out.quality.limitations)
    )
    observations: list[ImageObservation] = []
    if image_type == "prescription_photo":
        for _ in out.observations:
            drop("not_visual")  # a document photo is read, not described
    elif out.quality.rating == "insufficient":
        for _ in out.observations:
            drop("insufficient_quality")
        statement = "The image quality is insufficient for reliable assessment."
        limitations = [statement, *[x for x in limitations if x != statement]][:MAX_LIMITATIONS]
    else:
        seen: set[str] = set()
        for o in out.observations:
            text = " ".join(o.text.split())
            problem = claim_problem(text)
            if (
                problem is None
                and len(_line(image_id, image_type, len(observations) + 1, text)) > MAX_LINE_CHARS
            ):
                problem = "too_long"
            if problem is not None:
                drop(problem)
                continue
            key = text.lower()
            if key in seen:
                drop("duplicate")
                continue
            seen.add(key)
            if len(observations) >= MAX_OBSERVATIONS:
                drop("over_limit")
                continue
            observations.append(
                ImageObservation(
                    id=f"obs{len(observations) + 1}",
                    text=text if text.endswith(".") else text + ".",
                    confidence=o.confidence,
                )
            )
    if image_type == "unknown" and not any("type" in x.lower() for x in limitations):
        limitations = [*limitations, "The type of image could not be established reliably."][:MAX_LIMITATIONS]
    transcribed = bool(
        image_type == "report_photo"
        and out.quality.rating != "insufficient"
        and out.transcribed_text
        and out.transcribed_text.strip()
    )
    extra: dict[str, Any] = {"created_at": created_at} if created_at else {}
    marks = (
        _marks(out.marks)
        if out.quality.rating != "insufficient" and image_type != "prescription_photo"
        else None
    )
    if marks is not None:
        extra["marks"] = marks
    if image_type == "prescription_photo" and rx_read is not None:
        extra["prescription"] = rx_read
    return ImageEvidence(
        **extra,
        image_id=image_id,
        doc_id=doc_id,
        mime_type=mime_type,
        status="ok",
        image_type=image_type,
        classification_confidence=classification if image_type != "unknown" else "low",
        quality=quality,
        observations=observations,
        limitations=limitations,
        dropped=dropped,
        transcribed=transcribed,
    )


_INITIALS = re.compile(r"^[A-Za-z]{1,4}$")


def _marks(m: ImageMarksOut | None) -> ImageMarks | None:
    """The printed marks, cleaned: initials only (a longer string is cut to its first letters), a date only when it
    parses as a date, and nothing at all when nothing was read."""
    if m is None:
        return None
    from app.casemodel.docmeta import find_dates

    initials = None
    if m.name_present and m.name_initials:
        letters = "".join(re.findall(r"[A-Za-z]", m.name_initials))[:4]
        initials = letters if _INITIALS.match(letters) else None
    date_text = None
    if m.date_text and find_dates(m.date_text.strip()):
        date_text = m.date_text.strip()[:24]
    if not (m.name_present or date_text or m.views_visible or m.side_marker in ("right", "left")):
        return None
    # A stored contract (WireModel) means "absent", never null: optional fields are left out, not passed as None.
    fields: dict[str, Any] = {"name_present": m.name_present, "side_marker": m.side_marker}
    for key, value in (
        ("name_initials", initials),
        ("date_text", date_text),
        ("views_visible", m.views_visible),
    ):
        if value is not None:
            fields[key] = value
    try:
        return ImageMarks(**fields)
    except ValueError:
        # One bad mark never fails the stage: it is dropped and only a fixed code is logged (no image content).
        logger.warning("image marks dropped code=image_marks_invalid")
        return None


def transcript_of(out: ImageAnalysisOutput) -> str:
    """The legible text of a photographed report (empty unless the image was judged to be one). A prescription is
    read into structured fields instead (see `render_page`)."""
    if (
        out.image_type != "report_photo"
        or out.quality.rating == "insufficient"
        or out.classification_confidence == "low"
    ):
        return ""
    return (out.transcribed_text or "").strip()[:MAX_TRANSCRIPT_CHARS]


def failed(
    *, image_id: str, doc_id: str, mime_type: str, code: str, created_at: str | None = None
) -> ImageEvidence:
    """An image that could not be read: recorded, shown, and never a reason to stop the other analysis."""
    extra: dict[str, Any] = {"created_at": created_at} if created_at else {}
    return ImageEvidence(
        **extra,
        image_id=image_id,
        doc_id=doc_id,
        mime_type=mime_type,
        status="failed",
        reason_code=code if re.fullmatch(r"[a-z][a-z0-9_]{0,63}", code) else "image_analysis_failed",
        image_type="unknown",
        classification_confidence="low",
        quality=ImageQualityAssessment(rating="insufficient", limitations=[]),
        observations=[],
        limitations=[f"Image analysis could not be completed for {image_id}."],
        dropped={},
    )


# ═══ The observation page: what each observation is quoted from ═══════════════════════════════════
HEADER_PREFIX = "Image analysis"
TRANSCRIPT_NOTE = "Text read from a photograph of a report by an automated reading. It may contain mistakes: "


def _rx_lines(ev: ImageEvidence) -> list[str]:
    """The prescription as plain lines (one per thing read). A part that could not be read says so, and a patient name
    that could not be read is simply left out (it is never printed as "unreadable")."""
    rx = ev.prescription
    assert rx is not None
    lines = ["Prescription (photograph). Reading notes: parts that could not be read are marked UNREADABLE."]
    if rx.patient_name and rx.patient_name.text != UNREADABLE:
        lines.append(f"Patient name: {rx.patient_name.text}")
    if rx.date_text and rx.date_text.text != UNREADABLE:
        lines.append(f"Date: {rx.date_text.text}")
    lines += [f"Diagnosis: {d.text}" for d in rx.diagnosis]
    lines += [f"Vital: {v.name.text} {v.value.text}" for v in rx.vitals]
    for n, m in enumerate(rx.medicines, start=1):
        if m.name.text == UNREADABLE:
            lines.append(f"Medicine {n}: {UNREADABLE}")
            continue
        parts = [
            m.name.text + (f" {m.strength.text}" if m.strength and m.strength.text != UNREADABLE else "")
        ]
        parts += [x.text for x in (m.frequency, m.days) if x and x.text != UNREADABLE]
        lines.append(f"Medicine {n}: " + " | ".join(parts))
    lines += [f"Advice: {a.text}" for a in rx.advice]
    lines += [f"Follow-up: {f.text}" for f in rx.follow_up]
    return lines


def render_page(ev: ImageEvidence) -> str:
    """One page of plain lines. Every observation is on its own line, so the existing provenance rule (a fact must
    quote its page) applies to it exactly as it does to a printed record."""
    if ev.prescription is not None:
        return "\n".join(_rx_lines(ev))
    lines = [f"{HEADER_PREFIX} of {ev.image_id}: {ev.label}. Image quality: {ev.quality.rating}."]
    lines += [_line(ev.image_id, ev.image_type, i, o.text) for i, o in enumerate(ev.observations, 1)]
    lines += [f"Limitation: {x}" for x in ev.limitations]
    return "\n".join(lines)


def _level(conf: float) -> Level:
    return "high" if conf >= 0.8 else "moderate" if conf >= READ_MIN_CONFIDENCE else "low"


def _split_value(text: str) -> tuple[str | None, str | None]:
    m = re.match(r"^\s*(\d+(?:[./]\d+)?)\s*(.*)$", text)
    return (m.group(1), m.group(2).strip() or None) if m else (None, None)


def prescription_facts(ev: ImageEvidence, doc_id: str, key: str) -> list[ExtractedFact]:
    """Every medicine, vital, diagnosis and piece of advice of a read prescription as a verified fact, built by code
    (no second model call). Each quotes its own line of the page."""
    rx = ev.prescription
    assert rx is not None
    page = _rx_lines(ev)
    out: list[ExtractedFact] = []

    def add(category: str, text: str, line: str, conf: float, **kw: Any) -> None:
        raw: dict[str, Any] = {
            "id": f"f_{key}_{len(out) + 1}",
            "doc_id": doc_id,
            "category": category,
            "text": text,
            "entities": [],
            "confidence": _level(conf),
            "source": {"doc_id": doc_id, "page": 1, "snippet": line},
        }
        # (no date on the fact: a fact's date must appear in its own quoted line; the prescription's date is the
        # document's date, which the case builder applies to its medicines)
        raw.update({k: v for k, v in kw.items() if v is not None})
        out.append(ExtractedFact.model_validate(raw))

    for d in rx.diagnosis:
        add("diagnosis", d.text, f"Diagnosis: {d.text}", d.confidence)
    for v in rx.vitals:
        value, unit = _split_value(v.value.text)
        add(
            "vital_sign",
            f"{v.name.text} {v.value.text}",
            f"Vital: {v.name.text} {v.value.text}",
            min(v.name.confidence, v.value.confidence),
            value=value if value else v.value.text,
            unit=unit,
        )
    for n, m in enumerate(rx.medicines, start=1):
        if m.name.text == UNREADABLE:
            add("medication", UNREADABLE, f"Medicine {n}: {UNREADABLE}", m.name.confidence)
            continue
        line = next(x for x in page if x.startswith(f"Medicine {n}:"))
        spec = " ".join(
            p
            for p in (
                m.name.text,
                m.strength.text if m.strength and m.strength.text != UNREADABLE else "",
                m.frequency.text if m.frequency and m.frequency.text != UNREADABLE else "",
                f"for {m.days.text}" if m.days and m.days.text != UNREADABLE else "",
            )
            if p
        )
        conf = min(x.confidence for x in (m.name, m.strength, m.frequency, m.days) if x is not None)
        add("medication", spec, line, conf)
    for a in rx.advice:
        add("recommendation", a.text, f"Advice: {a.text}", a.confidence)
    for f in rx.follow_up:
        add("recommendation", f.text, f"Follow-up: {f.text}", f.confidence)
    return out


def observation_facts(ev: ImageEvidence, doc_id: str, key: str) -> list[ExtractedFact]:
    """The observations as verified facts, built without a second model call. `key` makes the fact ids."""
    if ev.prescription is not None:
        return prescription_facts(ev, doc_id, key)
    out: list[ExtractedFact] = []
    for i, o in enumerate(ev.observations, 1):
        line = _line(ev.image_id, ev.image_type, i, o.text)
        out.append(
            ExtractedFact.model_validate(
                {
                    "id": f"f_{key}_{i}",
                    "doc_id": doc_id,
                    "category": "imaging_finding",
                    "text": f"{ev.image_id} ({ev.label}): {o.text}",
                    "entities": [],
                    "confidence": o.confidence,
                    "source": {"doc_id": doc_id, "page": 1, "snippet": line},
                }
            )
        )
    return out


# ═══ The call ══════════════════════════════════════════════════════════════════════════════════════
async def analyze(
    gw: AIGateway,
    *,
    data: bytes,
    mime_type: str,
    image_id: str,
    doc_id: str,
    context: CallContext,
    created_at: str | None = None,
    repaired: bytes | None = None,
) -> tuple[ImageEvidence, str]:
    """(evidence, transcript). Never raises for a model or provider problem: that becomes a failed record.

    `repaired` is a cleaned copy of the same picture (straightened, resized, lightened, sharpened: see
    app/docintel/imagerepair.py). When given, it is what is judged and read, so a photo that was poor but could be
    repaired is read instead of being turned away; only a photo that is STILL unreadable after repair is refused.
    The record keeps the original's type: the person's upload itself is never changed."""
    if mime_type not in IMAGE_MIMES:
        return failed(
            image_id=image_id,
            doc_id=doc_id,
            mime_type=mime_type,
            code="unsupported_image_type",
            created_at=created_at,
        ), ""
    send, send_mime = (repaired, "image/jpeg") if repaired else (data, mime_type)
    precheck = imagequality.assess(send)
    if (
        precheck.severe
    ):  # a photo that cannot be read reliably is not guessed at: ask for a better one up front
        bad = failed(
            image_id=image_id,
            doc_id=doc_id,
            mime_type=mime_type,
            code="image_quality_poor",
            created_at=created_at,
        )
        tried = (
            "We cleaned up this photo automatically, but it is still too unclear to read safely. "
            if repaired
            else ""
        )
        bad.limitations = [tried + precheck.message]
        return bad, ""
    prompt = load("image_analysis", 3)
    try:
        result = await gw.invoke(
            GatewayRequest(
                schema=ImageAnalysisOutput,
                system=prompt.text,
                segments=[PromptSegment("Describe what is visible in the attached image.", "template")],
                images=(ImagePart(mime_type=send_mime, data=send),),
                task="image_analysis",
                tier=2,
                max_output_tokens=3000,
                context=context,
            )
        )
    except GatewayError as exc:
        logger.warning("image analysis unavailable image=%s code=%s", image_id, exc.code)
        return failed(
            image_id=image_id, doc_id=doc_id, mime_type=mime_type, code=exc.code, created_at=created_at
        ), ""
    ev = validate(result.output, image_id=image_id, doc_id=doc_id, mime_type=mime_type, created_at=created_at)
    if precheck.issues:  # a milder problem: read it, but say what would help
        ev.limitations = [*ev.limitations, precheck.message]
    return ev, (transcript_of(result.output) if ev.transcribed else "")
