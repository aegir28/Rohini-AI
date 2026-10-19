"""Background passages from the draft medical knowledge base (knowledge/medical) for a question, with citations.

They are general reference text, never a fact about the person: the prompt tells the model to use them only to explain
a term, and every passage keeps its source id (`kb.<id>`) and a title that says it is a draft. Retrieval is a plain
word-overlap score over the parsed entries (no network, no model); an index is built once per process.
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Final, Protocol

from app.evidence import markdown_kb as kb

_WORD = re.compile(r"[a-z][a-z0-9-]{2,}")
_STOP: Final = frozenset(
    [
        "the",
        "and",
        "for",
        "are",
        "was",
        "were",
        "with",
        "that",
        "this",
        "have",
        "has",
        "had",
        "not",
        "you",
        "your",
        "what",
        "why",
        "how",
        "when",
        "where",
        "which",
        "who",
        "whom",
        "can",
        "could",
        "should",
        "would",
        "does",
        "did",
        "from",
        "into",
        "about",
        "there",
        "their",
        "they",
        "them",
        "been",
        "being",
        "than",
        "then",
        "also",
        "any",
        "all",
        "may",
        "might",
        "will",
        "shall",
        "per",
        "its",
        "our",
        "out",
        "off",
        "too",
        "very",
        "just",
        "more",
        "most",
        "some",
        "such",
        "only",
        "own",
        "same",
        "other",
        "each",
        "both",
        "few",
        "over",
        "under",
        "again",
        "further",
        "once",
        "here",
        "once",
        "myself",
        "please",
        "tell",
        "say",
        "says",
        "said",
        "report",
        "reports",
    ]
)
MAX_PASSAGE_CHARS: Final = 400


@dataclass(frozen=True, slots=True)
class Passage:
    source_id: str
    title: str
    text: str
    score: float


class Retriever(Protocol):
    def retrieve(self, question: str, terms: list[str], k: int = 3) -> list[Passage]: ...


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP}


@lru_cache(maxsize=1)
def _index() -> tuple[tuple[str, str, frozenset[str], str], ...]:
    """(source id, title, name tokens, passage) for every passage of every entry."""
    rows: list[tuple[str, str, frozenset[str], str]] = []
    for entry in kb.parse_all():
        sid, title = kb.source_id(entry["id"]), f"{entry['name']} (draft)"
        name_tokens = frozenset(_tokens(entry["name"]))
        for passage in entry["passages"]:
            rows.append((sid, title, name_tokens, passage))
    return tuple(rows)


class KbRetriever:
    """Word-overlap retrieval over knowledge/medical. The question counts double; the case's own terms (medicine,
    symptom and condition names in plain English) help a question written in Hindi find the right entry."""

    def retrieve(self, question: str, terms: list[str], k: int = 3) -> list[Passage]:
        q = _tokens(question)
        t = _tokens(" ".join(terms))
        if not q and not t:
            return []
        scored: list[Passage] = []
        for sid, title, name_tokens, passage in _index():
            tokens = name_tokens | _tokens(passage)
            score = (
                2.0 * len(q & tokens)
                + 3.0 * len(q & name_tokens)
                + 1.0 * len(t & tokens)
                + 1.5 * len(t & name_tokens)
            )
            if score >= 3.0:
                scored.append(Passage(sid, title, passage[:MAX_PASSAGE_CHARS], score))
        scored.sort(key=lambda p: (-p.score, p.source_id, p.text))
        out: list[Passage] = []
        used: dict[str, int] = {}
        for p in scored:
            if used.get(p.source_id, 0) >= 2:  # at most two passages from one source
                continue
            used[p.source_id] = used.get(p.source_id, 0) + 1
            out.append(p)
            if len(out) >= k:
                break
        return out


class NoRetriever:
    def retrieve(self, question: str, terms: list[str], k: int = 3) -> list[Passage]:
        return []
