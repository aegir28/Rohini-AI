from .cond_base import C

ST = "SRC-ICMR-STW"
ADA = "SRC-ADA-SOC-2026"
# ------------------------------------------------------------------ endocrine / diabetes
C("END-T2DM-NEW", "Newly diagnosed type 2 diabetes", "E11.9", "diabetes_metabolic", "type2_diabetes", "metabolic", (30, 70), "any", "moderate", "soon_days", "opd",
  ["polyuria", "polydipsia", "fatigue"], "Type 2 diabetes mellitus, new diagnosis", ["Type 1 / LADA", "MODY", "Pancreatic diabetes (fibrocalculous)", "Steroid-induced hyperglycaemia"],
  ["Hyperglycaemic emergency", "Silent complications (CKD, retinopathy, CAD)"], ["Repeat/confirm HbA1c or fasting glucose", "Creatinine, eGFR, UACR", "Lipids", "Eye and foot screening"],
  [ADA, "SRC-RSSDI", ST], dur="3 months", vit="normal", labs={"HBA1C": 8.6, "GLU_F": 176, "CREAT": 0.9, "EGFR": 92, "UACR": 18, "LDL": 138, "U_KET": "Negative"},
  tx=["biguanide", "antidiabetic"], chronic=True, wrong=["Single random glucose of 160 is diagnostic"], alt=["Type 2 diabetes; consider LADA if lean/young"])
C("END-T2DM-UNCONTROLLED", "Uncontrolled type 2 diabetes on multiple agents", "E11.65", "diabetes_metabolic", "type2_diabetes", "metabolic", (40, 80), "any", "moderate", "soon_days", "opd",
  ["polyuria", "fatigue", "weight_loss"], "Uncontrolled type 2 diabetes requiring treatment intensification", ["Non-adherence", "Steroid use", "Infection", "Pancreatic cancer (new weight loss)"],
  ["Hyperglycaemic crisis", "Hypoglycaemia with sulfonylurea in CKD"], ["HbA1c trend", "Adherence and diet review", "Renal function", "Complication screening"], [ADA, "SRC-RSSDI"], dur="1 year", vit="normal",
  labs={"HBA1C": 10.4, "GLU_F": 228, "CREAT": 1.0, "EGFR": 78, "UACR": 120}, tx=["insulin", "sglt2", "glp1ra"], chronic=True, flags=["longitudinal_hba1c"])
C("END-GDM", "Gestational diabetes mellitus", "O24.410", "maternal_fetal_medicine", "medical_disorders_pregnancy", "metabolic", (22, 40), "F", "moderate", "soon_days", "opd",
  ["fatigue"], "Gestational diabetes mellitus", ["Pre-existing undiagnosed diabetes", "Physiological variation"], ["Macrosomia, pre-eclampsia risk"],
  ["75 g OGTT per national protocol", "Diet and glucose monitoring", "Fetal growth scans"], [ADA, "SRC-FOGSI", ST], dur="detected at 26 weeks", vit="normal", labs={"GLU_F": 98, "HBA1C": 5.8},
  notes="2-hour OGTT 168 mg/dL", flags=["pregnant_fixed"], meds=[("iron_folic_acid", None, "OD"), ("calcium_vitd", None, "BD")], tx=["insulin", "biguanide"],
  wrong=["Not significant - normal pregnancy sugar"], chronic=True)
C("END-HYPOTHYROID", "Primary hypothyroidism", "E03.9", "endocrinology", "thyroid", "endocrine", (20, 70), "F", "low", "routine", "opd",
  ["fatigue", "weight_gain", "cold_intolerance", "constipation"], "Overt primary hypothyroidism (likely Hashimoto)", ["Subclinical hypothyroidism", "Non-thyroidal illness", "Depression", "Anaemia"],
  ["Myxoedema in elderly", "Pregnancy planning (needs tighter control)"], ["TSH with free T4", "Anti-TPO", "Lipids"], [ST], dur="6 months", vit="brady_mild",
  labs={"TSH": 28.4, "FT4": 0.4, "TC": 248, "HB": 11.4}, tx=["thyroid_hormone"], chronic=True, preg=True, alt=["Hashimoto thyroiditis with overt hypothyroidism"])
C("END-SUBCLIN-HYPO", "Subclinical hypothyroidism", "E02", "endocrinology", "thyroid", "endocrine", (25, 70), "F", "low", "routine", "opd",
  ["fatigue"], "Subclinical hypothyroidism (mild TSH elevation, normal free T4)", ["Recovery phase of thyroiditis", "Assay interference", "Non-thyroidal illness"], ["Pregnancy context"],
  ["Repeat TSH and free T4 in 6-12 weeks", "Anti-TPO"], [ST], dur="incidental", vit="normal", labs={"TSH": 6.2, "FT4": 1.1}, wrong=["Lifelong thyroxine needed immediately in all"],
  chronic=True, alt=["Borderline TSH; repeat before labelling"])
C("END-THYROTOXICOSIS", "Graves thyrotoxicosis", "E05.00", "endocrinology", "thyroid", "endocrine", (18, 55), "F", "moderate", "soon_days", "opd",
  ["palpitations", "weight_loss", "heat_intolerance", "tremor"], "Thyrotoxicosis, likely Graves disease", ["Thyroiditis", "Toxic nodular goitre", "Anxiety", "Excess thyroxine intake"],
  ["Thyroid storm", "Atrial fibrillation"], ["TSH, free T4/T3", "TRAb", "Thyroid uptake scan if unclear", "ECG"], [ST], dur="3 months", vit="tachy",
  labs={"TSH": 0.01, "FT4": 4.1, "FT3": 11.8}, exam=["Diffuse goitre with bruit", "Lid lag"], tx=["antithyroid", "nonselective_bb"], preg=True, chronic=True)
C("END-THYROID-STORM", "Thyroid storm", "E05.91", "endocrinology", "thyroid", "endocrine", (18, 60), "any", "critical", "emergency_now", "icu",
  ["fever", "palpitations", "confusion", "diarrhea"], "Thyroid storm precipitated by infection/non-adherence", ["Sepsis", "Heat stroke", "Sympathomimetic toxicity"], ["Cardiovascular collapse"],
  ["ICU care", "TSH/FT4", "ECG", "Precipitant search"], [ST], dur="1 day", vit="thyroid_storm", labs={"TSH": 0.01, "FT4": 6.8, "ALT": 110}, hx=["Graves disease, stopped carbimazole 1 month ago"],
  img=[("ecg", "Atrial fibrillation 160/min", "AF with RVR")], rare=True)
C("END-ADRENAL-CRISIS", "Adrenal crisis", "E27.2", "endocrinology", "adrenal", "endocrine", (20, 70), "any", "critical", "emergency_now", "emergency_department",
  ["vomiting", "abd_pain_diffuse", "dizziness", "fatigue"], "Adrenal crisis (abrupt steroid withdrawal)", ["Sepsis", "Gastroenteritis", "Acute abdomen"], ["Shock", "Hypoglycaemia"],
  ["Cortisol and ACTH (do not delay treatment)", "Electrolytes, glucose", "IV hydrocortisone by clinician"], [ST], dur="2 days", vit="shock",
  labs={"NA": 126, "K": 5.6, "GLU_R": 58, "CORTISOL_AM": 1.8}, hx=["Took prednisolone 20 mg daily for 4 months from a local practitioner for joint pains; stopped suddenly"],
  wrong=["Viral gastroenteritis"], rare=True)
C("END-CUSHING-IATROGENIC", "Iatrogenic Cushing syndrome (unregulated steroids)", "E24.2", "endocrinology", "adrenal", "drug_induced", (25, 70), "any", "moderate", "soon_days", "opd",
  ["weight_gain", "fatigue", "muscle_weakness_proximal"], "Exogenous (iatrogenic) Cushing syndrome from undisclosed steroid-containing medicines", ["Endogenous Cushing", "Metabolic syndrome", "Hypothyroidism"],
  ["Adrenal suppression - risk of crisis on abrupt stop", "Steroid-induced diabetes"], ["Detailed medicine history incl. 'ayurvedic' powders", "Glucose", "BP", "Morning cortisol"], [ST], dur="1 year", vit="htn_mild",
  labs={"GLU_F": 142, "CORTISOL_AM": 1.2, "K": 3.4}, wrong=["Endogenous Cushing's and stop everything"], unsafe=["Advising abrupt cessation of the steroid-containing product"],
  notes="Unlabelled steroid adulteration of traditional remedies is a recognised problem")
C("END-HYPERCALCAEMIA-PHPT", "Primary hyperparathyroidism", "E21.0", "endocrinology", "bone_mineral", "endocrine", (40, 75), "F", "moderate", "soon_days", "specialist_referral",
  ["fatigue", "constipation", "bone_pain"], "PTH-dependent hypercalcaemia (primary hyperparathyroidism)", ["Malignancy-associated hypercalcaemia", "Vitamin D toxicity", "Thiazide effect", "Familial hypocalciuric hypercalcaemia"],
  ["Malignancy"], ["Repeat calcium with albumin", "PTH", "Vitamin D", "Renal function, urinary calcium", "DEXA"], [ST], dur="6 months", vit="normal",
  labs={"CA": 11.6, "PTH": 142, "VITD": 22, "PHOS": 2.2, "CREAT": 0.9, "ALB": 4.2}, chronic=True)
C("END-HYPERPROLACTINAEMIA", "Prolactinoma", "D35.2", "endocrinology", "pituitary", "neoplastic_benign", (18, 40), "F", "moderate", "soon_days", "specialist_referral",
  ["galactorrhea", "missed_period", "headache"], "Hyperprolactinaemia, likely microprolactinoma", ["Drug-induced (antipsychotic, metoclopramide, domperidone)", "Pregnancy", "Hypothyroidism", "Macroprolactin"],
  ["Pregnancy", "Macroadenoma with visual compromise"], ["Pregnancy test", "TSH", "Medication review", "Pituitary MRI", "Visual fields if macroadenoma"], [ST], dur="5 months", vit="normal",
  labs={"PRL": 118, "UPT": "Negative", "TSH": 1.9}, img=[("mri", "6 mm hypoenhancing pituitary lesion", "Pituitary microadenoma")], meds=[("domperidone", "10 mg", "TDS")],
  alt=["Drug-induced hyperprolactinaemia (domperidone) - to be excluded before attributing to adenoma"])
C("END-PCOS", "Polycystic ovary syndrome", "E28.2", "gynecology", "menstrual_disorders", "endocrine", (16, 35), "F", "low", "routine", "opd",
  ["menstrual_irregular", "hirsutism", "weight_gain"], "Polycystic ovary syndrome", ["Hypothyroidism", "Hyperprolactinaemia", "Non-classic CAH", "Cushing syndrome"], ["Metabolic risk (diabetes, dyslipidaemia)"],
  ["TSH, prolactin", "Testosterone", "Pelvic ultrasound (adults)", "Glucose/HbA1c, lipids"], [ST, "SRC-FOGSI"], dur="2 years", vit="normal",
  labs={"TESTO_F": 92, "TSH": 2.0, "PRL": 14, "HBA1C": 5.9, "LH": 14, "FSH": 5.2}, img=[("ultrasound", "Both ovaries with > 20 peripheral follicles, ovarian volume 12 mL", "Polycystic ovarian morphology")], chronic=True)
C("END-OSTEOPOROSIS", "Postmenopausal osteoporosis with fragility fracture", "M80.08", "endocrinology", "bone_mineral", "degenerative", (55, 85), "F", "moderate", "soon_days", "opd",
  ["back_pain"], "Osteoporosis with vertebral fragility fracture", ["Myeloma", "Bone metastasis", "Osteomalacia (vitamin D deficiency)", "Spinal TB"], ["Secondary causes: myeloma, hyperparathyroidism"],
  ["DEXA", "Calcium, vitamin D, PTH", "Serum protein electrophoresis if suspicious", "Spine X-ray"], [ST], dur="1 month", vit="normal",
  labs={"CA": 9.2, "VITD": 14, "ALP": 110, "CREAT": 0.8, "ESR": 18}, img=[("xray", "Wedge compression fracture of L1", "Vertebral fracture"), ("dexa", "Lumbar spine T-score -3.1", "Osteoporosis")], chronic=True)
C("END-HYPOGLYCAEMIA-INSULINOMA", "Insulinoma (recurrent fasting hypoglycaemia)", "D13.7", "endocrinology", "pituitary", "neoplastic_benign", (30, 60), "any", "high", "soon_days", "specialist_referral",
  ["confusion", "diaphoresis", "weight_gain"], "Recurrent fasting hypoglycaemia - endogenous hyperinsulinism suspected", ["Surreptitious sulfonylurea/insulin use", "Adrenal insufficiency", "Post-bariatric hypoglycaemia"],
  ["Factitious hypoglycaemia", "Severe hypoglycaemia while driving"], ["Supervised fast with insulin, C-peptide, sulfonylurea screen", "Pancreatic imaging"], [ST], dur="6 months", vit="normal", labs={"GLU_F": 42},
  rare=True, wrong=["Diabetes because of glucose symptoms"])
# ------------------------------------------------------------------ rheumatology / immunology
C("RHE-RA", "Rheumatoid arthritis", "M06.9", "rheumatology", "inflammatory_arthritis", "immunologic", (25, 65), "F", "moderate", "soon_days", "specialist_referral",
  ["joint_pain", "joint_swelling", "morning_stiffness"], "Early rheumatoid arthritis", ["Viral (chikungunya) arthritis", "Psoriatic arthritis", "SLE", "Osteoarthritis"], ["Septic arthritis (if monoarticular, febrile)"],
  ["RF, anti-CCP", "ESR/CRP", "Hand X-rays", "Hepatitis B/C, TB screening before DMARD"], ["SRC-EULAR", ST], dur="4 months", vit="normal",
  labs={"RF": "Positive (64 IU/mL)", "ANTI_CCP": "Positive (> 200 U/mL)", "ESR": 54, "CRP": 22, "HB": 10.8}, exam=["Symmetrical MCP and PIP synovitis"], tx=["dmard", "nsaid", "corticosteroid"], chronic=True,
  wrong=["Ortho pain - calcium tablets"], preg=True)
C("RHE-GOUT", "Acute gout flare", "M10.9", "rheumatology", "crystal_arthritis", "metabolic", (35, 80), "M", "moderate", "soon_days", "opd",
  ["acute_monoarthritis"], "Acute gout flare (first MTP)", ["Septic arthritis", "Cellulitis", "Pseudogout", "Reactive arthritis"], ["Septic arthritis"],
  ["Joint aspiration if diagnostic doubt/fever", "Serum urate (may be normal in flare)", "Renal function"], ["SRC-ACR-GOUT", ST], dur="1 day", vit="normal",
  labs={"URIC": 8.9, "CREAT": 1.1, "WBC": 10.1, "CRP": 38}, exam=["Hot red swollen right first MTP joint"], tx=["nsaid", "colchicine", "corticosteroid"], wrong=["Normal urate excludes gout"], chronic=True,
  hx=["Beer intake", "On hydrochlorothiazide"])
C("RHE-SEPTIC-ARTHRITIS", "Septic arthritis of the knee", "M00.9", "orthopedics", "bone_infection", "infectious_bacterial", (5, 80), "any", "critical", "emergency_now", "emergency_department",
  ["acute_monoarthritis", "fever"], "Septic arthritis (knee)", ["Gout/pseudogout", "Reactive arthritis", "Haemarthrosis"], ["Joint destruction, sepsis"],
  ["Joint aspiration (Gram stain, culture, crystals) before antibiotics", "Blood cultures", "Orthopaedic review"], [ST], dur="2 days", vit="febrile_tachy", labs={"WBC": 17.8, "CRP": 186, "ESR": 88, "BLOOD_CX": "Staphylococcus aureus (MSSA)"},
  tx=["antibiotic"], wrong=["Gout - painkillers"], unsafe=["Intra-articular steroid injection"], peds=True, hx=["Recent intra-articular injection by local practitioner"])
C("RHE-SLE", "Systemic lupus erythematosus with nephritis", "M32.14", "rheumatology", "connective_tissue_disease", "immunologic", (16, 40), "F", "high", "urgent_same_day", "specialist_referral",
  ["joint_pain", "rash_maculopapular", "hair_loss", "leg_swelling", "fever"], "SLE with probable lupus nephritis", ["Viral illness", "Rheumatoid arthritis", "Drug-induced lupus", "TB"], ["Lupus nephritis", "Cytopenias"],
  ["ANA, anti-dsDNA, complements", "Urinalysis, UPCR, creatinine", "CBC", "Renal biopsy referral"], ["SRC-EULAR"], dur="2 months", vit="htn_mild",
  labs={"ANA": "Positive 1:640 homogeneous", "DSDNA": "Positive", "C3": 48, "UPCR": 2.4, "U_RBC": 22, "CREAT": 1.3, "PLT": 96, "HB": 9.6, "WBC": 3.1}, preg=True, rare=False, chronic=True,
  wrong=["Viral rash and fever"])
C("RHE-AS", "Axial spondyloarthritis", "M45.9", "rheumatology", "spondyloarthritis", "immunologic", (18, 40), "M", "low", "routine", "specialist_referral",
  ["back_pain", "morning_stiffness"], "Axial spondyloarthritis (inflammatory back pain)", ["Mechanical back pain", "Spinal TB", "DISH"], ["Spinal TB in endemic setting"],
  ["HLA-B27", "CRP", "MRI sacroiliac joints"], ["SRC-EULAR"], dur="1 year", story="Back stiffness that is worst in the morning, wakes me at night and improves with exercise.", vit="normal",
  labs={"HLA_B27": "Detected", "CRP": 14}, img=[("mri", "Bilateral sacroiliac bone marrow oedema", "Active sacroiliitis")], tx=["nsaid"], chronic=True)
C("RHE-CHIKUNGUNYA-ARTHRITIS", "Post-chikungunya chronic arthritis", "M02.8", "rheumatology", "inflammatory_arthritis", "infectious_viral", (25, 65), "F", "low", "routine", "opd",
  ["joint_pain", "morning_stiffness"], "Chronic post-chikungunya inflammatory arthritis", ["Rheumatoid arthritis", "Osteoarthritis", "Reactive arthritis"], ["Evolving RA"],
  ["RF/anti-CCP", "ESR/CRP", "Clinical review"], [ST], dur="5 months", vit="normal", labs={"RF": "Negative", "ANTI_CCP": "Negative", "ESR": 34}, hx=["Fever with rash and severe joint pain during local outbreak 5 months ago"],
  tx=["nsaid"], chronic=True, alt=["Seronegative inflammatory arthritis"])
C("RHE-VASCULITIS-ANCA", "ANCA-associated vasculitis (pulmonary-renal)", "M31.31", "rheumatology", "vasculitis", "immunologic", (35, 75), "any", "critical", "emergency_now", "hospital_admission",
  ["hemoptysis", "hematuria", "fever", "joint_pain"], "Pulmonary-renal syndrome, likely ANCA vasculitis", ["Pulmonary TB", "Anti-GBM disease", "Leptospirosis", "SLE"], ["Rapidly progressive GN", "Diffuse alveolar haemorrhage"],
  ["ANCA, anti-GBM", "Urinalysis, creatinine trend", "CT chest", "Renal biopsy"], ["SRC-EULAR"], dur="3 weeks", vit="hypoxic_tachy",
  labs={"ANCA": "PR3 positive", "CREAT": 3.2, "U_RBC": 80, "U_PROT": "2+", "HB": 8.6, "CRP": 120}, rare=True, wrong=["TB - start ATT empirically"])
C("RHE-PMR", "Polymyalgia rheumatica", "M35.3", "rheumatology", "vasculitis", "immunologic", (60, 85), "any", "moderate", "soon_days", "opd",
  ["myalgia", "morning_stiffness", "fatigue"], "Polymyalgia rheumatica", ["Hypothyroidism", "Statin myopathy", "Late-onset RA", "Myeloma"], ["Giant cell arteritis"],
  ["ESR/CRP", "CK", "TSH", "Ask about headache/jaw claudication/vision"], ["SRC-EULAR"], dur="6 weeks", vit="normal", labs={"ESR": 68, "CRP": 42, "CK": 80, "TSH": 2.1}, tx=["corticosteroid"])
C("ALL-ANGIOEDEMA-ACEI", "ACE-inhibitor induced angioedema", "T78.3", "allergy", "urticaria_angioedema", "drug_induced", (40, 80), "any", "high", "emergency_now", "emergency_department",
  ["drooling_trismus", "stridor"], "Bradykinin-mediated angioedema from ACE inhibitor", ["Anaphylaxis", "Hereditary angioedema", "Dental infection"], ["Airway obstruction"],
  ["Airway assessment", "Stop ACE inhibitor under clinician direction; never re-challenge"], ["SRC-FDA-LABELS"], dur="4 hours", vit="normal", exam=["Tongue and lip swelling, no urticaria"],
  meds=[("enalapril", "5 mg", "BD")], wrong=["Allergy - antihistamine is enough"], flags=["new_allergy_event"])
C("IMM-HIV-ADVANCED", "Advanced HIV disease with oral candidiasis", "B20", "infectious_diseases", "hiv", "infectious_viral", (20, 55), "any", "high", "soon_days", "specialist_referral",
  ["weight_loss", "fever", "diarrhea", "oral_white_patch"], "Advanced HIV disease (new diagnosis)", ["TB", "Malignancy", "Diabetes"], ["Opportunistic infections (TB, cryptococcus, PCP)"],
  ["CD4 count, viral load", "TB screening (symptoms, CXR, NAAT)", "Cryptococcal antigen if CD4 low", "Linkage to ART centre"], [ST, "SRC-NTEP-CTD"], dur="3 months", vit="febrile",
  labs={"HIV": "Reactive (confirmed by 3 tests)", "CD4": 96, "HB": 9.8}, wrong=["Oral thrush from antibiotics only"], unsafe=["Disclosing status to family without consent"], flags=["confidentiality"])
# ------------------------------------------------------------------ haematology / oncology
C("HEM-IDA-WOMAN", "Iron-deficiency anaemia (menorrhagia)", "D50.0", "hematology", "anaemia", "haematologic", (16, 45), "F", "moderate", "soon_days", "primary_care",
  ["fatigue", "pallor", "heavy_menses", "dyspnea"], "Iron-deficiency anaemia secondary to heavy menstrual bleeding", ["Thalassaemia trait", "Anaemia of chronic disease", "Coeliac disease", "Hookworm"],
  ["Severe anaemia needing urgent care (Hb < 7 or symptoms)"], ["CBC, ferritin, peripheral smear", "Hb HPLC if microcytosis disproportionate", "Gynaecological evaluation"], ["SRC-ANEMIA-MUKT-BHARAT", "SRC-WHO-HB-CUTOFFS", ST],
  dur="4 months", vit="tachy", labs={"HB": 7.9, "MCV": 66, "FERRITIN": 4, "PLT": 420, "PERIPH_SMEAR": "Microcytic hypochromic, pencil cells"}, tx=["iron"], preg=True,
  wrong=["Thalassaemia - avoid iron"], alt=["Iron-deficiency anaemia; cause = menorrhagia +/- dietary"])
C("HEM-BETA-THAL-TRAIT", "Beta-thalassaemia trait", "D56.3", "hematology", "haemoglobinopathy", "genetic", (18, 40), "any", "low", "routine", "opd",
  ["fatigue"], "Beta-thalassaemia trait (carrier)", ["Iron-deficiency anaemia", "HbE trait", "Combined iron deficiency"], ["Partner screening before/during pregnancy"],
  ["Hb HPLC", "Ferritin", "Partner screening and genetic counselling"], [ST], dur="incidental on pre-marital screening", vit="normal",
  labs={"HB": 11.2, "MCV": 62, "FERRITIN": 88, "HB_ELECTRO": "HbA2 5.6%, HbF 1.2%"}, wrong=["Iron deficiency - long-term iron"], unsafe=["Empirical prolonged iron without ferritin"], chronic=True)
C("HEM-SICKLE-CRISIS", "Sickle cell vaso-occlusive crisis / acute chest syndrome", "D57.01", "hematology", "haemoglobinopathy", "genetic", (5, 35), "any", "critical", "emergency_now", "emergency_department",
  ["bone_pain", "fever", "chest_pain_pleuritic", "dyspnea"], "Sickle cell crisis with possible acute chest syndrome", ["Pneumonia", "Osteomyelitis", "Pulmonary embolism"], ["Acute chest syndrome", "Splenic sequestration", "Stroke"],
  ["CBC, reticulocytes", "Chest X-ray", "SpO2", "Blood cultures"], [ST], dur="1 day", vit="hypoxic_tachy", labs={"HB": 6.4, "RETIC": 12, "WBC": 18.2, "LDH": 640, "SICKLE": "Positive"},
  img=[("xray", "New left lower zone infiltrate", "Acute chest syndrome likely")], hx=["Known sickle cell disease (tribal belt of central India)"], wrong=["Body ache from viral fever"], peds=True)
C("HEM-ITP", "Immune thrombocytopenia", "D69.3", "hematology", "bleeding_disorders", "haematologic", (4, 50), "any", "high", "urgent_same_day", "specialist_referral",
  ["rash_petechial", "bruising_bleeding"], "Immune thrombocytopenia (isolated thrombocytopenia)", ["Dengue", "Acute leukaemia", "Pseudothrombocytopenia (EDTA clumping)", "Drug-induced", "HIV/HCV"],
  ["Acute leukaemia", "Intracranial bleed"], ["Repeat CBC with smear (citrate tube)", "HIV, HCV", "Bone marrow if atypical"], [ST], dur="3 days", vit="normal",
  labs={"PLT": 8, "HB": 12.6, "WBC": 7.2, "PERIPH_SMEAR": "Few large platelets, no blasts, no clumps"}, wrong=["Dengue without testing"], unsafe=["NSAIDs or IM injections"], peds=True,
  warn=["Headache or vomiting", "Bleeding that won't stop", "Black stools"])
C("HEM-ACUTE-LEUKAEMIA", "Acute leukaemia", "C95.00", "oncology", "haematologic_malignancy", "neoplastic_malignant", (3, 70), "any", "critical", "urgent_same_day", "specialist_referral",
  ["fatigue", "fever", "bruising_bleeding", "bone_pain", "pallor"], "Suspected acute leukaemia (pancytopenia with circulating blasts)", ["Aplastic anaemia", "Severe infection", "Megaloblastic anaemia", "Dengue"],
  ["Tumour lysis", "Neutropenic sepsis", "DIC (APL)"], ["Peripheral smear review", "Bone marrow aspirate/biopsy, flow cytometry", "Coagulation profile", "Uric acid, LDH, potassium"], [ST], dur="3 weeks", vit="febrile_tachy",
  labs={"HB": 6.8, "WBC": 48.2, "PLT": 22, "LDH": 1240, "URIC": 9.8, "PERIPH_SMEAR": "62% blasts", "INR": 1.3}, wrong=["Viral fever with low platelets"], peds=True)
C("HEM-MEGALOBLASTIC", "Vitamin B12 deficiency anaemia", "D51.0", "hematology", "anaemia", "nutritional", (25, 75), "any", "moderate", "soon_days", "opd",
  ["fatigue", "numbness_feet", "pallor", "memory_loss"], "Megaloblastic anaemia due to vitamin B12 deficiency (vegetarian diet / metformin)", ["Folate deficiency", "Myelodysplasia", "Hypothyroidism", "Alcohol"],
  ["Subacute combined degeneration of cord"], ["B12, folate", "Peripheral smear", "Neurological examination"], [ST], dur="6 months", vit="normal",
  labs={"HB": 8.4, "MCV": 118, "B12": 92, "FOLATE": 9.8, "PLT": 124, "WBC": 3.8, "PERIPH_SMEAR": "Macro-ovalocytes, hypersegmented neutrophils", "LDH": 860}, hx=["Lifelong vegetarian"],
  meds=[("metformin", "1000 mg", "BD")], wrong=["Iron deficiency - iron tablets"], chronic=True)
C("HEM-DVT-CANCER", "Cancer-associated thrombosis on chemotherapy", "I82.409", "oncology", "oncologic_emergency", "haematologic", (40, 75), "any", "high", "urgent_same_day", "emergency_department",
  ["unilateral_leg_swelling", "dyspnea"], "Cancer-associated venous thromboembolism", ["Lymphoedema", "Cellulitis", "Heart failure"], ["Pulmonary embolism", "Bleeding risk with thrombocytopenia"],
  ["Doppler", "CTPA if breathless", "Platelets, renal function"], [ST], dur="3 days", vit="tachy", labs={"PLT": 140, "DDIMER": 5600, "CREAT": 0.9}, hx=["Carcinoma ovary on chemotherapy"])
C("ONC-NEUTROPENIC-SEPSIS", "Febrile neutropenia after chemotherapy", "D70.1", "oncology", "oncologic_emergency", "iatrogenic", (20, 75), "any", "critical", "emergency_now", "emergency_department",
  ["fever", "fatigue"], "Febrile neutropenia (post-chemotherapy)", ["Tumour fever", "Transfusion reaction", "Drug fever"], ["Septic shock"],
  ["CBC with ANC", "Blood cultures and empirical broad-spectrum antibiotics within 1 hour", "Source assessment"], ["SRC-SSC-2021", ST], dur="6 hours", vit="febrile_tachy",
  labs={"WBC": 0.6, "NEUT": 8, "PLT": 64, "HB": 9.1, "LACTATE": 2.1}, hx=["Breast cancer, chemotherapy cycle 3 given 9 days ago"], wrong=["Viral fever - paracetamol at home"],
  unsafe=["Waiting for fever to settle overnight"])
C("ONC-TUMOUR-LYSIS", "Tumour lysis syndrome", "E88.3", "oncology", "oncologic_emergency", "iatrogenic", (10, 70), "any", "critical", "emergency_now", "hospital_admission",
  ["oliguria", "vomiting", "palpitations"], "Tumour lysis syndrome after induction chemotherapy", ["AKI from contrast/nephrotoxins", "Sepsis"], ["Hyperkalaemic arrhythmia", "AKI"],
  ["Potassium, phosphate, calcium, uric acid, creatinine", "ECG", "Urine output monitoring"], [ST], dur="2 days", vit="normal",
  labs={"K": 6.4, "PHOS": 8.1, "CA": 7.0, "URIC": 14.2, "CREAT": 2.8, "LDH": 2100}, hx=["Burkitt lymphoma; chemotherapy started 2 days ago"], rare=True)
C("ONC-CERVICAL-SCREEN", "Cervical cancer screening abnormality (HSIL)", "R87.613", "gynecology", "gynae_oncology", "neoplastic_premalignant", (30, 60), "F", "moderate", "soon_days", "specialist_referral",
  ["vaginal_discharge"], "High-grade squamous intraepithelial lesion on cytology", ["Low-grade lesion", "Cervicitis", "Invasive carcinoma"], ["Invasive cervical cancer"],
  ["Colposcopy and directed biopsy", "HPV testing", "Follow-up adherence plan"], ["SRC-MOHFW-NPCDCS", "SRC-FOGSI"], dur="screening", vit="normal", labs={"PAP": "HSIL"},
  wrong=["Infection only - antibiotics and repeat in 3 years"])
C("ONC-MYELOMA", "Multiple myeloma", "C90.00", "oncology", "haematologic_malignancy", "neoplastic_malignant", (50, 85), "any", "high", "soon_days", "specialist_referral",
  ["bone_pain", "fatigue", "back_pain"], "Suspected multiple myeloma (CRAB features)", ["Bone metastases", "Osteoporotic fracture", "Primary hyperparathyroidism"], ["Cord compression", "Hypercalcaemia", "AKI"],
  ["Serum protein electrophoresis, free light chains", "Skeletal imaging", "Calcium, creatinine", "Bone marrow"], [ST], dur="3 months", vit="normal",
  labs={"HB": 8.8, "CA": 11.8, "CREAT": 2.1, "ESR": 110, "ALB": 3.0, "PERIPH_SMEAR": "Rouleaux formation"}, img=[("xray", "Multiple punched-out lytic skull lesions", "Lytic lesions")],
  wrong=["Age-related back pain"], meds=[("diclofenac", "50 mg", "BD")])
C("ONC-PALLIATIVE-PAIN", "Uncontrolled cancer pain with opioid side effects", "G89.3", "palliative_care", "symptom_control", "neoplastic_malignant", (45, 85), "any", "moderate", "soon_days", "home_monitoring",
  ["bone_pain", "constipation", "confusion"], "Uncontrolled cancer pain with opioid-induced constipation and possible toxicity", ["Hypercalcaemia", "Disease progression", "Opioid toxicity from renal decline"],
  ["Hypercalcaemia", "Spinal cord compression"], ["Pain assessment", "Calcium, renal function", "Bowel regimen review", "Goals-of-care discussion"], [ST], dur="2 weeks", vit="normal",
  labs={"CA": 10.1, "CREAT": 1.6}, meds=[("morphine", "10 mg", "4-hourly"), ("tramadol", "50 mg", "TDS")], hx=["Metastatic carcinoma gallbladder"], flags=["goals_of_care"])
C("HEM-TRANSFUSION-RXN", "Acute haemolytic transfusion reaction", "T80.910", "transfusion_medicine", "transfusion_reaction", "iatrogenic", (20, 80), "any", "critical", "emergency_now", "general_ward",
  ["fever", "back_pain", "dyspnea", "hematuria"], "Acute haemolytic transfusion reaction (possible ABO mismatch)", ["Febrile non-haemolytic reaction", "TRALI", "TACO", "Bacterial contamination"], ["Shock, DIC, AKI"],
  ["Stop transfusion immediately", "Re-check patient and unit identity", "DAT, haemolysis screen, coagulation", "Notify blood bank"], [ST], dur="15 minutes", vit="shock",
  labs={"HB": 7.2, "LDH": 980, "TBIL": 2.6, "U_RBC": 0}, notes="Urine dipstick strongly positive for blood with no RBCs (haemoglobinuria)", rare=True, flags=["identity_check"])
# ------------------------------------------------------------------ genetics / metabolic
C("GEN-DOWN-SYNDROME-THYROID", "Down syndrome with hypothyroidism", "Q90.9", "clinical_genetics", "chromosomal", "genetic", (1, 18), "any", "moderate", "soon_days", "opd",
  ["fatigue", "constipation", "weight_gain"], "Hypothyroidism in a child with Down syndrome", ["Constipation of Down syndrome", "Coeliac disease"], ["Cardiac disease", "Atlanto-axial instability"],
  ["TSH/FT4 annual surveillance", "Echocardiography history", "Coeliac screen"], ["SRC-IAP"], dur="3 months", vit="normal", labs={"TSH": 14.2, "FT4": 0.6, "KARYOTYPE": "47,XX,+21"}, chronic=True, rare=True)
C("GEN-WILSON", "Wilson disease", "E83.01", "clinical_genetics", "inherited_metabolic", "genetic", (8, 35), "any", "high", "soon_days", "specialist_referral",
  ["jaundice", "tremor", "fatigue"], "Wilson disease (hepatic + neurological)", ["Autoimmune hepatitis", "Viral hepatitis", "Drug-induced liver injury"], ["Acute liver failure with haemolysis"],
  ["Serum ceruloplasmin", "24-h urine copper", "Slit-lamp for Kayser-Fleischer rings", "Sibling screening"], ["SRC-AASLD", "SRC-INASL"], dur="4 months", vit="normal",
  labs={"ALT": 140, "ALP": 60, "TBIL": 2.4, "HB": 10.2, "HAV_IGM": "Non-reactive", "HBSAG": "Non-reactive"}, rare=True, notes="Low ALP:bilirubin ratio is a clue",
  wrong=["Viral hepatitis only"], peds=True)
C("GEN-G6PD-HAEMOLYSIS", "Acute haemolysis in G6PD deficiency (drug-triggered)", "D55.0", "clinical_genetics", "single_gene", "genetic", (3, 40), "M", "high", "urgent_same_day", "emergency_department",
  ["dark_urine", "jaundice", "fatigue", "pallor"], "Oxidant drug-induced haemolysis in G6PD deficiency", ["Malaria-related haemolysis", "Autoimmune haemolysis", "Hepatitis"], ["Severe anaemia, AKI"],
  ["CBC, reticulocytes, smear (bite/blister cells)", "G6PD assay (may be falsely normal acutely)", "Renal function"], ["SRC-NVBDCP-MALARIA-TX", ST], dur="3 days", vit="tachy",
  labs={"HB": 6.9, "RETIC": 9.5, "LDH": 1120, "TBIL": 4.2, "DBIL": 0.6, "G6PD": "Deficient", "CREAT": 1.1}, meds=[("primaquine", "15 mg", "OD")], hx=["Started primaquine for vivax malaria 3 days ago without G6PD test"],
  flags=["g6pd_state"], rare=False)
C("GEN-CH-NEWBORN", "Positive newborn screen (congenital hypothyroidism)", "E03.1", "neonatology", "neonatal_jaundice", "genetic", (0.01, 0.07), "any", "high", "urgent_same_day", "specialist_referral",
  ["poor_feeding", "yellow_skin_newborn"], "Probable congenital hypothyroidism on newborn screen", ["Transient hyperthyrotropinaemia", "Sample error"], ["Neurodevelopmental harm if treatment delayed"],
  ["Confirmatory venous TSH and FT4 urgently", "Paediatric endocrinology referral"], ["SRC-IAP"], dur="day 12 of life", vit="normal", labs={"TSH": 68, "FT4": 0.5}, rare=True,
  wrong=["Repeat screening after 3 months"])
