"""Word stems for overlap checks (shared by the question engine and the safety guard)."""

import re

from app.orchestration.concepts import stems as _stems

_EXTRA_STOP = frozenset(
    {"could", "would", "please", "records", "record", "which", "whether", "there", "their"}
)


def stems(text: str) -> frozenset[str]:
    return frozenset(s for s in _stems(text) if s not in _EXTRA_STOP) | frozenset(
        w[:5] for w in re.findall(r"\d{4}", text)
    )
