"""YAML loading for the registries: the C parser (libyaml) when installed, else the pure-Python one.

Same safe subset and the same result as `yaml.safe_load` (a test compares them on every registry file).
The big registries (medicines, agents, explanations) parse about nine times slower in pure Python, and that
cost was paid by the first analysis after every start. Never use an unsafe loader here."""

from typing import IO, Any

import yaml

_Loader: type = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def safe_load(stream: str | bytes | IO[Any]) -> Any:
    return yaml.load(stream, Loader=_Loader)  # a safe loader, C or Python
