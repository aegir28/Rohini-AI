"""Case signals: deterministic, content-free facts about a structured case that registry triggers refer to.

`registry/signals.yaml` holds the word lists (configuration, not code). Matching is whole-word and case-blind,
over the structured case only (it is already de-identified by contract). The result is COUNTS per signal: a
trigger's reason is fixed text, and the router appends only how many terms matched, never which words, so the
routing trace stays free of case content.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from app.schemas.case import CaseV1

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "registry" / "signals.yaml"
# Built-in signals come from the STRUCTURE of the case (a list is non-empty, an age crosses a line), not
# from words.
# Ages and counts are fixed, neutral thresholds; they decide who is asked to look, never what is found.
BUILTIN_SIGNALS = frozenset(
    {
        "always",
        "medications_present",
        "polypharmacy",
        "imaging_present",
        "pathology_present",
        "pediatric_age",
        "older_adult",
    }
)
PEDIATRIC_MAX_AGE = 17
OLDER_ADULT_MIN_AGE = 65
POLYPHARMACY_MIN_MEDICINES = 5


class SignalConfigError(Exception):
    """signals_config_invalid. The message is a fixed code."""


@dataclass(frozen=True, slots=True)
class SignalHit:
    signal: str
    matches: int
    # Which parts of the case matched (field names only, never text).
    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CaseSignals:
    hits: dict[str, SignalHit]

    def has(self, signal: str) -> bool:
        return signal in self.hits

    def count(self, signal: str) -> int:
        hit = self.hits.get(signal)
        return hit.matches if hit else 0

    def names(self) -> list[str]:
        return sorted(self.hits)


class SignalExtractor:
    def __init__(
        self,
        lexicons: dict[str, list[str]],
        fields: list[str],
        signal_fields: dict[str, list[str]] | None = None,
    ) -> None:
        self._fields = fields
        # A signal may name its own, narrower fields (`fields:` under the signal in signals.yaml): how a
        # "proposed operation" signal is kept from firing on a PAST operation: it only reads the fields where
        # something is proposed or recommended. A signal with no `fields:` reads every field, as before.
        self._signal_fields = signal_fields or {}
        self._patterns = {
            name: re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(t) for t in terms) + r")(?![\w-])", re.I)
            for name, terms in lexicons.items()
            if terms
        }

    @classmethod
    def from_file(cls, path: Path = DEFAULT_FILE) -> "SignalExtractor":
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            if raw["version"] != 1:
                raise SignalConfigError("signals_config_invalid")
            lexicons = {str(k): [str(t).lower() for t in v["terms"]] for k, v in raw["signals"].items()}
            fields = [str(f) for f in raw["fields"]]
            signal_fields = {
                str(k): [str(f) for f in v["fields"]] for k, v in raw["signals"].items() if "fields" in v
            }
        except SignalConfigError:
            raise
        except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError) as exc:
            raise SignalConfigError("signals_config_invalid") from exc
        clash = BUILTIN_SIGNALS & set(lexicons)
        if clash or any(not re.fullmatch(r"[a-z][a-z0-9_]{1,47}", n) for n in lexicons):
            raise SignalConfigError("signals_config_invalid")
        if any(not set(narrow) <= set(fields) or not narrow for narrow in signal_fields.values()):
            raise SignalConfigError("signals_config_invalid")
        return cls(lexicons, fields, signal_fields)

    @property
    def lexicon_signals(self) -> frozenset[str]:
        return frozenset(self._patterns)

    @property
    def signal_names(self) -> frozenset[str]:
        """Every signal this extractor can produce: word-list signals plus the built-in structural ones."""
        return frozenset(self._patterns) | BUILTIN_SIGNALS

    def extract(self, case: CaseV1) -> CaseSignals:
        parts = _case_text_by_field(case)
        hits: dict[str, SignalHit] = {"always": SignalHit("always", 1, ())}
        if case.medications:
            hits["medications_present"] = SignalHit(
                "medications_present", len(case.medications), ("medications",)
            )
        builtin: dict[str, tuple[bool, int, tuple[str, ...]]] = {
            "polypharmacy": (
                len(case.medications) >= POLYPHARMACY_MIN_MEDICINES,
                len(case.medications),
                ("medications",),
            ),
            "imaging_present": (
                bool(case.investigations.imaging),
                len(case.investigations.imaging),
                ("investigations",),
            ),
            "pathology_present": (
                bool(case.investigations.pathology),
                len(case.investigations.pathology),
                ("investigations",),
            ),
            "pediatric_age": (case.demographics.age <= PEDIATRIC_MAX_AGE, 1, ("demographics",)),
            "older_adult": (case.demographics.age >= OLDER_ADULT_MIN_AGE, 1, ("demographics",)),
        }
        for name, (present, count, where) in builtin.items():
            if present:
                hits[name] = SignalHit(name, count, where)
        for name, pattern in self._patterns.items():
            total = 0
            matched_fields: list[str] = []
            for field in self._signal_fields.get(name, self._fields):
                n = len(pattern.findall(parts.get(field, "")))
                if n:
                    total += n
                    matched_fields.append(field)
            if total:
                hits[name] = SignalHit(name, total, tuple(matched_fields))
        return CaseSignals(hits)


def _case_text_by_field(case: CaseV1) -> dict[str, str]:
    inv = case.investigations
    return {
        "chief_concern": case.chief_concern,
        "symptoms": " ; ".join(s.text for s in case.symptoms),
        "diagnoses": " ; ".join(d.name for d in case.diagnoses),
        "history": " ; ".join(h.text for h in case.history),
        "procedures": " ; ".join(p.text for p in case.procedures),
        "surgeries": " ; ".join(s.text for s in case.surgeries),
        "treatment_history": " ; ".join(t.text for t in case.treatment_history),
        "recommendations": " ; ".join(r.text for r in case.recommendations),
        "proposed": " ; ".join([*case.proposed.treatment, *case.proposed.procedure]),
        "investigations": " ; ".join(
            i.name for group in (inv.labs, inv.imaging, inv.ecg, inv.pathology) for i in group
        ),
    }
