"""What the LOCAL wire server (NOT a real provider) answers during the live n8n smoke run in `wire` mode: the same
scripted answers the fake provider gives, so the whole pipeline can run through the REAL adapter over HTTP."""

import json
import re
from pathlib import Path

from app.ai.types import ChatMessage, ModelRequest
from tests.orch_support import default_responder
from tests.wire_provider import WireError


def make(control_file: Path):  # type: ignore[no-untyped-def]
    answer = default_responder()

    def respond(schema_name: str, messages: list[dict[str, str]]) -> str:
        try:
            control = json.loads(control_file.read_text())
        except (OSError, ValueError):
            control = {}
        system = messages[0]["content"] if messages else ""
        if control.get("fail_medication") and "medicine perspective" in system:
            raise WireError(
                "unavailable"
            )  # 503 on every attempt: retried, then the specialist is unavailable
        request = ModelRequest(
            model="wire",
            messages=tuple(ChatMessage(m["role"], m["content"]) for m in messages),  # type: ignore[arg-type]
            schema_name=schema_name,
        )
        text = answer(request)
        found = re.search(r"f_([0-9a-f]{8})_\d+", "".join(m["content"] for m in messages))
        return text.replace("f_33333333_", f"f_{found.group(1)}_") if found else text

    return respond
