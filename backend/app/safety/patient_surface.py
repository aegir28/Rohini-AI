"""What the PATIENT surface may never reveal about how an analysis was made.

One vocabulary, used twice: by `tests/contract/test_patient_confidentiality.py` (which walks the
OpenAPI response schemas of every non-operator route) and at run time by the patient report view, which
drops a line of text that names the machinery. Internal means: specialist or agent names and counts,
routing, run stages, reviewer and disagreement internals, model and provider names, prompts."""

import re
from typing import Final

# Property names and enum values of a patient schema must not match. (`stage_code`, `step` and
# `total_steps` are the allowed progress words: see ALLOWED_KEYS.)
FORBIDDEN_KEY: Final = re.compile(
    r"specialist|agent|perspective|rout(?:e|ing|er)\b|crossreview|cross_review|challenger|interim|reviewer"
    r"|disagree|provider|prompt|llm|openai|gemini|gpt|anthropic|claude|orchestrat|n8n|workflow|synthesis"
    r"|(?:^|_)model(?:_|$)|(?:^|_)stages?(?:_|$)|(?:^|_)steps?(?:_|$)|(?:^|_)node(?:s|_|$)|pass_?[ab]\b",
    re.IGNORECASE,
)
ALLOWED_KEYS: Final = frozenset({"stage_code", "total_steps", "step"})

# Free text shown to the patient must not name the machinery either.
FORBIDDEN_TEXT: Final = re.compile(
    r"\b(?:specialist (?:agents?|panel|views?|perspectives?|reviews?|reports?)|ai agents?|routing"
    r"|cross[- ]?review|challenger|interim (?:doctor|review|assessment)|reviewer agent"
    r"|disagreement between (?:the )?(?:specialists|agents|reviewers)|pass [ab]\b|gpt[- ]?\d|openai|gemini"
    r"|claude|anthropic|llm|language model|system prompt|n8n|orchestrat\w*)\b",
    re.IGNORECASE,
)


def key_leaks(name: str) -> bool:
    """True when a schema property name or enum value names the machinery."""
    return name not in ALLOWED_KEYS and FORBIDDEN_KEY.search(name) is not None


def text_leaks(text: str) -> bool:
    return FORBIDDEN_TEXT.search(text) is not None
