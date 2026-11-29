"""Background passages for a chat question. There is no knowledge base now, so the default retriever finds none;
the `Retriever` protocol stays so one can be plugged in later."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Passage:
    source_id: str
    title: str
    text: str
    score: float


class Retriever(Protocol):
    def retrieve(self, question: str, terms: list[str], k: int = 3) -> list[Passage]: ...


class NoRetriever:
    def retrieve(self, question: str, terms: list[str], k: int = 3) -> list[Passage]:
        return []
