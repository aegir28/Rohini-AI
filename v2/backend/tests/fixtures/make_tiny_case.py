"""Regenerates the tiny hand-made synthetic case and 3 sample skill packs. Run from v2/backend:
python tests/fixtures/make_tiny_case.py   (all data invented; carries SYNTHETIC-ROHINI-V2)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
from tests.pdfmaker import make_pdf  # noqa: E402

M = "SYNTHETIC-ROHINI-V2"
(HERE / "case_tiny" / "docs").mkdir(parents=True, exist_ok=True)
(HERE / "packs").mkdir(parents=True, exist_ok=True)

p1 = make_pdf([[f"Lab report 1 ({M})", "Date: 05/01/2024", "Hemoglobin  11.9 g/dL  12.0-15.5",
                "Potassium  4.4 mmol/L  3.5-5.1", "Creatinine  1.1 mg/dL  0.6-1.2", "HbA1c  7.4 %  4.0-5.6"]], title=M)
p2 = make_pdf([[f"Lab report 2 ({M})", "Date: 12/03/2024", "Hemoglobin  9.8 g/dL  12.0-15.5  L",
                "Potassium  5.4 mmol/L  3.5-5.1  H", "Creatinine  1.8 mg/dL  0.6-1.2  H", "HbA1c  8.2 %  4.0-5.6  H"],
               [f"Prescription ({M})", "Date: 12/03/2024", "Diagnosis: Type 2 diabetes mellitus",
                "Tab Metformin 500 mg BD", "Tab Telmisartan 40 mg once daily", "Tab Ibuprofen 400 mg SOS",
                "Allergy: Sulfa drugs"]], title=M)
(HERE / "case_tiny/docs/lab_jan.pdf").write_bytes(p1)
(HERE / "case_tiny/docs/lab_mar_and_rx.pdf").write_bytes(p2)
json.dump({"case_id": "tiny-001", "language": "en", "data_class": "synthetic",
           "user_text": "I feel tired for some time and my feet are swollen.", "goal": "Understand my reports",
           "answers": [{"question_key": "goal", "choice_ids": ["understand"], "text": ""}]},
          open(HERE / "case_tiny/case.json", "w"), indent=2)


def pack(did, name, scope, info, checklist, rel, irr, unc, trap):
    return {"domain_id": did, "name": name, "version": "0.1", "status": "unreviewed", "scope": scope,
            "not_in_scope": ["emergency care"], "expected_information": info, "checklist": checklist,
            "warning_signs": [], "approved_sources": [], "questions_template": ["What could explain {finding}?"],
            "tests": {"relevant": [{"facts": rel, "expected": "concern"}],
                      "irrelevant": [{"facts": irr, "expected": "cannot_tell"}],
                      "unclear": [{"facts": unc, "expected": "cannot_tell"}],
                      "trap": [{"facts": trap, "expected": "no_signal"}]}}


def lab(n, v, u, r):
    return {"name": n, "value": v, "unit": u, "ref_range": r, "kind": "lab_value"}


packs = [
    pack("nephrology", "Kidney (nephrology)", "kidney function results", ["creatinine", "potassium"],
         ["creatinine trend", "potassium level"], [lab("Creatinine", "1.8", "mg/dL", "0.6-1.2")],
         [lab("TSH", "2.0", "mIU/L", "0.4-4.0")], [], [lab("Creatinine", "0.9", "mg/dL", "0.6-1.2")]),
    pack("hematology", "Blood (hematology)", "blood count results", ["hemoglobin", "platelets"],
         ["hemoglobin level"], [lab("Hemoglobin", "9.8", "g/dL", "12.0-15.5")], [lab("Potassium", "4.4", "mmol/L", "3.5-5.1")],
         [], [lab("Hemoglobin", "13.5", "g/dL", "12.0-15.5")]),
    pack("medication_safety", "Medication safety", "medicine list review", ["medicine", "dose"],
         ["medicines with kidney warnings"], [lab("Creatinine", "1.8", "mg/dL", "0.6-1.2")], [], [],
         [lab("Creatinine", "0.9", "mg/dL", "0.6-1.2")]),
]
for p in packs:
    json.dump(p, open(HERE / "packs" / f"{p['domain_id']}.json", "w"), indent=2)
print("ok")
