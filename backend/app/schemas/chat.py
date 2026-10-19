"""The wire contract of the case chat endpoints. Optional means ABSENT (never null)."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import Id, WireModel

ChatLanguage = Literal["en", "hi", "hinglish"]
ChatRole = Literal["user", "assistant"]
# question: the person's. answer: grounded in the case. not_in_case: the case does not say. declined: a request for
# a diagnosis or a medicine change. urgent: the urgent-help message. limit: the case's allowance is used up.
# unavailable: nothing could be said right now (never an error text).
ChatKind = Literal["question", "answer", "not_in_case", "declined", "urgent", "limit", "unavailable"]

MAX_QUESTION_CHARS = 500


class ChatSource(WireModel):
    id: Id
    title: str


class ChatMessage(WireModel):
    id: Id
    role: ChatRole
    kind: ChatKind
    text: str
    created_at: str
    language: ChatLanguage = "en"
    section: str | None = None
    sources: list[ChatSource] = Field(default_factory=list)


class AskRequest(WireModel):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_CHARS)
    ]
    # Absent: the case's report language.
    language: ChatLanguage | None = None


class ChatHistory(WireModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    # How many more questions this case allows, and the allowance itself.
    remaining: Annotated[int, Field(ge=0)]
    limit: Annotated[int, Field(ge=1)]


class ChatReply(ChatHistory):
    """The messages this question added (the question, then the reply or replies), and the allowance left."""
