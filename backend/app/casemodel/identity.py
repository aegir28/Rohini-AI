"""Which uploaded documents belong to someone other than the patient. Fixed rules, unit-tested.

A document is set aside (its results kept out of every conclusion) only on clear evidence:
- the sex printed on it differs from the patient's profile sex;
- the age printed on it cannot be the patient's: more than 2 years older than the patient is now, or more than 3 years
  younger than the patient was on the document's date (10 years for an undated document);
- its name differs from the name on most of the other documents, and those others agree with each other.
Without a profile, the documents that share the majority name are the reference for age and sex.
A name alone never decides between two documents that disagree one to one: R02 then asks the person instead."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.casemodel.namematch import same_person

_SEX = {"M": "male", "F": "female", "male": "male", "female": "female", "m": "male", "f": "female"}


@dataclass(frozen=True)
class DocId:
    """What a document says about whose it is."""

    doc_id: str
    name: str | None
    age: float | None
    sex: str | None  # "male" | "female"
    doc_date: str | None  # ISO day


def _years_before(doc_date: str | None, today: date) -> float | None:
    if not doc_date:
        return None
    try:
        d = date.fromisoformat(doc_date[:10])
    except ValueError:
        return None
    return max(0.0, (today - d).days / 365.25)


def _age_clash(doc: DocId, ref_age: float, ref_date: str | None, today: date) -> bool:
    """True when `doc.age` cannot be the age of a person who is `ref_age` on `ref_date` (None: today)."""
    if doc.age is None or ref_age < 2 or doc.age < 2:  # infants' ages are written too many ways to compare
        return False
    shift_doc = _years_before(doc.doc_date, today)
    shift_ref = _years_before(ref_date, today) if ref_date else 0.0
    if shift_doc is None or shift_ref is None:
        return doc.age > ref_age + 2 or doc.age < ref_age - 10
    then = ref_age + shift_ref - shift_doc  # the reference person's age on the document's date
    now = ref_age + shift_ref
    # Some labs print the person's current age on a reprinted old report, so any age from "then" to "now" fits.
    return doc.age > now + 2 or doc.age < then - 3


def _clusters(docs: Sequence[DocId]) -> list[list[DocId]]:
    out: list[list[DocId]] = []
    for d in docs:
        for c in out:
            if same_person(c[0].name, d.name):
                c.append(d)
                break
        else:
            out.append([d])
    return sorted(out, key=len, reverse=True)


def other_person(
    docs: Sequence[DocId], profile_age: float | None, profile_sex: str | None, today: date
) -> dict[str, str]:
    """doc_id -> why it looks like another person's document ("name", "age", "sex", joined by ", ")."""
    why: dict[str, list[str]] = {}
    sex = _SEX.get(profile_sex or "")
    named = [d for d in docs if d.name]
    clusters = _clusters(named)
    majority = (
        clusters[0]
        if clusters and len(clusters[0]) >= 2 and (len(clusters) == 1 or len(clusters[0]) > len(clusters[1]))
        else []
    )
    if majority:
        for c in clusters[1:]:
            for d in c:
                why.setdefault(d.doc_id, []).append("name")
    # the reference for age and sex: the profile, else the majority-name documents when they agree
    ref_sex = sex
    if ref_sex is None and majority:
        sexes = {d.sex for d in majority if d.sex}
        ref_sex = sexes.pop() if len(sexes) == 1 else None
    ref_age: tuple[float, str | None] | None = (float(profile_age), None) if profile_age else None
    if ref_age is None and majority:
        aged = [d for d in majority if d.age is not None]
        if aged:
            ref_age = (aged[0].age or 0.0, aged[0].doc_date)
    for d in docs:
        if ref_sex and d.sex and d.sex != ref_sex:
            why.setdefault(d.doc_id, []).append("sex")
        # an age alone (no name, no sex beside it) may be any number in the text: it never decides on its own
        if ref_age and (d.name or d.sex) and _age_clash(d, ref_age[0], ref_age[1], today):
            why.setdefault(d.doc_id, []).append("age")
    # A different name alone is not enough when the document's age and sex fit (a nickname, a misspelling): rule R02
    # then asks the person. Without a profile, a minority name is only set aside when age or sex also differ.
    shows_fit = {d.doc_id for d in docs if d.age is not None and d.sex is not None}
    why = {k: v for k, v in why.items() if v != ["name"] or (profile_age and sex and k not in shows_fit)}
    return {k: ", ".join(dict.fromkeys(v)) for k, v in why.items()}


def other_person_texts(
    texts: dict[str, str], profile_age: float | None, profile_sex: str | None, today: date
) -> dict[str, str]:
    """The same decision over uploaded documents' raw text (doc_id -> text), before any case is built: used to keep
    another person's facts away from the specialists."""
    from app.casemodel import docmeta  # local: docmeta is heavier and not needed by other_person()

    ids = []
    for doc_id, text in texts.items():
        meta = docmeta.read(text)
        ids.append(DocId(doc_id, meta.patient_name, meta.patient_age, meta.patient_sex, meta.doc_date))
    return other_person(ids, profile_age, profile_sex, today)
