"""Condition-template DSL. A condition template is the clinical core of one scenario family.

All content is independently authored synthetic reference material (AI-drafted, DRAFT status) and must be reviewed by a
qualified clinician before any record derived from it can be CLINICALLY_APPROVED.
"""
CONDITIONS = []

def C(id, name, icd10, spec, sub, cat, age, sex, risk, triage, setting, sx, dx, ddx, mnm, inv, src,
      dur="2 days", story=None, vit="normal", exam=None, labs=None, img=None, warn=None, tx=None, wrong=None, unsafe=None,
      atyp=None, preg=False, peds=False, alt=None, hx=None, chronic=False, rare=False, meds=None, missing=None, notes=None,
      neg=None, flags=None):
    CONDITIONS.append(dict(
        cond_id=id, name=name, icd10=icd10, specialty=spec, subspecialty=sub, category=cat, age=age, sex=sex, risk=risk,
        triage=triage, setting=setting, symptoms=sx, duration=dur, story=story, vitals=vit, exam=exam or [], labs=labs or {},
        imaging=img or [], working_assessment=dx, differentials=ddx, must_not_miss=mnm, investigations=inv, sources=src,
        warning_signs=warn or [], tx_classes=tx or [], incorrect=wrong or [], unsafe=unsafe or [], atypical=atyp,
        pregnancy_variant=preg, paediatric_variant=peds, accepted_alternatives=alt or [], risk_factors=hx or [],
        chronic=chronic, rare=rare, current_meds=meds or [], key_missing=missing or [], notes=notes, negatives=neg or [],
        flags=flags or []))
