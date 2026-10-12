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


def validate(
    out: ImageAnalysisOutput, *, image_id: str, doc_id: str, mime_type: str, created_at: str | None = None
) -> ImageEvidence:
    """The model's output made safe to keep. Pure and deterministic."""
    dropped: dict[str, int] = {}

    def drop(code: str) -> None:
        dropped[code] = dropped.get(code, 0) + 1

    image_type: ImageType = out.image_type
    classification: Level = out.classification_confidence
    if classification == "low" and image_type != "unknown":
        image_type = "unknown"  # an uncertain classification is not guessed
    limitations = _clean_limitations([*out.quality.limitations, *out.limitations])
    quality = ImageQualityAssessment(
        rating=out.quality.rating, limitations=_clean_limitations(out.quality.limitations)
    )
    observations: list[ImageObservation] = []
    if out.quality.rating == "insufficient":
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
    marks = _marks(out.marks) if out.quality.rating != "insufficient" else None
    if marks is not None:
        extra["marks"] = marks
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
    """The legible text of a photographed report (empty unless the image was judged to be one)."""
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


def render_page(ev: ImageEvidence) -> str:
    """One page of plain lines. Every observation is on its own line, so the existing provenance rule (a fact must
    quote its page) applies to it exactly as it does to a printed record."""
    lines = [f"{HEADER_PREFIX} of {ev.image_id}: {ev.label}. Image quality: {ev.quality.rating}."]
    lines += [_line(ev.image_id, ev.image_type, i, o.text) for i, o in enumerate(ev.observations, 1)]
    lines += [f"Limitation: {x}" for x in ev.limitations]
    return "\n".join(lines)


def observation_facts(ev: ImageEvidence, doc_id: str, key: str) -> list[ExtractedFact]:
    """The observations as verified facts, built without a second model call. `key` makes the fact ids."""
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
) -> tuple[ImageEvidence, str]:
    """(evidence, transcript). Never raises for a model or provider problem: that becomes a failed record."""
    if mime_type not in IMAGE_MIMES:
        return failed(
            image_id=image_id,
            doc_id=doc_id,
            mime_type=mime_type,
            code="unsupported_image_type",
            created_at=created_at,
        ), ""
    prompt = load("image_analysis", 2)
    try:
        result = await gw.invoke(
            GatewayRequest(
                schema=ImageAnalysisOutput,
                system=prompt.text,
                segments=[PromptSegment("Describe what is visible in the attached image.", "template")],
                images=(ImagePart(mime_type=mime_type, data=data),),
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
    return ev, (transcript_of(result.output) if ev.transcribed else "")
