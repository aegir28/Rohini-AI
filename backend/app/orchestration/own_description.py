"""The person's own description of their case, as a source the pipeline can read like a document.

What a person writes when they open a case ("I have type 2 diabetes, for three months I have been tired...") holds
symptoms, conditions and medicines that no uploaded record may mention. It is the person's report, not a clinician's
record, so it is kept apart: one synthetic page under a reserved document id, read by the same extraction, checked
by the same provenance rule (a fact must quote the page), and labelled "Your own description" wherever it is shown.
A fact from it never reads as something a doctor documented (`is_own_description`).
"""

from app.docintel.contracts import DocumentText, PageText
from app.orchestration.store import CaseInputs

OWN_DESCRIPTION_ID = "own_description"
OWN_DESCRIPTION_TITLE = "Your own description"
MIN_CHARS = 20


def is_own_description(doc_id: str | None) -> bool:
    return doc_id == OWN_DESCRIPTION_ID


def build_text(inputs: CaseInputs) -> DocumentText | None:
    """The person's words as a one-page document, or None when they wrote (almost) nothing."""
    parts = [inputs.concern.strip()]
    if inputs.proposed_treatment and inputs.proposed_treatment.strip():
        parts.append(f"Treatment that was suggested to me: {inputs.proposed_treatment.strip()}")
    if inputs.note and inputs.note.strip():
        parts.append(f"Added by me when I asked for a new review: {inputs.note.strip()}")
    text = "\n".join(p for p in parts if p)
    if len(text) < MIN_CHARS:
        return None
    return DocumentText(
        doc_id=OWN_DESCRIPTION_ID,
        pages=[PageText(page=1, text=text, has_text_layer=True)],
        extractor="patient-description",
    )
