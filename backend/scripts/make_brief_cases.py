"""Writes the synthetic regression inputs that prove the short-report limits hold for any case: a noisy fever case with
many documents (the one that came out too long), a pregnancy scan, a heart/ECG case and a child's illness, each with
several documents. Every name and value is made up. Run once; the outputs are committed under evals/regressions/."""

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2] / "evals" / "regressions"
BANNER = "SEVOAI | SYNTHETIC TEST FIXTURE\nNOT A REAL MEDICAL RECORD\nFICTIONAL TRAINING SAMPLE\n"


class Builder:
    def __init__(self, case_id: str, today: str, own_text: str) -> None:
        self.case_id, self.today, self.own_text = case_id, today, own_text
        self.docs: list[dict[str, Any]] = []
        self.facts: list[dict[str, Any]] = []

    def fact(
        self,
        doc: str,
        category: str,
        label: str,
        quote: str,
        iso: str | None,
        value: str | None = None,
        unit: str | None = None,
        own: bool = False,
        conf: float = 0.9,
    ) -> None:
        self.facts.append(
            {
                "fact_id": f"f{len(self.facts) + 1}",
                "doc_id": doc,
                "page": 1,
                "quote": quote,
                "category": category,
                "label": label,
                "value": value,
                "unit": unit,
                "date_iso": iso,
                "date_text": iso,
                "date_precision": "day" if iso else "unknown",
                "is_own": own,
                "certainty": "documented",
                "confidence": conf,
            }
        )

    def lab(
        self, doc: str, date: str, name: str, rows: list[tuple[str, str, str, str]], history: str = ""
    ) -> None:
        d, m, y = date.split("/")
        iso = f"{y}-{m}-{d}"
        body = "".join(f"{n} {v} {u} ({r})\n" for n, v, u, r in rows)
        hist = f"Clinical history: {history}\n" if history else ""
        self.docs.append(
            {
                "doc_id": doc,
                "kind": "lab",
                "pages": [
                    f"{BANNER}City Diagnostics Pathology Laboratory\nPatient Name: {name}\nSample collected: {date}\nReport date: {date}\n{hist}{body}"
                ],
            }
        )
        for n, v, u, r in rows:
            self.fact(doc, "lab_result", n, f"{n} {v} {u} ({r})", iso, v, u or None)
        if history:
            self.fact(doc, "symptom", history.split(",")[0], f"Clinical history: {history}", iso)

    def rx(
        self,
        doc: str,
        date: str,
        name: str,
        lines: list[str],
        extra: list[str],
        meds: list[tuple[str, str, str, float]],
    ) -> None:
        d, m, y = date.split("/")
        iso = f"{y}-{m}-{d}"
        txt = f"{BANNER}Prescription\nPatient name: {name}\nDate: {date}\n" + "\n".join(lines) + "\n"
        self.docs.append({"doc_id": doc, "kind": "prescription", "pages": [txt]})
        for label, value, quote, conf in meds:
            self.fact(doc, "medication", label, quote, iso, value or None, None, conf=conf)
        for cat, label, quote in [(c, lab, q) for c, lab, q in (e.split("|", 2) for e in extra)]:
            self.fact(doc, cat, label, quote, iso)

    def note(
        self,
        doc: str,
        date: str,
        name: str,
        lines: list[str],
        facts: list[tuple[str, str, str]],
        kind: str = "note",
    ) -> None:
        d, m, y = date.split("/")
        iso = f"{y}-{m}-{d}"
        self.docs.append(
            {
                "doc_id": doc,
                "kind": kind,
                "pages": [f"{BANNER}{name}\nDate: {date}\n" + "\n".join(lines) + "\n"],
            }
        )
        for cat, label, quote in facts:
            self.fact(doc, cat, label, quote, iso)

    def write(self, yaml_text: str) -> None:
        out = ROOT / self.case_id
        out.mkdir(parents=True, exist_ok=True)
        data = {
            "case_id": self.case_id,
            "synthetic": True,
            "today": self.today,
            "docs": self.docs,
            "own_text": self.own_text,
            "facts": self.facts,
        }
        (out / "input.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        (out / "regression.yaml").write_text(yaml_text, encoding="utf-8")


def fever() -> None:
    b = Builder(
        "SEVO-REG-FEVER-003",
        "2026-10-13",
        "My appetite has decreased. Difficult for me to sleep properly. I am feeling unwell and not fully recovered. "
        "I have weakness and tiredness. My fever comes on and off for about 2 weeks and I also have a cough.",
    )
    cbc = [
        ("Haemoglobin", "13.2", "g/dL", "13.0-17.0"),
        ("Total Leucocyte Count (TLC)", "11,800", "cells/cumm", "4000-11000"),
        ("Platelet Count", "1.42", "lakh/cumm", "1.50-4.10"),
        ("RBC Count", "4.9", "million/cumm", "4.5-5.5"),
        ("PCV", "41", "%", "40-50"),
        ("MCV", "84.2", "fL", "80.0-100.0"),
        ("MCH", "27.6", "pg", "27.0-32.0"),
        ("MCHC", "32.8", "g/dL", "32.0-36.0"),
        ("Neutrophils", "74", "%", "40-75"),
        ("Lymphocytes", "20", "%", "20-45"),
        ("Monocytes", "5", "%", "2-10"),
        ("Eosinophils", "1", "%", "1-6"),
        ("ESR", "34", "mm/hr", "0-15"),
    ]
    b.lab("lab_cbc", "28/09/2026", "Mr. SUNIL VERMA", cbc, "Fever, day 4")
    chem = [
        ("C-Reactive Protein (CRP)", "46", "mg/L", "0-6"),
        ("SGPT (ALT)", "38", "U/L", "7-55"),
        ("SGOT (AST)", "34", "U/L", "8-48"),
        ("Total Bilirubin", "0.8", "mg/dL", "0.1-1.2"),
        ("Alkaline Phosphatase", "92", "U/L", "40-129"),
        ("Urea", "28", "mg/dL", "15-45"),
        ("Creatinine", "0.9", "mg/dL", "0.7-1.3"),
        ("Sodium", "138", "mmol/L", "135-145"),
        ("Potassium", "4.1", "mmol/L", "3.5-5.1"),
        ("Total Protein", "7.0", "g/dL", "6.0-8.3"),
        ("Albumin", "4.1", "g/dL", "3.5-5.2"),
        ("Uric Acid", "5.1", "mg/dL", "3.5-7.2"),
        ("Calcium", "9.2", "mg/dL", "8.6-10.2"),
    ]
    b.lab("lab_chem", "28/09/2026", "Mr. SUNIL VERMA", chem)
    b.rx(
        "rx_1",
        "28/09/2026",
        "Sunil Verma",
        [
            "Diagnosis: Viral fever",
            "Vitals: Temperature 101.0 F",
            "Medicine 1: Tab Paracetamol 650 mg | 1-1-1 | 5 days",
            "Medicine 2: Tab Azithromycin 500 mg | 1-0-0 | 3 days",
            "Medicine 3: Tab Cetirizine 10 mg | 0-0-1 | 5 days",
            "Medicine 4: Syp ........ (illegible)",
            "Follow-up: Review after 5 days if fever persists",
        ],
        [
            "diagnosis|Viral fever|Diagnosis: Viral fever",
            "vital_sign|Temperature|Temperature 101.0 F",
            "recommendation|Review after 5 days if fever persists|Follow-up: Review after 5 days if fever persists",
        ],
        [
            ("Paracetamol", "650 mg", "Medicine 1: Tab Paracetamol 650 mg | 1-1-1 | 5 days", 0.9),
            ("Azithromycin", "500 mg", "Medicine 2: Tab Azithromycin 500 mg | 1-0-0 | 3 days", 0.9),
            ("Cetirizine", "10 mg", "Medicine 3: Tab Cetirizine 10 mg | 0-0-1 | 5 days", 0.9),
            ("unreadable", "", "Medicine 4: Syp ........ (illegible)", 0.3),
        ],
    )
    b.note(
        "note_1",
        "08/10/2026",
        "Follow-up visit note",
        ["Review after treatment. Fever has come back, cough continues.", "Advice: repeat blood tests"],
        [("recommendation", "Repeat blood tests", "Advice: repeat blood tests")],
    )
    own = [
        ("symptom", "My appetite has decreased", "My appetite has decreased."),
        ("symptom", "Difficult for me to sleep properly", "Difficult for me to sleep properly."),
        ("symptom", "feeling unwell", "I am feeling unwell"),
        ("symptom", "not fully recovered", "not fully recovered"),
        ("symptom", "weakness, tiredness", "I have weakness and tiredness."),
        ("symptom", "fever on and off for about 2 weeks", "My fever comes on and off for about 2 weeks"),
        ("symptom", "cough", "I also have a cough"),
    ]
    for cat, label, quote in own:
        b.fact("own_description", cat, label, quote, None, own=True)
    b.write("""# SEVO-REG-FEVER-003: the fever report that came out too long and noisy ("Back Infection (13 Oct)"): 26 results across two
# lab reports, a four-medicine prescription with one illegible line, a follow-up note and first-person symptom sentences.
# Known problems it must not show again: a confusing "3 of your 26 results are fine", "all the time" added without a source,
# first-person symptom sentences, overlapping symptoms, 19 days vs 2 weeks, a title that does not match the main problem, a wrong
# medicine count and long wordy explanations. Reported 2026-10-13.
id: SEVO-REG-FEVER-003
title: Fever with 26 results, four medicines (one unreadable) and first-person symptom sentences
reported: 2026-10-13
lessons: [L020, L021, L022, L023, L024, L025]
today: "2026-10-13"
languages: [en]
limits: true
expected:
  - {id: count_wording, any: ["of your 26 results"], where: in_short}
  - {id: low_appetite, any: ["low appetite"], where: symptoms}
  - {id: poor_sleep, any: ["poor sleep"], where: symptoms}
  - {id: weak_and_tired_merged, any: ["weak and tired"], where: symptoms}
  - {id: one_timeline, any: ["about 19 days"], where: symptoms}
  - {id: source_wording_kept, any: ["on and off"], where: symptoms}
  - {id: title_matches_problem, any: ["fever and cough ("], where: title}
  - {id: medicines_counted, any: ["3 medicines"], where: in_short}
  - {id: unreadable_once, any: ["1 medicine could not be read clearly"], where: notes}
  - {id: other_results_line, any: ["all your other"], where: tests}
forbidden:
  - {id: confusing_count, pattern: "\\\\d+ of your \\\\d+ test results are fine"}
  - {id: invented_frequency, pattern: "all the time|every day|daily|severe"}
  - {id: first_person, pattern: "\\\\bmy appetite|difficult for me|i am feeling|i have weakness"}
  - {id: mixed_units, pattern: "about 2 weeks.*about 19 days|about 19 days.*about 2 weeks"}
  - {id: unrelated_title, pattern: "back infection"}
  - {id: neurologist, pattern: "neurolog|brain imaging"}
""")


def pregnancy() -> None:
    b = Builder(
        "SEVO-REG-PREG-001",
        "2026-10-13",
        "I am about 20 weeks pregnant. I get mild back pain at night sometimes. My feet feel swollen by evening.",
    )
    b.note(
        "anc_1",
        "06/10/2026",
        "Antenatal visit note",
        ["20 weeks pregnant, routine visit.", "Plan: anomaly scan done, continue supplements."],
        [("history", "20 weeks pregnant", "20 weeks pregnant, routine visit.")],
    )
    b.docs.append(
        {
            "doc_id": "usg_20w",
            "kind": "imaging_report",
            "pages": [
                BANNER
                + "Obstetric ultrasound report\nPatient: Mrs. A. DAS\nDate: 06/10/2026\nFindings: single live fetus, growth as expected for dates.\nImpression: normal anomaly scan at 20 weeks.\n"
            ],
        }
    )
    b.fact(
        "usg_20w",
        "imaging_finding",
        "single live fetus",
        "Findings: single live fetus, growth as expected for dates.",
        "2026-10-06",
    )
    b.docs.append(
        {
            "doc_id": "usg_12w",
            "kind": "imaging_report",
            "pages": [
                BANNER
                + "Obstetric ultrasound report\nPatient: Mrs. A. DAS\nDate: 04/08/2026\nFindings: single live intrauterine pregnancy, 12 weeks.\n"
            ],
        }
    )
    b.fact(
        "usg_12w",
        "imaging_finding",
        "single live pregnancy",
        "Findings: single live intrauterine pregnancy, 12 weeks.",
        "2026-08-04",
    )
    b.lab(
        "lab_anc",
        "06/10/2026",
        "Mrs. A. DAS",
        [
            ("Haemoglobin", "10.4", "g/dL", "11.0-14.0"),
            ("Platelet Count", "2.10", "lakh/cumm", "1.50-4.10"),
            ("TSH", "2.8", "mIU/L", "0.4-4.0"),
            ("Fasting Plasma Glucose", "86", "mg/dL", "70-92"),
            ("Blood Group", "O positive", "", "n/a"),
            ("Urine Protein", "Negative", "", "Negative"),
        ],
    )
    b.rx(
        "rx_anc",
        "06/10/2026",
        "Anita Das",
        [
            "Medicine 1: Tab Folic Acid 5 mg | 1-0-0 | 30 days",
            "Medicine 2: Tab Calcium 500 mg | 0-0-1 | 30 days",
            "Medicine 3: Tab Iron 100 mg | 1-0-0 | 30 days",
            "Follow-up: Next visit after 4 weeks",
        ],
        ["recommendation|Next visit after 4 weeks|Follow-up: Next visit after 4 weeks"],
        [
            ("Folic Acid", "5 mg", "Medicine 1: Tab Folic Acid 5 mg | 1-0-0 | 30 days", 0.9),
            ("Calcium", "500 mg", "Medicine 2: Tab Calcium 500 mg | 0-0-1 | 30 days", 0.9),
            ("Iron", "100 mg", "Medicine 3: Tab Iron 100 mg | 1-0-0 | 30 days", 0.9),
        ],
    )
    for label, quote in (
        ("back pain at night", "I get mild back pain at night sometimes"),
        ("swollen feet by evening", "My feet feel swollen by evening"),
    ):
        b.fact("own_description", "symptom", label, quote, None, own=True)
    b.write("""# SEVO-REG-PREG-001: a pregnancy with two scans, an antenatal blood panel, a prescription and a visit note (5 documents).
id: SEVO-REG-PREG-001
title: Pregnancy at 20 weeks with two scans, bloods and supplements
reported: 2026-10-13
lessons: [L020, L021, L022, L023, L024, L025]
today: "2026-10-13"
languages: [en]
limits: true
expected:
  - {id: pregnancy_type, any: ["a pregnancy"], where: case_types}
  - {id: scan_one_line, any: ["x-ray", "ultrasound", "single live fetus"], where: tests}
forbidden:
  - {id: infection_words, pattern: "dengue|viral infection|chest x-ray"}
""")


def heart() -> None:
    b = Builder(
        "SEVO-REG-HEART-001",
        "2026-10-13",
        "I get chest discomfort when I climb stairs. It settles when I rest. Sometimes my heart beats fast.",
    )
    b.note(
        "note_cardio",
        "30/09/2026",
        "Cardiology clinic note",
        [
            "C/O chest discomfort on exertion x 2/52",
            "H/O hypertension",
            "Plan: ECG, lipid profile, review after 2 weeks",
        ],
        [
            ("symptom", "chest discomfort on exertion", "C/O chest discomfort on exertion x 2/52"),
            ("diagnosis", "Hypertension", "H/O hypertension"),
        ],
    )
    b.docs.append(
        {
            "doc_id": "ecg_1",
            "kind": "imaging_report",
            "pages": [
                BANNER
                + "ECG report\nPatient: Mr. R. NAIR\nDate: 30/09/2026\nFindings: sinus rhythm, rate 82 per minute, no acute ST change.\nImpression: normal ECG.\n"
            ],
        }
    )
    b.fact(
        "ecg_1",
        "imaging_finding",
        "sinus rhythm",
        "Findings: sinus rhythm, rate 82 per minute, no acute ST change.",
        "2026-09-30",
    )
    b.docs.append(
        {
            "doc_id": "echo_1",
            "kind": "imaging_report",
            "pages": [
                BANNER
                + "Echocardiography report\nPatient: Mr. R. NAIR\nDate: 01/10/2026\nFindings: normal chamber sizes, ejection fraction 60 percent.\n"
            ],
        }
    )
    b.fact(
        "echo_1",
        "imaging_finding",
        "normal chamber sizes",
        "Findings: normal chamber sizes, ejection fraction 60 percent.",
        "2026-10-01",
    )
    b.lab(
        "lab_lipid",
        "01/10/2026",
        "Mr. R. NAIR",
        [
            ("Total Cholesterol", "238", "mg/dL", "0-200"),
            ("LDL Cholesterol", "158", "mg/dL", "0-100"),
            ("HDL Cholesterol", "42", "mg/dL", "40-60"),
            ("Triglycerides", "190", "mg/dL", "0-150"),
            ("Fasting Plasma Glucose", "98", "mg/dL", "70-99"),
            ("Creatinine", "1.0", "mg/dL", "0.7-1.3"),
            ("Potassium", "4.4", "mmol/L", "3.5-5.1"),
        ],
    )
    b.rx(
        "rx_cardio",
        "30/09/2026",
        "R. Nair",
        [
            "Medicine 1: Tab Atorvastatin 20 mg | 0-0-1 | 90 days",
            "Medicine 2: Tab Aspirin 75 mg | 0-1-0 | 90 days",
            "Medicine 3: Tab Amlodipine 5 mg | 1-0-0 | 90 days",
            "Follow-up: Review after 2 weeks with reports",
        ],
        ["recommendation|Review after 2 weeks with reports|Follow-up: Review after 2 weeks with reports"],
        [
            ("Atorvastatin", "20 mg", "Medicine 1: Tab Atorvastatin 20 mg | 0-0-1 | 90 days", 0.9),
            ("Aspirin", "75 mg", "Medicine 2: Tab Aspirin 75 mg | 0-1-0 | 90 days", 0.9),
            ("Amlodipine", "5 mg", "Medicine 3: Tab Amlodipine 5 mg | 1-0-0 | 90 days", 0.9),
        ],
    )
    for label, quote in (
        ("chest discomfort when I climb stairs", "I get chest discomfort when I climb stairs"),
        ("heart beats fast", "Sometimes my heart beats fast"),
    ):
        b.fact("own_description", "symptom", label, quote, None, own=True)
    b.write("""# SEVO-REG-HEART-001: a heart case with a clinic note, an ECG, an echo, a lipid panel and a three-medicine prescription (5 documents).
id: SEVO-REG-HEART-001
title: Chest discomfort on exertion with ECG, echo, lipids and three medicines
reported: 2026-10-13
lessons: [L020, L021, L022, L023, L024, L025]
today: "2026-10-13"
languages: [en]
limits: true
expected:
  - {id: heart_type, any: ["a heart problem"], where: case_types}
  - {id: one_line_ecg, any: ["ecg"], where: tests}
forbidden:
  - {id: infection_words, pattern: "dengue|viral infection|sinus infection"}
""")


def child() -> None:
    b = Builder(
        "SEVO-REG-KID-001",
        "2026-10-13",
        "My 6 year old son has had fever for 3 days and a cough. He is not eating well and sleeps a lot.",
    )
    b.lab(
        "lab_cbc",
        "11/10/2026",
        "Master ARJUN MEHTA",
        [
            ("Haemoglobin", "12.1", "g/dL", "11.5-14.5"),
            ("Total Leucocyte Count (TLC)", "14,200", "cells/cumm", "5000-14500"),
            ("Platelet Count", "3.10", "lakh/cumm", "1.50-4.50"),
            ("Neutrophils", "70", "%", "30-60"),
            ("Lymphocytes", "24", "%", "30-60"),
            ("CRP", "22", "mg/L", "0-6"),
        ],
        "Fever, day 3",
    )
    b.lab(
        "lab_urine",
        "11/10/2026",
        "Master ARJUN MEHTA",
        [("Urine Pus Cells", "2-3", "/hpf", "0-5"), ("Urine Protein", "Negative", "", "Negative")],
    )
    b.docs.append(
        {
            "doc_id": "cxr_1",
            "kind": "imaging_report",
            "pages": [
                BANNER
                + "Chest X-ray report\nPatient: Master A. MEHTA\nDate: 11/10/2026\nFindings: mild increase in bronchovascular markings on the right.\nImpression: possible early chest infection.\n"
            ],
        }
    )
    b.fact(
        "cxr_1",
        "imaging_finding",
        "mild increase in bronchovascular markings",
        "Findings: mild increase in bronchovascular markings on the right.",
        "2026-10-11",
    )
    b.rx(
        "rx_1",
        "11/10/2026",
        "Arjun Mehta",
        [
            "Diagnosis: Chest infection",
            "Medicine 1: Syp Paracetamol 5 ml | 1-1-1 | 3 days",
            "Medicine 2: Syp Amoxicillin 5 ml | 1-0-1 | 5 days",
            "Medicine 3: ORS | SOS",
            "Follow-up: Review after 3 days",
        ],
        [
            "diagnosis|Chest infection|Diagnosis: Chest infection",
            "recommendation|Review after 3 days|Follow-up: Review after 3 days",
        ],
        [
            ("Paracetamol", "5 ml", "Medicine 1: Syp Paracetamol 5 ml | 1-1-1 | 3 days", 0.9),
            ("Amoxicillin", "5 ml", "Medicine 2: Syp Amoxicillin 5 ml | 1-0-1 | 5 days", 0.9),
            ("ORS", "", "Medicine 3: ORS | SOS", 0.9),
        ],
    )
    b.note(
        "vacc_1",
        "01/06/2026",
        "Vaccination card",
        ["MMR booster given.", "Next due: school entry"],
        [("history", "MMR booster given", "MMR booster given.")],
    )
    for label, quote in (
        ("fever for 3 days", "has had fever for 3 days"),
        ("cough", "and a cough"),
        ("not eating well", "He is not eating well"),
        ("sleeps a lot", "sleeps a lot"),
    ):
        b.fact("own_description", "symptom", label, quote, None, own=True)
    b.write("""# SEVO-REG-KID-001: a six-year-old with fever and cough, a blood count, a urine test, a chest X-ray, a prescription and a vaccination card (6 documents).
id: SEVO-REG-KID-001
title: Child with fever and cough, blood count, urine test, chest X-ray and syrups
reported: 2026-10-13
lessons: [L020, L021, L022, L023, L024, L025]
today: "2026-10-13"
languages: [en]
limits: true
expected:
  - {id: child_or_infection, any: ["a short-term infection", "a child's illness"], where: case_types}
  - {id: x_ray_one_line, any: ["x-ray"], where: tests}
forbidden:
  - {id: neurologist, pattern: "neurolog|brain imaging"}
""")


if __name__ == "__main__":
    for make in (fever, pregnancy, heart, child):
        make()
