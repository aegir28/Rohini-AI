"""Laboratory catalogue.

code -> dict(name, panel, unit, low, high, [low_f, high_f], si_unit, si_factor, dp, qual)
Reference ranges are ILLUSTRATIVE adult ranges typical of Indian laboratory printouts. Every synthetic report prints
its own range, and the printed range is authoritative for that document (real labs differ by method/population).
Paediatric/pregnancy ranges are printed per document when they differ (see PAED_RANGES).
"""

def L(name, panel, unit, low, high, si_unit=None, si_factor=None, dp=1, low_f=None, high_f=None, mod="lab"):
    return dict(name=name, panel=panel, unit=unit, low=low, high=high, si_unit=si_unit, si_factor=si_factor, dp=dp,
                low_f=low_f, high_f=high_f, qual=False, modality=mod)

def Q(name, panel, normal):
    return dict(name=name, panel=panel, unit=None, normal=normal, qual=True, modality="lab")

LABS = {
    # CBC
    "HB": L("Haemoglobin", "cbc", "g/dL", 13.0, 17.0, "g/L", 10, 1, 12.0, 15.0),
    "WBC": L("Total leucocyte count", "cbc", "x10^3/uL", 4.0, 11.0, "x10^9/L", 1, 1),
    "NEUT": L("Neutrophils", "cbc", "%", 40, 75, dp=0),
    "LYMPH": L("Lymphocytes", "cbc", "%", 20, 45, dp=0),
    "EOS": L("Eosinophils", "cbc", "%", 1, 6, dp=0),
    "PLT": L("Platelet count", "cbc", "x10^3/uL", 150, 450, "x10^9/L", 1, 0),
    "MCV": L("MCV", "cbc", "fL", 80, 100, dp=0),
    "HCT": L("Haematocrit (PCV)", "cbc", "%", 40, 50, dp=0, low_f=36, high_f=46),
    "RETIC": L("Reticulocyte count", "cbc", "%", 0.5, 2.5),
    "ESR": L("ESR", "inflammatory", "mm/hr", 0, 20, dp=0, low_f=0, high_f=30),
    "CRP": L("C-reactive protein", "inflammatory", "mg/L", 0, 5, dp=1),
    "PCT": L("Procalcitonin", "inflammatory", "ng/mL", 0, 0.5, dp=2),
    # KFT / electrolytes
    "UREA": L("Blood urea", "kft", "mg/dL", 15, 40, "mmol/L", 1 / 6.006, 0),
    "CREAT": L("Serum creatinine", "kft", "mg/dL", 0.7, 1.3, "umol/L", 88.4, 2, 0.6, 1.1),
    "EGFR": L("eGFR (CKD-EPI 2021)", "kft", "mL/min/1.73m2", 60, 200, dp=0),
    "NA": L("Sodium", "electrolytes", "mmol/L", 135, 145, dp=0),
    "K": L("Potassium", "electrolytes", "mmol/L", 3.5, 5.1, dp=1),
    "CL": L("Chloride", "electrolytes", "mmol/L", 98, 107, dp=0),
    "HCO3": L("Bicarbonate", "electrolytes", "mmol/L", 22, 29, dp=0),
    "CA": L("Calcium (total)", "electrolytes", "mg/dL", 8.6, 10.3, "mmol/L", 1 / 4.008, 1),
    "MG": L("Magnesium", "electrolytes", "mg/dL", 1.7, 2.2, dp=1),
    "PHOS": L("Phosphorus", "electrolytes", "mg/dL", 2.5, 4.5, dp=1),
    "URIC": L("Uric acid", "kft", "mg/dL", 3.4, 7.0, dp=1, low_f=2.4, high_f=6.0),
    "SOSM": L("Serum osmolality", "electrolytes", "mOsm/kg", 275, 295, dp=0),
    # glucose
    "GLU_F": L("Fasting plasma glucose", "glucose", "mg/dL", 70, 99, "mmol/L", 1 / 18.0, 0),
    "GLU_R": L("Random plasma glucose", "glucose", "mg/dL", 70, 140, "mmol/L", 1 / 18.0, 0),
    "HBA1C": L("HbA1c", "hba1c", "%", 4.0, 5.6, dp=1),
    "KETONE_B": L("Serum beta-hydroxybutyrate", "glucose", "mmol/L", 0, 0.6, dp=1),
    # LFT
    "TBIL": L("Total bilirubin", "lft", "mg/dL", 0.3, 1.2, "umol/L", 17.1, 1),
    "DBIL": L("Direct bilirubin", "lft", "mg/dL", 0.0, 0.3, "umol/L", 17.1, 1),
    "ALT": L("ALT (SGPT)", "lft", "U/L", 0, 40, dp=0),
    "AST": L("AST (SGOT)", "lft", "U/L", 0, 40, dp=0),
    "ALP": L("Alkaline phosphatase", "lft", "U/L", 40, 129, dp=0),
    "GGT": L("GGT", "lft", "U/L", 0, 60, dp=0),
    "ALB": L("Albumin", "lft", "g/dL", 3.5, 5.2, "g/L", 10, 1),
    "INR": L("INR", "coagulation", "ratio", 0.8, 1.2, dp=1),
    "APTT": L("aPTT", "coagulation", "s", 25, 35, dp=0),
    "FIBRINOGEN": L("Fibrinogen", "coagulation", "mg/dL", 200, 400, dp=0),
    "DDIMER": L("D-dimer", "coagulation", "ng/mL FEU", 0, 500, dp=0),
    "LIPASE": L("Lipase", "lft", "U/L", 13, 60, dp=0),
    "AMYLASE": L("Amylase", "lft", "U/L", 28, 100, dp=0),
    "AMMONIA": L("Ammonia", "lft", "umol/L", 11, 51, dp=0),
    "LDH": L("LDH", "other_lab", "U/L", 140, 280, dp=0),
    # cardiac
    "TROP_HS": L("hs-Troponin I", "cardiac_biomarker", "ng/L", 0, 26, dp=0),
    "NTPROBNP": L("NT-proBNP", "cardiac_biomarker", "pg/mL", 0, 125, dp=0),
    "CK": L("Creatine kinase", "cardiac_biomarker", "U/L", 39, 308, dp=0),
    # lipids
    "TC": L("Total cholesterol", "lipid", "mg/dL", 0, 200, "mmol/L", 1 / 38.67, 0),
    "LDL": L("LDL cholesterol", "lipid", "mg/dL", 0, 100, "mmol/L", 1 / 38.67, 0),
    "HDL": L("HDL cholesterol", "lipid", "mg/dL", 40, 200, "mmol/L", 1 / 38.67, 0),
    "TG": L("Triglycerides", "lipid", "mg/dL", 0, 150, "mmol/L", 1 / 88.57, 0),
    # thyroid / endocrine
    "TSH": L("TSH", "thyroid", "mIU/L", 0.4, 4.0, dp=2),
    "FT4": L("Free T4", "thyroid", "ng/dL", 0.8, 1.8, dp=2),
    "FT3": L("Free T3", "thyroid", "pg/mL", 2.3, 4.2, dp=1),
    "CORTISOL_AM": L("Cortisol (8 AM)", "hormonal", "ug/dL", 5, 23, dp=1),
    "PRL": L("Prolactin", "hormonal", "ng/mL", 4, 23, dp=0),
    "BHCG": L("Serum beta-hCG", "hormonal", "mIU/mL", 0, 5, dp=0),
    "PTH": L("Intact PTH", "hormonal", "pg/mL", 15, 65, dp=0),
    "VITD": L("25-OH vitamin D", "hormonal", "ng/mL", 30, 100, dp=0),
    "LH": L("LH", "hormonal", "mIU/mL", 2, 15, dp=1),
    "FSH": L("FSH", "hormonal", "mIU/mL", 2, 12, dp=1),
    "TESTO_F": L("Total testosterone (female)", "hormonal", "ng/dL", 15, 70, dp=0),
    "ALDO_RENIN": L("Aldosterone/renin ratio", "hormonal", "ng/dL per ng/mL/h", 0, 30, dp=0),
    # haematinics
    "FERRITIN": L("Ferritin", "other_lab", "ng/mL", 30, 400, dp=0, low_f=15, high_f=150),
    "B12": L("Vitamin B12", "other_lab", "pg/mL", 200, 900, dp=0),
    "FOLATE": L("Folate", "other_lab", "ng/mL", 4, 20, dp=1),
    # urine
    "UACR": L("Urine albumin/creatinine ratio", "urinalysis", "mg/g", 0, 30, dp=0),
    "UPCR": L("Urine protein/creatinine ratio", "urinalysis", "mg/mg", 0, 0.2, dp=1),
    "U_WBC": L("Urine pus cells", "urinalysis", "/hpf", 0, 5, dp=0),
    "U_RBC": L("Urine RBC", "urinalysis", "/hpf", 0, 2, dp=0),
    "U_PROT": Q("Urine protein (dipstick)", "urinalysis", "Nil"),
    "U_GLU": Q("Urine glucose (dipstick)", "urinalysis", "Nil"),
    "U_KET": Q("Urine ketones", "urinalysis", "Negative"),
    "U_NIT": Q("Urine nitrite", "urinalysis", "Negative"),
    # ABG / others
    "PH": L("pH (arterial)", "abg", "", 7.35, 7.45, dp=2),
    "PACO2": L("pCO2", "abg", "mmHg", 35, 45, dp=0),
    "PAO2": L("pO2", "abg", "mmHg", 80, 100, dp=0),
    "LACTATE": L("Lactate", "abg", "mmol/L", 0.5, 2.0, dp=1),
    "PSA": L("Total PSA", "tumour_marker", "ng/mL", 0, 4.0, dp=1),
    "CA125": L("CA-125", "tumour_marker", "U/mL", 0, 35, dp=0),
    "CEA": L("CEA", "tumour_marker", "ng/mL", 0, 5, dp=1),
    "AFP": L("Alpha-fetoprotein", "tumour_marker", "ng/mL", 0, 10, dp=1),
    "CSF_WBC": L("CSF cell count", "csf", "cells/uL", 0, 5, dp=0),
    "CSF_PROT": L("CSF protein", "csf", "mg/dL", 15, 45, dp=0),
    "CSF_GLU": L("CSF glucose", "csf", "mg/dL", 40, 70, dp=0),
    "CHE": L("Serum (pseudo)cholinesterase", "other_lab", "U/L", 4000, 12000, dp=0),
    "LITHIUM": L("Serum lithium (12-h trough)", "other_lab", "mmol/L", 0.6, 1.0, dp=2),
    "DIGOXIN": L("Serum digoxin", "other_lab", "ng/mL", 0.5, 2.0, dp=1),
    "PARACETAMOL_LVL": L("Serum paracetamol (4 h post-ingestion)", "other_lab", "mg/L", 0, 20, dp=0),
    "IGE": L("Total IgE", "autoimmune", "IU/mL", 0, 100, dp=0),
    "TTG_IGA": L("Anti-tTG IgA", "autoimmune", "U/mL", 0, 10, dp=0),
    "C3": L("Complement C3", "autoimmune", "mg/dL", 90, 180, dp=0),
    "IGG": L("Immunoglobulin G", "other_lab", "mg/dL", 700, 1600, dp=0),
    "IGA": L("Immunoglobulin A", "other_lab", "mg/dL", 70, 400, dp=0),
    "CD4": L("CD4 count", "other_lab", "cells/uL", 500, 1500, dp=0),
    # qualitative
    "NS1": Q("Dengue NS1 antigen", "serology", "Negative"),
    "DENGUE_IGM": Q("Dengue IgM", "serology", "Negative"),
    "MP_SMEAR": Q("Malaria parasite smear", "serology", "No parasites seen"),
    "MAL_RDT": Q("Malaria RDT (Pf/Pv)", "serology", "Negative"),
    "WIDAL": Q("Widal test", "serology", "Titres < 1:80"),
    "BLOOD_CX": Q("Blood culture", "culture", "No growth after 5 days"),
    "URINE_CX": Q("Urine culture", "culture", "No significant growth"),
    "SPUTUM_NAAT": Q("Sputum CBNAAT/Truenat MTB", "culture", "MTB not detected"),
    "HIV": Q("HIV 1/2 antibody", "serology", "Non-reactive"),
    "HBSAG": Q("HBsAg", "serology", "Non-reactive"),
    "ANTI_HCV": Q("Anti-HCV", "serology", "Non-reactive"),
    "HAV_IGM": Q("Anti-HAV IgM", "serology", "Non-reactive"),
    "HEV_IGM": Q("Anti-HEV IgM", "serology", "Non-reactive"),
    "SCRUB_IGM": Q("Scrub typhus IgM ELISA", "serology", "Negative"),
    "LEPTO_IGM": Q("Leptospira IgM", "serology", "Negative"),
    "ANA": Q("ANA (IIF)", "autoimmune", "Negative"),
    "DSDNA": Q("Anti-dsDNA", "autoimmune", "Negative"),
    "RF": Q("Rheumatoid factor", "autoimmune", "Negative"),
    "ANTI_CCP": Q("Anti-CCP", "autoimmune", "Negative"),
    "HLA_B27": Q("HLA-B27", "genetic", "Not detected"),
    "ANCA": Q("ANCA (PR3/MPO)", "autoimmune", "Negative"),
    "ACHR_AB": Q("Acetylcholine receptor antibody", "autoimmune", "Negative"),
    "H_PYLORI": Q("H. pylori stool antigen", "serology", "Negative"),
    "STOOL_OB": Q("Stool occult blood", "other_lab", "Negative"),
    "UPT": Q("Urine pregnancy test", "hormonal", "Negative"),
    "PERIPH_SMEAR": Q("Peripheral smear", "cbc", "Normocytic normochromic; no abnormal cells"),
    "HB_ELECTRO": Q("Hb HPLC", "genetic", "HbA 97%, HbA2 2.5%, HbF <1%"),
    "G6PD": Q("G6PD screen", "genetic", "Normal activity"),
    "SICKLE": Q("Sickling test", "genetic", "Negative"),
    "WBCT20": Q("20-minute whole blood clotting test", "coagulation", "Clotted"),
    "CSF_GRAM": Q("CSF Gram stain", "csf", "No organisms seen"),
    "THROAT_CX": Q("Throat swab culture", "culture", "Normal flora"),
    "GENETIC_PANEL": Q("Genetic test report", "genetic", "No pathogenic variant detected"),
    "KARYOTYPE": Q("Karyotype", "genetic", "46,XX or 46,XY normal"),
    "STOOL_RE": Q("Stool routine/microscopy", "other_lab", "No ova/cysts; no pus cells"),
    "VDRL": Q("VDRL/RPR", "serology", "Non-reactive"),
    "HISTO": Q("Histopathology", "histopathology", "No malignancy"),
    "PAP": Q("Pap smear / LBC", "cytology", "NILM"),
    "FNAC": Q("FNAC", "cytology", "Benign"),
}

# A small set of age-banded ranges used on paediatric printouts (illustrative).
PAED_RANGES = {
    ("HB", "neonate"): (14.0, 22.0), ("HB", "infant"): (10.5, 13.5), ("HB", "toddler"): (11.0, 14.0), ("HB", "child"): (11.5, 15.0),
    ("WBC", "neonate"): (9.0, 30.0), ("WBC", "infant"): (6.0, 17.5), ("WBC", "toddler"): (6.0, 17.0), ("WBC", "child"): (4.5, 13.5),
    ("CREAT", "neonate"): (0.3, 1.0), ("CREAT", "infant"): (0.2, 0.4), ("CREAT", "toddler"): (0.2, 0.4), ("CREAT", "child"): (0.3, 0.7),
    ("ALP", "child"): (100, 400), ("ALP", "toddler"): (100, 400), ("ALP", "infant"): (100, 450), ("ALP", "adolescent"): (100, 450),
}
PREG_RANGES = {("HB", "pregnant"): (11.0, 15.0), ("TSH", "pregnant"): (0.1, 3.0), ("ALP", "pregnant"): (40, 250), ("CREAT", "pregnant"): (0.4, 0.8)}

UNIT_CONVERSIONS = {k: (v["si_unit"], v["si_factor"]) for k, v in LABS.items() if v.get("si_unit")}

# Vital-sign normal ranges by population (HR, RR, SBP low, SBP high, temp C)
VITAL_NORMALS = {
    "neonate": dict(hr=(100, 180), rr=(40, 60), sbp=(60, 90)),
    "infant": dict(hr=(100, 160), rr=(30, 50), sbp=(70, 100)),
    "toddler": dict(hr=(90, 150), rr=(24, 40), sbp=(80, 110)),
    "child": dict(hr=(70, 120), rr=(18, 30), sbp=(85, 120)),
    "adolescent": dict(hr=(60, 100), rr=(12, 20), sbp=(90, 130)),
    "adult": dict(hr=(60, 100), rr=(12, 20), sbp=(90, 130)),
    "older_adult": dict(hr=(60, 100), rr=(12, 20), sbp=(100, 140)),
    "very_elderly": dict(hr=(60, 100), rr=(12, 20), sbp=(100, 150)),
}
