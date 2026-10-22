"""Every `except Exception` in app/ says on its own line, or the line above, why it is broad. A new one without a
reason fails here, so broad handlers stay a deliberate choice."""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"


def test_every_broad_except_has_a_reason() -> None:
    bare: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if re.match(r"\s*except Exception\b", line):
                here, above = line.split("#", 1)[1] if "#" in line else "", lines[i - 1].strip()
                reason = here or (above.lstrip("# ") if above.startswith("#") else "")
                if len(reason.split()) < 3:
                    bare.append(f"{path.relative_to(APP)}:{i + 1}")
    assert not bare, f"explain these broad excepts with a one-line comment: {bare}"
