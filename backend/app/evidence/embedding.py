"""Text embeddings behind a replaceable interface.

`Embedder` turns texts into fixed-size unit vectors. `HashingEmbedder` is the only implementation today:
local, deterministic, no network, no model, no provider. It hashes stemmed content words into a
256-dimensional vector (feature hashing), so texts that share vocabulary are near each other. It is lexical,
not semantic, and says so in its name; it exists so retrieval, storage and verification run end to end and are
testable. A provider embedder is a new class implementing the same protocol, behind the AI Gateway, enabled
only after the provider gates pass; it needs its own migration if its dimension differs.

Embedding text is never logged.
"""

import hashlib
import math
import re
from typing import Protocol

DIMENSION = 256
# Hash collisions give unrelated texts a small positive cosine; anything below this is noise, not evidence.
MIN_SIMILARITY = 0.15
_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "may",
        "of",
        "on",
        "or",
        "not",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "were",
        "what",
        "when",
        "which",
        "who",
        "will",
        "with",
        "without",
        "your",
        "you",
        "we",
        "our",
        "also",
        "any",
        "all",
        "each",
        "other",
        "such",
        "often",
        "usually",
        "most",
        "more",
        "less",
        "one",
        "two",
        "per",
        "about",
        "over",
        "under",
    }
)


class Embedder(Protocol):
    name: str
    dimension: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    name = "hashing-256"
    dimension = DIMENSION

    def _features(self, text: str) -> list[str]:
        out = []
        for word in _WORD.findall(text.casefold()):
            if len(word) < 2 or word in _STOP:
                continue
            out.append(word[:-1] if len(word) > 4 and word.endswith("s") else word)  # kidneys -> kidney
        return out

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimension
        for feature in self._features(text):
            digest = hashlib.sha256(feature.encode()).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            vec[index] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(v * v for v in vec))
        return vec if norm == 0 else [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


def is_zero(vector: list[float]) -> bool:
    """No usable words embeds to the zero vector, which has no direction and must not be searched."""
    return not any(vector)


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # both are unit vectors
