"""Fact extraction, cached by what was actually sent: an unchanged document makes no extraction call.

The key is a SHA-256 of the extraction prompt, the schema and the exact text sent to the model, so a changed prompt, a
changed file or a changed page text is a different key. Only the model's own parsed answer is cached (no ids, no
owner, no case): the caller assigns fact ids and runs the strict quote check again on every use, so a cache hit can
never skip verification. In memory, bounded, per process; a restart simply asks the model again."""

import hashlib
from collections import OrderedDict

DEFAULT_ENTRIES = 256


def extraction_key(prompt_text: str, schema_name: str, body: str) -> str:
    h = hashlib.sha256()
    for part in (prompt_text, schema_name, body):
        h.update(
            hashlib.sha256(part.encode("utf-8")).digest()
        )  # length-safe: no part can bleed into the next
    return h.hexdigest()


class ExtractionCache[T]:
    def __init__(self, max_entries: int = DEFAULT_ENTRIES) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be at least 1")
        self._max = max_entries
        self._items: OrderedDict[str, T] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> T | None:
        value = self._items.get(key)
        if value is None:
            self.misses += 1
            return None
        self._items.move_to_end(key)
        self.hits += 1
        return value

    def put(self, key: str, value: T) -> None:
        self._items[key] = value
        self._items.move_to_end(key)
        while len(self._items) > self._max:
            self._items.popitem(last=False)

    def __len__(self) -> int:
        return len(self._items)
