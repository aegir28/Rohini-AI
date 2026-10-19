"""What the model must return for one chat question."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.chat.text import SECTIONS
from app.schemas.common import WireModel

Section = Literal[
    "in_short",
    "symptoms",
    "conditions",
    "prescription",
    "tests",
    "next_steps",
    "urgent_help",
    "gaps",
    "questions",
    "prescription_check",
    "none",
]


class CaseChatModelOutput(WireModel):
    """One short answer, grounded only in the case context it was given."""

    # false: the case context does not contain the answer (the answer then says so plainly).
    in_case: bool
    # The reply in the person's language: short and plain.
    answer: Annotated[str, StringConstraints(min_length=1, max_length=1500)]
    # The same reply in English. Never shown: it is only used to check the reply's safety.
    answer_en: Annotated[str, StringConstraints(min_length=1, max_length=1500)]
    # The report section the reply came from ("none" when the case does not say).
    section: Section
    # Ids of the reference passages used (from the list given), if any.
    source_ids: list[Annotated[str, StringConstraints(max_length=80)]] = Field(
        default_factory=list, max_length=6
    )


assert set(SECTIONS) == set(Section.__args__)  # type: ignore[attr-defined]
