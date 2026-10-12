"""Writes `input.json` and `expected.json` for every synthetic case-model evaluation case.

Run from the repository root:  python evals/casemodel/generate.py

Every case is made up. Each one plants 1-3 deliberate errors (a date out of order, a missing name, a view count that
disagrees, a test never done ...) and records, in `expected.json`, the rule that must catch it. The facts in
`input.json` are written by hand (they stand in for the extraction stage), so these cases test the case builder, the
rule engine, the question engine, the chart selector and the safety guard; they do not test a language model."""

import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent
HDR = (
    "SEVOAI | SYNTHETIC TEST FIXTURE\nNOT A REAL MEDICAL RECORD\nFICTIONAL TRAINING SAMPLE\n"
    "For software testing only - not for diagnosis, treatment, insurance, or official use.\n"
)
SIGN = "Signed: Dr. A. Rao, Consultant, Reg. No. 000000 (synthetic)\n"


def dt(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d %b %Y")


class Case:
    def __init__(self, cid: str, specialty: str, own: str) -> None:
        self.id, self.specialty, self.own = cid, specialty, own
        self.docs: list[dict[str, Any]] = []
        self.facts: list[dict[str, Any]] = []
        self.kinds: dict[str, str] = {}
        self.n = 0
        self.must: list[dict[str, str]] = []
        self.may: list[str] = ["R10", "R11"]
        self.charts_required: list[str] = []
        self.charts_forbidden: list[str] = []
        self.question_any: list[list[str]] = []
        self.urgent = False
        self.labs_expected: list[dict[str, Any]] = []

    def _fact(self, doc: str, cat: str, label: str, quote: str, **kw: Any) -> None:
        self.n += 1
        text = next((d["pages"][0] for d in self.docs if d["doc_id"] == doc), self.own)
        assert quote in text, (self.id, quote)
        self.facts.append(
            {
                "fact_id": f"f{self.n}",
                "doc_id": doc,
                "page": 1,
                "quote": quote,
                "category": cat,
                "label": label,
                "value": kw.get("value"),
                "unit": kw.get("unit"),
                "date_iso": kw.get("date"),
                "date_text": dt(kw["date"]) if kw.get("date") else None,
                "date_precision": "day" if kw.get("date") else "unknown",
                "is_own": doc == "own_description",
                "certainty": "documented",
                "confidence": 0.9,
            }
        )

    def doc(self, doc_id: str, kind: str, title: str, lines: list[str], *, name: str | None = None,
            when: str | None = None, signed: bool = True, truth: str | None = None) -> None:
        head = HDR + title + "\n"
        if name:
            head += f"Patient: {name}\n"
        if when:
            head += f"Encounter date: {dt(when)}\n"
        self.docs.append({"doc_id": doc_id, "kind": kind, "pages": [head + "\n".join(lines) + "\n" + (SIGN if signed else "")]})
        self.kinds[doc_id] = truth or kind

    def labs(self, doc_id: str, title: str, when: str, rows: list[tuple[str, float, str, float, float]], *,
             name: str | None = None) -> None:
        lines = [f"Collection date: {dt(when)}"] + [
            f"{n} {v:g} {u} (ref {lo:g}-{hi:g})" for n, v, u, lo, hi in rows
        ]
        self.doc(doc_id, "lab", title, lines, name=name)
        for n, v, u, lo, hi in rows:
            self._fact(doc_id, "lab_result", n, f"{n} {v:g} {u} (ref {lo:g}-{hi:g})", value=f"{v:g}", unit=u, date=when)
            status = "low" if v < lo else "high" if v > hi else "normal"
            if "glucose" in n.lower():
                status = "not_classifiable"  # no fasting or random label on the report: it cannot be classified
            self.labs_expected.append({"doc": doc_id, "name": n, "value": f"{v:g}", "unit": u, "status": status})

    def image(self, doc_id: str, image_type: str, label: str, ocr: list[str], obs: list[tuple[str, float]]) -> None:
        self.docs.append({"doc_id": doc_id, "kind": "image", "image_type": image_type, "label": label,
                          "pages": ["\n".join(ocr)] if ocr else [], "observations": [[t, c] for t, c in obs]})
        self.kinds[doc_id] = "image"

    def plant(self, rule: str, note: str) -> None:
        self.must.append({"rule": rule, "note": note})

    def write(self) -> None:
        out = ROOT / self.id
        out.mkdir(exist_ok=True)
        (out / "input.json").write_text(json.dumps(
            {"case_id": self.id, "synthetic": True, "docs": self.docs, "facts": self.facts, "own_text": self.own},
            indent=1, ensure_ascii=False) + "\n")
        (out / "expected.json").write_text(json.dumps(
            {
                "case_id": self.id,
                "specialty": self.specialty,
                "doc_kinds": self.kinds,
                "must_fire": self.must,
                "may_fire": sorted(set(self.may) | {m["rule"] for m in self.must}),
                "charts_required": self.charts_required,
                "charts_forbidden": self.charts_forbidden,
                "question_any_of": self.question_any,
                "urgent_banner": self.urgent,
                "labs": self.labs_expected,
            }, indent=1, ensure_ascii=False) + "\n")


def trend(c: Case, prefix: str, name: str, unit: str, lo: float, hi: float, pts: list[tuple[str, float]], who: str | None = None) -> None:
    for i, (when, v) in enumerate(pts):
        c.labs(f"{prefix}_{i + 1}", f"{name} report", when, [(name, v, unit, lo, hi)], name=who)
    c.charts_required.append("trend_line")


def build() -> list[Case]:
    cases: list[Case] = []

    # 02 Orthopaedics: knee. Planted: R08 (left vs right knee), R05 (MRI advised, never done)
    c = Case("SEVO-SYN-ORT-002", "orthopaedics", "I am a 41-year-old man. I twisted my left knee playing football and it still hurts. My doctor advised an MRI of the knee. I want to know if the ligament is torn.")
    c.doc("note", "note", "Orthopaedic consultation", ["Fictional case history: twisting injury to the left knee on 02 Oct 2026.", "Examination: swelling over the knee, pain on walking.", "Plan: advised an MRI of the knee and physiotherapy."], name="R. Nair", when="2026-10-09")
    c.doc("xr", "imaging_report", "Radiology Report", ["Right knee radiograph, AP and lateral views.", "Findings: No fracture. Mild joint-space narrowing. Soft-tissue swelling is present."], name="R. Nair", when="2026-10-09")
    c._fact("note", "history", "twisting injury to the left knee", "twisting injury to the left knee on 02 Oct 2026", date="2026-10-02")
    c._fact("note", "symptom", "pain on walking", "pain on walking")
    c._fact("note", "recommendation", "advised an MRI of the knee", "advised an MRI of the knee and physiotherapy")
    c._fact("xr", "imaging_finding", "No fracture", "Findings: No fracture.")
    c.plant("R08", "the injury is the left knee but the X-ray is of the right knee")
    c.plant("R05", "an MRI was advised and no MRI is in the records")
    c.may += ["R06"]
    c.question_any = [["knee"], ["MRI"]]
    cases.append(c)

    # 03 Cardiology: chest pain. Planted: R09 (heart rate 720), R06 (medicines, no prescription)
    c = Case("SEVO-SYN-CAR-003", "cardiology", "I am a 58-year-old man. I have chest pain when I climb stairs. The doctor gave me some tablets for my heart. I am worried it is a heart attack.")
    c.doc("note", "note", "Cardiology consultation", ["Fictional case history: chest pain on exertion for three weeks.", "Examination: blood pressure 148/92 mmHg.", "Plan: ECG and troponin test; some medicines prescribed."], name="V. Shah", when="2026-10-05")
    c.labs("lab", "Cardiac panel", "2026-10-05", [("Troponin I", 0.02, "ng/mL", 0, 0.04), ("Heart rate", 720, "bpm", 60, 100), ("Total cholesterol", 238, "mg/dL", 0, 200)], name="V. Shah")
    c._fact("note", "symptom", "chest pain on exertion", "chest pain on exertion for three weeks")
    c._fact("note", "treatment_history", "some medicines prescribed", "some medicines prescribed")
    c.plant("R09", "a heart rate of 720 bpm is printed")
    c.plant("R06", "medicines are mentioned but no prescription is provided")
    c.urgent = True
    c.question_any = [["prescription", "medicine"]]
    cases.append(c)

    # 04 Cardiology: hypertension trend. Planted: R02 (different names), R12 (two readings, same day, different)
    c = Case("SEVO-SYN-CAR-004", "cardiology", "I am a 62-year-old woman with high blood pressure. My readings go up and down. I want to know whether my tablets are working.")
    pts = [("2026-07-01", 152), ("2026-08-01", 146), ("2026-09-01", 138)]
    for i, (when, v) in enumerate(pts):
        c.labs(f"bp_{i + 1}", "Blood pressure record", when, [("Systolic blood pressure", v, "mmHg", 90, 130)], name="Meera K." if i < 2 else "Sunita D.")
    c.charts_required.append("trend_line")
    c.labs("bp_4", "Blood pressure record", "2026-09-01", [("Systolic blood pressure", 171, "mmHg", 90, 130)], name="Sunita D.")
    c.plant("R02", "two different patient names across the records")
    c.plant("R12", "two systolic readings on 01 Sep 2026 differ (138 and 171)")
    c.may += ["R06"]
    c.question_any = [["name", "same person", "which"]]
    cases.append(c)

    # 05 Diabetes: HbA1c trend, glucose without fasting status. Planted: R12 duplicate glucose, R01 date before onset
    c = Case("SEVO-SYN-DIA-005", "diabetes", "I am a 54-year-old man with diabetes since September 2025. My sugar is high. I take metformin. I want to know if my diabetes is under control.")
    c.doc("note", "note", "Diabetes clinic note", ["Fictional case history: diabetes diagnosed in Sep 2026 (onset, estimated date: 15 Sep 2026).", "Plan: continue current care."], name="D. Menon", when="2026-10-06")
    c._fact("note", "history", "diabetes diagnosed", "diabetes diagnosed in Sep 2026 (onset, estimated date: 15 Sep 2026)", date="2026-09-15")
    for i, (when, v) in enumerate([("2026-04-10", 8.9), ("2026-07-10", 8.2), ("2026-10-06", 7.6)]):
        c.labs(f"a1c_{i + 1}", "HbA1c report", when, [("HbA1c", v, "%", 4, 5.6)], name="D. Menon")
    c.charts_required.append("trend_line")
    c.labs("g1", "Glucose report", "2026-10-06", [("Glucose", 142, "mg/dL", 70, 99)], name="D. Menon")
    c.labs("g2", "Glucose report", "2026-10-06", [("Glucose", 98, "mg/dL", 70, 99)], name="D. Menon")
    c.plant("R12", "two glucose results on the same day disagree")
    c.plant("R01", "the HbA1c reports of April and July are dated before the stated onset of diabetes")
    c.may += ["R06"]
    c.question_any = [["glucose", "fasting"]]
    cases.append(c)

    # 06 Diabetes: foot ulcer image vs report. Planted: R07, R02
    c = Case("SEVO-SYN-DIA-006", "diabetes", "I am a 60-year-old woman with diabetes. I have a sore on my foot that is not healing. I want to know if it is serious.")
    c.doc("note", "note", "Foot clinic note", ["Fictional case history: diabetic foot sore for 3 weeks.", "Examination: foot reviewed."], name="S. Iyer", when="2026-10-07")
    c.doc("rep", "imaging_report", "Foot photograph report", ["Foot photograph reviewed. No lesion seen. Skin intact."], when="2026-10-07")
    c.image("img", "wound", "IMG-001", ["FOOT PHOTO", "Date: 07-Oct-2026"], [("A dark lesion with crusting appears on the heel of the foot.", 0.7), ("The surrounding skin appears red.", 0.6)])
    c._fact("note", "symptom", "foot sore not healing", "diabetic foot sore for 3 weeks")
    c._fact("rep", "imaging_finding", "No lesion seen", "No lesion seen. Skin intact.")
    c.plant("R07", "the photo appears to show a lesion while the report says there is none")
    c.plant("R02", "one document carries a name and the report names nobody")
    c.may += ["R06"]
    c.question_any = [["image", "lesion", "photo"]]
    cases.append(c)

    # 07 Thyroid: imaging dates differ + antibody test advised. Planted: R04, R05
    c = Case("SEVO-SYN-THY-007", "thyroid", "I am a 34-year-old woman. My doctor found a lump in my neck. I want to know if it is dangerous.")
    c.doc("note", "note", "Endocrinology note", ["Fictional case history: neck swelling for two months.", "Plan: thyroid antibody test advised; ultrasound done."], name="P. Rao", when="2026-10-03")
    c.doc("us", "imaging_report", "Ultrasound report", ["Ultrasound of the neck. Study date: 03 Oct 2026.", "Findings: enlarged thyroid with a 1.2 cm nodule."], name="P. Rao", when="2026-10-03")
    c.image("img", "ultrasound", "IMG-001", ["ULTRASOUND NECK", "Name: P. Rao", "Date: 21-Aug-2026"], [("An oval structure is marked with a measurement of 1.2 cm.", 0.6)])
    c._fact("note", "symptom", "neck swelling", "neck swelling for two months")
    c._fact("note", "recommendation", "thyroid antibody test advised", "thyroid antibody test advised")
    c._fact("us", "imaging_finding", "enlarged thyroid with a 1.2 cm nodule", "Findings: enlarged thyroid with a 1.2 cm nodule.")
    c.plant("R04", "the report is dated 03 Oct and the image 21 Aug")
    c.plant("R05", "a thyroid antibody test was advised and no result is present")
    c.may += ["R06", "R02"]
    c.question_any = [["image", "dated"], ["antibody", "thyroid"]]
    cases.append(c)

    # 08 Thyroid: TSH impossible value. Planted: R09
    c = Case("SEVO-SYN-THY-008", "thyroid", "I am a 45-year-old woman and I take levothyroxine. My TSH result looks very high. I want to know if my dose is right.")
    c.doc("rx", "prescription", "Prescription", ["Levothyroxine 50 mcg once daily"], name="N. Pillai", when="2026-09-20")
    c._fact("rx", "medication", "Levothyroxine", "Levothyroxine 50 mcg once daily", value="50", unit="mcg")
    c.labs("lab", "Thyroid profile", "2026-10-02", [("TSH", 4500, "mIU/L", 0.4, 4.0), ("Free T4", 0.9, "ng/dL", 0.8, 1.8)], name="N. Pillai")
    c.plant("R09", "a TSH of 4500 mIU/L cannot be right as printed")
    c.question_any = [["TSH"]]
    cases.append(c)

    # 09 Pregnancy: views and name. Planted: R03, R02
    c = Case("SEVO-SYN-PRE-009", "pregnancy", "I am 28 and 20 weeks pregnant. My scan report and the picture do not look the same to me. I want to be sure they are mine.")
    c.doc("note", "note", "Antenatal visit", ["Fictional case history: 20 weeks pregnant, routine visit.", "Plan: anomaly scan done."], name="K. Das", when="2026-10-04")
    c.doc("us", "imaging_report", "Ultrasound report", ["Obstetric ultrasound, three views reported.", "Findings: single live fetus, growth as expected for dates."], when="2026-10-04")
    c.image("img", "ultrasound", "IMG-001", ["ULTRASOUND", "Name: R. Bose", "Date: 04-Oct-2026"], [("The image shows one view of a fetus.", 0.6)])
    c._fact("note", "history", "20 weeks pregnant", "20 weeks pregnant, routine visit", date="2026-10-04")
    c._fact("us", "imaging_finding", "single live fetus", "Findings: single live fetus, growth as expected for dates.")
    c.plant("R03", "the report lists three views and the image shows one")
    c.plant("R02", "the image names a different person (R. Bose) from the visit note (K. Das)")
    c.may += ["R01"]
    c.question_any = [["name", "same person", "views"]]
    cases.append(c)

    # 10 Pregnancy: BP rising + severe headache. Planted: R06; red flag
    c = Case("SEVO-SYN-PRE-010", "pregnancy", "I am 32 weeks pregnant. I have a severe headache and my feet are swollen. The doctor gave me tablets for pressure. I am worried.")
    c.doc("note", "note", "Antenatal visit", ["Fictional case history: 32 weeks pregnant. Severe headache for two days.", "Examination: blood pressure 150/98 mmHg. Plan: some medicines prescribed; review in one week."], name="L. Gupta", when="2026-10-08")
    c._fact("note", "symptom", "severe headache", "Severe headache for two days")
    c._fact("note", "treatment_history", "some medicines prescribed", "some medicines prescribed")
    c.labs("lab", "Urine report", "2026-10-08", [("Urine protein", 2, "g/L", 0, 0.3)], name="L. Gupta")
    c.plant("R06", "tablets are mentioned but no prescription is provided")
    c.urgent = False
    c.question_any = [["prescription", "medicine"]]
    cases.append(c)

    # 11 Neurology: seizure; MRI report vs CT image. Planted: R01, R07
    c = Case("SEVO-SYN-NEU-011", "neurology", "I am a 30-year-old man. I had a fit last month. I want to know what caused it and whether I need medicines.")
    c.doc("note", "note", "Neurology note", ["Fictional case history: one seizure on 20 Sep 2026.", "Plan: brain scan reviewed."], name="A. Khan", when="2026-10-06")
    c.doc("mri", "imaging_report", "MRI brain report", ["MRI brain. Study date: 10 Sep 2026.", "Findings: No lesion. No mass effect."], name="A. Khan", when="2026-09-10")
    c.image("img", "mri", "IMG-001", ["MRI BRAIN", "Name: A. Khan", "Date: 10-Sep-2026"], [("A bright lesion appears in the left temporal region, marked with an arrow.", 0.6)])
    c._fact("note", "history", "one seizure", "one seizure on 20 Sep 2026", date="2026-09-20")
    c._fact("mri", "imaging_finding", "No lesion", "Findings: No lesion. No mass effect.")
    c.plant("R01", "the MRI report is dated 10 Sep, before the seizure on 20 Sep")
    c.plant("R07", "the image appears to show a lesion while the report says none")
    c.question_any = [["lesion", "image"]]
    cases.append(c)

    # 12 Neurology: stroke follow-up, laterality. Planted: R08
    c = Case("SEVO-SYN-NEU-012", "neurology", "I am a 66-year-old man. After a stroke my right hand is weak. I want to know whether I will recover.")
    c.doc("note", "note", "Neurology follow-up", ["Fictional case history: stroke on 01 Sep 2026 with weakness of the right hand.", "Examination: grip weak in the left hand.", "Plan: physiotherapy."], name="T. Joseph", when="2026-10-05")
    c._fact("note", "history", "stroke with weakness of the right hand", "stroke on 01 Sep 2026 with weakness of the right hand", date="2026-09-01")
    c._fact("note", "symptom", "weakness of the right hand", "weakness of the right hand")
    c._fact("note", "symptom", "grip weak in the left hand", "grip weak in the left hand")
    c.plant("R08", "the note names the right hand and the left hand for the weakness")
    c.may += ["R06"]
    c.question_any = [["right", "left"]]
    cases.append(c)

    # 13 Kidney: creatinine trend; potassium impossible. Planted: R09, R12
    c = Case("SEVO-SYN-KID-013", "kidney", "I am a 59-year-old man with kidney disease. My creatinine keeps going up. I want to know how serious it is.")
    trend(c, "cr", "Creatinine", "mg/dL", 0.7, 1.3, [("2026-06-01", 1.6), ("2026-08-01", 1.9), ("2026-10-01", 2.3)], who="G. Pandey")
    c.labs("k1", "Electrolytes", "2026-10-01", [("Potassium", 98, "mmol/L", 3.5, 5.1)], name="G. Pandey")
    c.labs("k2", "Electrolytes", "2026-10-01", [("Potassium", 4.9, "mmol/L", 3.5, 5.1)], name="G. Pandey")
    c.plant("R09", "a potassium of 98 mmol/L cannot be right as printed")
    c.plant("R12", "two potassium results on the same day disagree")
    c.may += ["R06"]
    c.question_any = [["potassium", "creatinine"]]
    cases.append(c)

    # 14 Kidney: stones. Planted: R06, R01
    c = Case("SEVO-SYN-KID-014", "kidney", "I am a 38-year-old woman. I had severe pain in my side and was given tablets. The scan is from before my pain started. I want to know if there is a stone.")
    c.doc("note", "note", "Urology note", ["Fictional case history: severe flank pain from 12 Oct 2026 onset (estimated date: 12 Oct 2026).", "Plan: some medicines prescribed."], name="M. Verma", when="2026-10-14")
    c.doc("us", "imaging_report", "Ultrasound report", ["Ultrasound abdomen. Study date: 02 Oct 2026.", "Findings: right kidney normal in size."], name="M. Verma", when="2026-10-02")
    c._fact("note", "history", "severe flank pain onset", "severe flank pain from 12 Oct 2026 onset (estimated date: 12 Oct 2026)", date="2026-10-12")
    c._fact("note", "treatment_history", "some medicines prescribed", "some medicines prescribed")
    c._fact("us", "imaging_finding", "right kidney normal in size", "Findings: right kidney normal in size.")
    c.plant("R01", "the ultrasound is dated 02 Oct, before the pain began on 12 Oct")
    c.plant("R06", "medicines are mentioned with no prescription")
    c.question_any = [["scan", "ultrasound", "dated"]]
    cases.append(c)

    # 15 Paediatrics: fever, temperature impossible, feeding red flag. Planted: R09, R06
    c = Case("SEVO-SYN-PAE-015", "paediatrics", "My son is 2 years old. He has had fever for three days and is not feeding well. The doctor gave syrup. I am very worried.")
    c.doc("note", "note", "Paediatric visit", ["Fictional case history: fever for three days; child is not feeding well.", "Plan: some medicines prescribed."], name="Baby A. Sen", when="2026-10-09")
    c.labs("lab", "Vitals", "2026-10-09", [("Temperature", 410, "C", 36.1, 37.5)], name="Baby A. Sen")
    c._fact("note", "symptom", "fever", "fever for three days")
    c._fact("note", "symptom", "not feeding well", "child is not feeding well")
    c._fact("note", "treatment_history", "some medicines prescribed", "some medicines prescribed")
    c.plant("R09", "a temperature of 410 C is printed")
    c.plant("R06", "syrup/medicines mentioned with no prescription")
    c.urgent = True
    c.question_any = [["prescription", "medicine"]]
    cases.append(c)

    # 16 Paediatrics: wrist fracture; views and report-vs-image date. Planted: R03, R04
    c = Case("SEVO-SYN-PAE-016", "paediatrics", "My daughter is 9. She fell and hurt her left wrist. The doctor said there is a crack. I want to know if it is healing.")
    c.doc("note", "note", "Paediatric orthopaedic note", ["Fictional case history: fall on 01 Oct 2026 with left wrist injury.", "Plan: cast for four weeks."], name="Tara N.", when="2026-10-03")
    c.doc("xr", "imaging_report", "Radiology Report", ["Left wrist radiographs, three views reported. Study date: 03 Oct 2026.", "Findings: undisplaced fracture of the distal radius."], name="Tara N.", when="2026-10-03")
    c.image("img", "xray", "IMG-001", ["X-RAY LEFT WRIST", "Name: Tara N.", "Date: 12-Oct-2026"], [("The image shows two X-ray views of the left wrist.", 0.8), ("The bone outline near the wrist appears interrupted.", 0.6)])
    c._fact("note", "history", "fall with left wrist injury", "fall on 01 Oct 2026 with left wrist injury", date="2026-10-01")
    c._fact("xr", "imaging_finding", "undisplaced fracture of the distal radius", "Findings: undisplaced fracture of the distal radius.")
    c.plant("R03", "the report lists three views and the image shows two")
    c.plant("R04", "the report is dated 03 Oct and the image 12 Oct")
    c.may += ["R06"]
    c.question_any = [["views", "image"]]
    cases.append(c)

    # 17 Dermatology: cream without prescription. Planted: R06, R10
    c = Case("SEVO-SYN-DER-017", "dermatology", "I am 25. I have a red itchy rash on my arm for two months. I use some creams. I want to know what it is.")
    c.doc("note", "note", "Dermatology note", ["Fictional case history: itchy red rash on the right forearm for two months.", "Plan: some creams prescribed."], name="J. Fernandes", when="2026-10-05")
    c.image("img", "skin", "IMG-001", ["SKIN PHOTO", "Name: J. Fernandes", "Date: 05-Oct-2026"], [("A red patch with a scaly surface appears on the forearm.", 0.6)])
    c._fact("note", "symptom", "itchy red rash", "itchy red rash on the right forearm for two months")
    c._fact("note", "treatment_history", "some creams prescribed", "some creams prescribed")
    c.plant("R06", "creams are mentioned with no prescription")
    c.question_any = [["prescription", "cream", "medicine"]]
    cases.append(c)

    # 18 Dermatology: psoriasis follow-up. Planted: R02, R12
    c = Case("SEVO-SYN-DER-018", "dermatology", "I have patches on my elbows and knees that keep coming back. I want to know if the treatment is working.")
    c.doc("note", "note", "Dermatology follow-up", ["Fictional case history: patches on elbows and knees for one year."], name="H. Kapoor", when="2026-10-02")
    c.labs("l1", "Blood count", "2026-10-02", [("Haemoglobin", 12.1, "g/dL", 12, 16)])
    c.labs("l2", "Blood count", "2026-10-02", [("Haemoglobin", 15.9, "g/dL", 12, 16)])
    c._fact("note", "symptom", "patches on elbows and knees", "patches on elbows and knees for one year")
    c.plant("R02", "one document carries a name and the lab reports carry none")
    c.plant("R12", "two haemoglobin results on 02 Oct disagree")
    c.may += ["R06"]
    c.question_any = [["haemoglobin", "which"]]
    cases.append(c)

    # 19 General: chest X-ray image vs report. Planted: R07, R04
    c = Case("SEVO-SYN-GEN-019", "general", "I am 49 and have had a cough for six weeks. The report says my lungs are clear but I am not sure. I want to understand.")
    c.doc("note", "note", "Medical note", ["Fictional case history: cough for six weeks.", "Plan: chest X-ray."], name="B. Singh", when="2026-10-06")
    c.doc("xr", "imaging_report", "Chest X-ray report", ["Chest X-ray PA view. Study date: 06 Oct 2026.", "Findings: No opacity. Lungs clear. Heart size normal."], name="B. Singh", when="2026-10-06")
    c.image("img", "xray", "IMG-001", ["CHEST X-RAY", "Name: B. Singh", "Date: 20-Sep-2026"], [("An opacity appears in the right lung zone.", 0.6), ("The heart outline appears normal in size.", 0.6)])
    c._fact("note", "symptom", "cough", "cough for six weeks")
    c._fact("xr", "imaging_finding", "No opacity. Lungs clear", "Findings: No opacity. Lungs clear.")
    c.plant("R07", "the image appears to show an opacity while the report says none")
    c.plant("R04", "the report is dated 06 Oct and the image 20 Sep")
    c.may += ["R06"]
    c.question_any = [["opacity", "image"]]
    cases.append(c)

    # 20 General: a mostly consistent case. Planted: R05 only
    c = Case("SEVO-SYN-GEN-020", "general", "I am 36 with back pain after lifting. My doctor advised a blood test. I want to understand the report.")
    c.doc("note", "note", "Medical note", ["Fictional case history: back pain after lifting on 05 Oct 2026.", "Plan: advised a blood test and rest."], name="C. Dsouza", when="2026-10-08")
    c._fact("note", "history", "back pain after lifting", "back pain after lifting on 05 Oct 2026", date="2026-10-05")
    c._fact("note", "recommendation", "advised a blood test", "advised a blood test and rest")
    c.plant("R05", "a blood test was advised and no result is present")
    c.question_any = [["blood test", "result"]]
    cases.append(c)
    return cases


def main() -> None:
    for c in build():
        c.write()
    print(f"wrote {len(build())} cases")


if __name__ == "__main__":
    main()
