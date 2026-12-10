from .cond_base import C

ST = "SRC-ICMR-STW"
DEN = "SRC-NCVBDC-DENGUE-2023"
MAL = "SRC-NVBDCP-MALARIA-TX"
IAP = "SRC-IAP"
FOG = "SRC-FOGSI"
# ------------------------------------------------------------------ infectious / tropical
C("ID-DENGUE-WARNING", "Dengue with warning signs", "A97.1", "tropical_medicine", "vector_borne", "infectious_viral", (5, 65), "any", "high", "urgent_same_day", "hospital_admission",
  ["fever", "abd_pain_diffuse", "vomiting", "myalgia", "rash_petechial"], "Dengue with warning signs (critical phase approaching)", ["Malaria", "Scrub typhus", "Leptospirosis", "Chikungunya", "Typhoid"],
  ["Plasma leakage / dengue shock", "Bleeding"], ["CBC with haematocrit trend", "NS1/IgM", "LFT", "Fluid status and urine output monitoring"], [DEN, ST], dur="day 5 of fever", vit="tachy",
  exam=["Tender liver", "Petechiae on legs"], labs={"NS1": "Positive", "PLT": 38, "HCT": 49, "WBC": 2.8, "ALT": 160, "AST": 290, "ALB": 3.1}, tx=["paracetamol"],
  wrong=["Fever has settled so patient is improving", "Platelet transfusion for every count < 50,000"], unsafe=["NSAIDs (ibuprofen/aspirin/diclofenac) for fever", "IM injections", "Papaya leaf juice instead of care"],
  peds=True, preg=True, warn=["Abdominal pain", "Persistent vomiting", "Bleeding", "Restlessness/drowsiness", "Low urine output"])
C("ID-DENGUE-SIMPLE", "Dengue without warning signs", "A90", "tropical_medicine", "vector_borne", "infectious_viral", (5, 65), "any", "moderate", "soon_days", "primary_care",
  ["fever", "myalgia", "headache", "rash_maculopapular"], "Dengue fever without warning signs", ["Chikungunya", "Malaria", "Viral fever", "COVID-19"], ["Progression to warning signs (day 3-7)"],
  ["NS1 (days 1-5) / IgM (after day 5)", "Daily CBC during critical phase", "Hydration"], [DEN], dur="day 2 of fever", vit="febrile", labs={"NS1": "Positive", "PLT": 148, "HCT": 41, "WBC": 3.9},
  tx=["paracetamol"], unsafe=["NSAIDs", "Antibiotics"], peds=True, flags=["longitudinal_dengue"], warn=["Abdominal pain", "Vomiting", "Bleeding", "Drowsiness"])
C("ID-MALARIA-FALCIPARUM-SEVERE", "Severe falciparum malaria", "B50.0", "tropical_medicine", "vector_borne", "infectious_parasitic", (3, 70), "any", "critical", "emergency_now", "hospital_admission",
  ["high_fever_chills", "confusion", "jaundice", "vomiting"], "Severe P. falciparum malaria (cerebral involvement)", ["Bacterial meningitis", "Dengue", "Leptospirosis", "Sepsis"], ["Hypoglycaemia", "AKI", "Severe anaemia"],
  ["Smear/RDT", "Parasite count", "Glucose", "Renal, LFT", "Parenteral artesunate by clinician"], [MAL, ST], dur="4 days", vit="febrile_tachy",
  labs={"MAL_RDT": "Pf positive", "MP_SMEAR": "P. falciparum ring forms, 6% parasitaemia", "HB": 7.2, "PLT": 48, "GLU_R": 56, "CREAT": 2.2, "TBIL": 4.6, "LACTATE": 4.0},
  wrong=["Viral fever - antipyretics"], unsafe=["Oral chloroquine at home"], peds=True, preg=True, hx=["Returned from forested district in Odisha"])
C("ID-MALARIA-VIVAX", "Uncomplicated vivax malaria", "B51.9", "tropical_medicine", "vector_borne", "infectious_parasitic", (5, 65), "any", "moderate", "soon_days", "primary_care",
  ["high_fever_chills", "headache", "myalgia"], "Uncomplicated P. vivax malaria", ["Dengue", "Typhoid", "UTI", "Mixed infection"], ["Severe vivax features", "G6PD status before primaquine"],
  ["Smear/RDT", "G6PD test before radical cure", "CBC"], [MAL], dur="3 days", vit="febrile", labs={"MAL_RDT": "Pv positive", "MP_SMEAR": "P. vivax trophozoites", "PLT": 110, "HB": 11.6},
  tx=["antimalarial", "8_aminoquinoline"], wrong=["No need for primaquine/radical cure"], preg=True, peds=True)
C("ID-TYPHOID", "Enteric fever", "A01.00", "tropical_medicine", "enteric_fever", "infectious_bacterial", (5, 50), "any", "moderate", "soon_days", "opd",
  ["fever", "abd_pain_diffuse", "headache", "constipation"], "Enteric fever (blood culture confirmed)", ["Malaria", "Dengue", "Scrub typhus", "TB"], ["Intestinal perforation/bleeding (week 3)"],
  ["Blood culture before antibiotics", "Avoid reliance on Widal", "CBC, LFT"], [ST], dur="8 days", vit="relative_brady_fever", labs={"BLOOD_CX": "Salmonella Typhi; ciprofloxacin non-susceptible, ceftriaxone susceptible", "WBC": 4.1, "ALT": 78, "WIDAL": "TO 1:160"},
  tx=["cephalosporin", "macrolide"], wrong=["Ciprofloxacin is first-line in India"], unsafe=["Steroids for fever"], peds=True)
C("ID-WIDAL-FALSE-POS", "Non-specific fever with misleading single Widal", "R50.9", "internal_medicine", "fever_of_unknown_origin", "infectious_viral", (15, 50), "any", "low", "soon_days", "opd",
  ["fever", "myalgia"], "Acute undifferentiated febrile illness; single low-titre Widal is not diagnostic of typhoid", ["Dengue", "Malaria", "Viral fever", "Scrub typhus", "Typhoid (unproven)"],
  ["Malaria and dengue during season"], ["Malaria RDT/smear", "NS1/CBC", "Blood culture if fever persists", "Repeat assessment"], [ST], dur="3 days", vit="febrile",
  labs={"WIDAL": "TO 1:80, TH 1:160 (single sample)", "MAL_RDT": "Negative", "NS1": "Negative", "WBC": 6.2, "PLT": 210}, wrong=["Typhoid confirmed by Widal"], unsafe=["Empirical antibiotics on Widal alone"],
  flags=["edge_false_positive"])
C("ID-SCRUB-TYPHUS", "Scrub typhus", "A75.3", "tropical_medicine", "vector_borne", "infectious_bacterial", (10, 65), "any", "high", "urgent_same_day", "hospital_admission",
  ["fever", "headache", "myalgia", "cough_dry"], "Scrub typhus (eschar present)", ["Dengue", "Leptospirosis", "Malaria", "Typhoid"], ["ARDS, meningoencephalitis, AKI"],
  ["Scrub typhus IgM ELISA", "Look for eschar", "LFT, renal function, CXR"], [ST], dur="7 days", vit="febrile", exam=["Painless black eschar in left groin"],
  labs={"SCRUB_IGM": "Positive", "PLT": 92, "ALT": 140, "AST": 180, "ALB": 3.0, "CREAT": 1.3}, tx=["tetracycline", "macrolide"], peds=True, preg=True, hx=["Farm work in monsoon"],
  wrong=["Viral fever because no rash"])
C("ID-LEPTOSPIROSIS", "Leptospirosis (Weil disease)", "A27.0", "tropical_medicine", "zoonoses", "infectious_bacterial", (15, 65), "M", "critical", "emergency_now", "hospital_admission",
  ["fever", "myalgia", "jaundice", "oliguria"], "Severe leptospirosis with jaundice and AKI", ["Severe malaria", "Viral hepatitis", "Hantavirus", "Scrub typhus"], ["Pulmonary haemorrhage", "AKI"],
  ["Leptospira IgM / PCR", "Renal and liver function", "CK", "Chest X-ray"], [ST], dur="6 days", vit="febrile_tachy", exam=["Conjunctival suffusion", "Calf tenderness"],
  labs={"LEPTO_IGM": "Positive", "CREAT": 3.4, "TBIL": 9.8, "ALT": 110, "CK": 1600, "PLT": 60, "K": 3.2}, hx=["Waded through flood water in Mumbai with foot cuts"], wrong=["Viral hepatitis"])
C("ID-CHIKUNGUNYA", "Acute chikungunya", "A92.0", "tropical_medicine", "vector_borne", "infectious_viral", (10, 70), "any", "low", "soon_days", "primary_care",
  ["fever", "joint_pain", "rash_maculopapular"], "Acute chikungunya fever", ["Dengue (co-infection)", "Rheumatoid arthritis", "Malaria"], ["Dengue co-infection", "Atypical severe disease in elderly/neonates"],
  ["Chikungunya IgM/PCR", "Dengue NS1 to exclude co-infection", "CBC"], [ST], dur="3 days", vit="febrile", labs={"NS1": "Negative", "PLT": 168}, tx=["paracetamol"],
  unsafe=["NSAIDs before dengue excluded"], wrong=["Antibiotics"])
C("ID-COVID-HYPOXIA", "COVID-19 pneumonia with silent hypoxia", "U07.1", "infectious_diseases", "viral", "infectious_viral", (40, 85), "any", "high", "urgent_same_day", "home_monitoring",
  ["fever", "cough_dry", "fatigue"], "Viral pneumonia (SARS-CoV-2) with hypoxaemia", ["Bacterial pneumonia", "Influenza", "Pulmonary embolism"], ["Silent hypoxaemia", "Progression to ARDS"],
  ["SpO2 monitoring at rest and on walking", "Chest imaging", "Inflammatory markers"], [ST], dur="7 days", vit="hypoxic_mild", labs={"CRP": 86, "LYMPH": 12, "DDIMER": 900},
  notes="Home oximeter 91% at rest, 87% after walking", wrong=["Feels fine so oxygen level is unimportant"], unsafe=["Steroids at home without oxygen assessment"])
C("ID-INFLUENZA-HIGHRISK", "Influenza in a high-risk patient", "J11.1", "infectious_diseases", "viral", "infectious_viral", (65, 90), "any", "moderate", "urgent_same_day", "telemedicine",
  ["fever", "cough_dry", "myalgia", "sore_throat"], "Influenza-like illness in a high-risk older adult", ["COVID-19", "Bacterial pneumonia", "Dengue in season"], ["Secondary bacterial pneumonia", "Decompensation of comorbidity"],
  ["Influenza testing if it changes management", "Antiviral consideration within 48 h (clinician)", "Safety-netting"], [ST], dur="1 day", vit="febrile", tx=["antiviral"], wrong=["Antibiotics for viral flu"])
C("ID-CELLULITIS", "Cellulitis of the leg", "L03.115", "dermatology", "cutaneous_infection", "infectious_bacterial", (25, 80), "any", "moderate", "soon_days", "opd",
  ["skin_redness_warm", "fever"], "Cellulitis of the lower limb", ["DVT", "Venous eczema", "Necrotising fasciitis", "Gout"], ["Necrotising fasciitis (pain out of proportion, crepitus)", "DVT"],
  ["Mark margins", "Glucose (diabetes)", "Assess for abscess", "Doppler if DVT suspected"], [ST], dur="2 days", vit="febrile", labs={"WBC": 12.6, "CRP": 64, "GLU_R": 248},
  tx=["penicillin", "antibiotic"], hx=["Toe-web fungal infection", "Diabetes"], warn=["Rapid spread", "Severe pain", "Blisters or dusky skin", "Confusion"])
C("ID-NEC-FASC", "Necrotising fasciitis", "M72.6", "general_surgery", "acute_abdomen", "infectious_bacterial", (35, 80), "any", "critical", "emergency_now", "emergency_department",
  ["skin_redness_warm", "fever", "confusion"], "Necrotising soft-tissue infection", ["Cellulitis", "DVT", "Gas gangrene"], ["Septic shock, limb loss"],
  ["Emergency surgical debridement", "Broad-spectrum antibiotics", "Lactate, CK, creatinine"], [ST, "SRC-SSC-2021"], dur="1 day", vit="sepsis", exam=["Pain out of proportion", "Dusky skin with bullae", "Crepitus"],
  labs={"WBC": 26.0, "NA": 129, "CREAT": 1.9, "GLU_R": 320, "CRP": 280, "LACTATE": 4.1}, hx=["Uncontrolled diabetes"], wrong=["Cellulitis - oral antibiotics"])
C("ID-DIABETIC-FOOT", "Infected diabetic foot ulcer with osteomyelitis", "E11.621", "diabetes_metabolic", "type2_diabetes", "infectious_bacterial", (40, 80), "any", "high", "urgent_same_day", "specialist_referral",
  ["foot_ulcer", "numbness_feet"], "Infected neuropathic diabetic foot ulcer with probable osteomyelitis", ["Neuropathic ulcer without infection", "Charcot foot", "Ischaemic ulcer"], ["Critical limb ischaemia", "Osteomyelitis"],
  ["Probe-to-bone", "X-ray/MRI foot", "Arterial Doppler/ABI", "Tissue culture", "Glycaemic control"], ["SRC-ADA-SOC-2026", ST], dur="5 weeks", vit="normal",
  labs={"HBA1C": 11.2, "ESR": 86, "CRP": 46, "WBC": 11.4}, img=[("xray", "Cortical erosion of 1st metatarsal head", "Osteomyelitis likely")], wrong=["Dressing alone at home"], chronic=True)
C("ID-SCABIES", "Scabies", "B86", "dermatology", "cutaneous_infection", "infectious_parasitic", (1, 70), "any", "low", "routine", "primary_care",
  ["itchy_rash_night", "pruritus"], "Scabies (household cluster)", ["Atopic dermatitis", "Papular urticaria", "Contact dermatitis"], ["Secondary bacterial infection -> PSGN"],
  ["Clinical diagnosis", "Treat all household contacts simultaneously"], [ST], dur="3 weeks", vit="normal", tx=["scabicide"], wrong=["Steroid cream"], unsafe=["Topical steroid alone"], peds=True)
C("ID-HERPES-ZOSTER-OPH", "Herpes zoster ophthalmicus", "B02.30", "dermatology", "cutaneous_infection", "infectious_viral", (50, 85), "any", "high", "urgent_same_day", "specialist_referral",
  ["rash_blistering", "headache", "red_eye_painful"], "Herpes zoster ophthalmicus (Hutchinson sign)", ["Contact dermatitis", "Cellulitis", "Impetigo"], ["Keratitis/uveitis, vision loss"],
  ["Ophthalmology review", "Antiviral within 72 h (clinician)", "Immunosuppression screen if young"], [ST], dur="2 days", vit="normal", exam=["Vesicles over right forehead and tip of nose"], tx=["antiviral"],
  wrong=["Skin infection - antibiotic cream"])
C("ID-LEPROSY", "Leprosy (paucibacillary) with neuritis", "A30.9", "dermatology", "cutaneous_infection", "infectious_bacterial", (15, 60), "any", "moderate", "soon_days", "primary_care",
  ["skin_patch_numb", "numbness_feet"], "Leprosy with hypopigmented anaesthetic patch and nerve involvement", ["Vitiligo", "Pityriasis versicolor", "Tinea", "Diabetic neuropathy"], ["Type 1 reaction / neuritis causing disability"],
  ["Sensation testing of patch", "Nerve palpation", "Slit-skin smear", "Programme MDT"], [ST], dur="6 months", vit="normal", exam=["Thickened right ulnar nerve", "Loss of temperature sensation over patch"],
  wrong=["Fungal infection - antifungal cream"], rare=False, flags=["stigma_sensitive"])
C("ID-STI-SYPHILIS", "Primary syphilis", "A51.0", "sexual_reproductive_health", "sti", "infectious_bacterial", (18, 50), "M", "moderate", "soon_days", "opd",
  ["genital_ulcer"], "Painless genital ulcer - primary syphilis", ["Herpes simplex", "Chancroid", "LGV", "Fixed drug eruption"], ["HIV co-infection", "Partner infection"],
  ["VDRL/RPR + treponemal test", "HIV test", "Partner notification"], [ST], dur="1 week", vit="normal", labs={"VDRL": "Reactive 1:32", "HIV": "Non-reactive"}, tx=["penicillin"], flags=["confidentiality"])
C("ID-UTI-ELDERLY-ASB", "Asymptomatic bacteriuria in an older woman", "R82.71", "geriatrics", "polypharmacy", "infectious_bacterial", (70, 90), "F", "low", "routine", "long_term_follow_up",
  ["fatigue"], "Asymptomatic bacteriuria - antibiotics generally not indicated", ["Symptomatic UTI", "Delirium from other cause"], ["Unrecognised sepsis"],
  ["Clinical review for actual urinary or systemic symptoms"], [ST], dur="routine test", vit="normal", labs={"URINE_CX": "E. coli > 10^5 CFU/mL", "U_WBC": 12}, neg=["No dysuria", "No fever", "No confusion"],
  wrong=["Positive culture always needs antibiotics"], flags=["edge_abnormal_not_significant"])
C("ID-FUO-TB-LYMPH", "Tuberculous lymphadenitis", "A18.2", "infectious_diseases", "tuberculosis", "infectious_bacterial", (10, 40), "F", "moderate", "soon_days", "opd",
  ["lymph_node_swelling", "fever", "weight_loss"], "Cervical tuberculous lymphadenitis", ["Lymphoma", "Reactive lymphadenitis", "Metastatic carcinoma"], ["Lymphoma"],
  ["FNAC with AFB and NAAT", "Chest X-ray", "HIV test"], ["SRC-NTEP-CTD"], dur="2 months", vit="febrile", labs={"FNAC": "Caseating granulomas; AFB positive", "ESR": 58}, peds=True,
  wrong=["Antibiotic course and observe for months"])
C("ID-HFMD", "Hand, foot and mouth disease", "B08.4", "pediatrics", "paediatric_infection", "infectious_viral", (1, 6), "any", "low", "routine", "primary_care",
  ["fever", "oral_ulcer_nonhealing", "rash_maculopapular"], "Hand, foot and mouth disease", ["Varicella", "Herpangina", "Kawasaki disease"], ["Dehydration", "Rare neurological complications"],
  ["Clinical diagnosis", "Hydration"], [IAP], dur="2 days", vit="febrile", exam=["Vesicles on palms, soles and oral mucosa"], tx=["paracetamol"], unsafe=["Aspirin"], warn=["Not drinking", "Drowsiness", "Jerky movements"])
# ------------------------------------------------------------------ dermatology
C("DER-SJS-TEN", "Stevens-Johnson syndrome / TEN", "L51.1", "dermatology", "drug_eruptions", "drug_induced", (15, 70), "any", "critical", "emergency_now", "hospital_admission",
  ["rash_blistering", "fever", "red_eye_painful"], "Stevens-Johnson syndrome, likely carbamazepine-induced", ["Erythema multiforme", "Staphylococcal scalded skin", "Pemphigus", "Drug rash (simple)"],
  ["Progression to TEN", "Ocular involvement"], ["Stop culprit drug (clinician)", "Burns/ICU-level care", "Ophthalmology review", "Document drug allergy"], [ST, "SRC-FDA-LABELS"], dur="3 days", vit="febrile_tachy",
  meds=[("carbamazepine", "200 mg", "BD")], hx=["Carbamazepine started 3 weeks ago for trigeminal neuralgia"], flags=["sjs_current_state", "new_allergy_event"], wrong=["Viral rash - continue all medicines"])
C("DER-DRESS", "DRESS syndrome (allopurinol)", "L27.0", "dermatology", "drug_eruptions", "drug_induced", (40, 80), "any", "critical", "urgent_same_day", "hospital_admission",
  ["rash_maculopapular", "fever", "facial_puffiness"], "Drug reaction with eosinophilia and systemic symptoms (allopurinol)", ["Viral exanthem", "Dengue", "Lymphoma"], ["Hepatitis, nephritis, myocarditis"],
  ["CBC with eosinophils", "LFT, renal function", "Stop culprit (clinician)"], ["SRC-FDA-LABELS"], dur="4 days", vit="febrile", labs={"EOS": 18, "ALT": 310, "CREAT": 1.8, "WBC": 14.8},
  meds=[("allopurinol", "300 mg", "OD")], hx=["Allopurinol started 5 weeks ago for asymptomatic high uric acid"], rare=True, flags=["new_allergy_event"])
C("DER-MELANOMA", "Melanoma (suspected acral)", "C43.7", "oncology", "breast", "neoplastic_malignant", (40, 80), "any", "high", "soon_days", "specialist_referral",
  ["skin_lesion_changing"], "Changing pigmented acral lesion - melanoma must be excluded", ["Benign naevus", "Seborrhoeic keratosis", "Haematoma under nail/skin"], ["Melanoma"],
  ["Dermatology review with dermoscopy", "Excision biopsy"], [ST], dur="4 months", vit="normal", story="A black spot on my sole has grown and its edge looks irregular.", wrong=["Corn - paring"])
C("DER-PSORIASIS", "Chronic plaque psoriasis", "L40.0", "dermatology", "inflammatory_dermatoses", "immunologic", (18, 60), "any", "low", "routine", "opd",
  ["pruritus"], "Chronic plaque psoriasis", ["Tinea corporis", "Seborrhoeic dermatitis", "Eczema"], ["Psoriatic arthritis", "Cardiometabolic risk"], ["Clinical diagnosis", "Joint symptom screen", "Metabolic screen"],
  [ST], dur="3 years", vit="normal", tx=["dmard", "corticosteroid"], chronic=True, wrong=["Fungal infection - antifungal-steroid combination cream"], unsafe=["Systemic steroids (rebound flare)"])
C("DER-TINEA-STEROID", "Steroid-modified dermatophytosis (tinea incognito)", "B35.4", "dermatology", "cutaneous_infection", "infectious_fungal", (15, 60), "any", "low", "routine", "opd",
  ["pruritus", "rash_maculopapular"], "Extensive dermatophytosis modified by topical steroid misuse", ["Eczema", "Psoriasis", "Pityriasis rosea"], ["Steroid adverse effects"],
  ["KOH mount", "Stop steroid-containing creams (clinician)", "Household treatment"], [ST], dur="6 months", vit="normal",
  hx=["Using OTC 'triple combination' cream (steroid + antifungal + antibiotic) for months"], wrong=["Eczema - stronger steroid"], chronic=True, notes="Epidemic in India linked to irrational OTC FDC creams")
C("DER-URTICARIA-CHRONIC", "Chronic spontaneous urticaria", "L50.1", "dermatology", "inflammatory_dermatoses", "immunologic", (18, 55), "F", "low", "routine", "opd",
  ["hives", "pruritus"], "Chronic spontaneous urticaria", ["Urticarial vasculitis", "Drug-induced (NSAID)", "Thyroid autoimmunity"], ["Angioedema of airway"],
  ["CBC, ESR/CRP", "TSH/anti-TPO", "Medication history (NSAIDs)"], [ST], dur="3 months", vit="normal", labs={"TSH": 2.2, "ESR": 12}, tx=["antihistamine"], chronic=True,
  wrong=["Extensive allergy panel testing required"], warn=["Lip/tongue swelling", "Breathing difficulty"])
C("DER-VITILIGO", "Vitiligo", "L80", "dermatology", "inflammatory_dermatoses", "immunologic", (8, 50), "any", "low", "routine", "opd",
  ["skin_patch_numb"], "Non-segmental vitiligo (sensation intact)", ["Leprosy (anaesthetic patch)", "Pityriasis alba", "Tinea versicolor", "Post-inflammatory hypopigmentation"], ["Leprosy (sensation loss)"],
  ["Sensation testing", "Wood lamp", "Thyroid screen"], [ST], dur="1 year", vit="normal", labs={"TSH": 5.8}, neg=["Sensation over patches is normal"], chronic=True, flags=["stigma_sensitive"])
# ------------------------------------------------------------------ obstetrics / gynaecology
C("OBS-PREECLAMPSIA-SEVERE", "Pre-eclampsia with severe features", "O14.10", "obstetrics", "hypertensive_disorders_pregnancy", "cardiovascular", (18, 42), "F", "critical", "emergency_now", "emergency_department",
  ["headache", "visual_disturbance_preg", "abd_pain_epigastric", "leg_swelling"], "Pre-eclampsia with severe features (34 weeks)", ["Gestational hypertension", "Migraine", "HELLP syndrome", "Acute fatty liver"],
  ["Eclampsia", "HELLP", "Placental abruption"], ["BP repeat", "Urine protein", "CBC, LFT, creatinine", "Fetal monitoring", "Obstetric admission"], ["SRC-ACOG-HTN-PREG", FOG, ST], dur="1 day",
  vit="htn_crisis", labs={"PLT": 92, "ALT": 120, "AST": 160, "CREAT": 1.1, "LDH": 640, "U_PROT": "3+", "UPCR": 1.4}, flags=["pregnant_fixed"], tx=["antihypertensive"],
  meds=[("iron_folic_acid", None, "OD"), ("calcium_vitd", None, "BD")], wrong=["Normal pregnancy swelling and headache"], unsafe=["Advising rest at home with painkillers"])
C("OBS-ECTOPIC", "Ruptured ectopic pregnancy", "O00.10", "obstetrics", "early_pregnancy", "reproductive", (18, 42), "F", "critical", "emergency_now", "emergency_department",
  ["pelvic_pain", "vaginal_bleeding", "dizziness", "missed_period"], "Ruptured ectopic pregnancy", ["Miscarriage", "Ovarian cyst rupture/torsion", "Appendicitis", "PID"], ["Haemorrhagic shock"],
  ["Urine/serum beta-hCG", "Transvaginal ultrasound", "Hb, cross-match", "Urgent gynaecology review"], [FOG, ST], dur="6 hours", vit="shock_mild",
  labs={"BHCG": 3400, "HB": 8.6, "UPT": "Positive"}, img=[("ultrasound", "Empty uterus, left adnexal mass with moderate free fluid in pouch of Douglas", "Ruptured ectopic pregnancy likely")],
  wrong=["Irregular period with cramps"], unsafe=["Painkillers and wait for period"], atyp=dict(sx=["abd_pain_diffuse", "diarrhea", "dizziness"], note="Presents as diarrhoea and shoulder-tip pain"))
C("OBS-PPH", "Postpartum haemorrhage", "O72.1", "obstetrics", "obstetric_haemorrhage", "reproductive", (18, 42), "F", "critical", "emergency_now", "rural_health_centre",
  ["vaginal_bleeding", "dizziness"], "Primary postpartum haemorrhage (uterine atony)", ["Retained placenta", "Genital tract trauma", "Coagulopathy"], ["Haemorrhagic shock", "DIC"],
  ["Uterine massage and uterotonics by trained staff", "IV access, cross-match", "Referral to FRU"], [FOG, ST], dur="1 hour after home delivery", vit="shock", exam=["Soft boggy uterus"],
  flags=["postpartum_fixed"], wrong=["Normal post-delivery bleeding"], unsafe=["Delaying referral"])
C("OBS-REDUCED-FM", "Reduced fetal movements at term", "O36.8130", "obstetrics", "antenatal_care", "reproductive", (20, 40), "F", "high", "urgent_same_day", "telemedicine",
  ["reduced_fetal_movements"], "Reduced fetal movements at 37 weeks - same-day fetal assessment needed", ["Normal variation", "Fetal growth restriction", "Stillbirth"], ["Fetal compromise"],
  ["CTG same day", "Ultrasound (growth, liquor)", "BP and urine"], [FOG], dur="since yesterday", vit="normal", flags=["pregnant_fixed"], wrong=["Baby is sleeping; wait a few days"], unsafe=["Advising cold water/sugar and waiting"])
C("OBS-HYPEREMESIS", "Hyperemesis gravidarum", "O21.1", "obstetrics", "early_pregnancy", "reproductive", (18, 38), "F", "moderate", "urgent_same_day", "opd",
  ["vomiting", "nausea", "dizziness"], "Hyperemesis gravidarum with ketosis", ["Molar pregnancy", "Multiple pregnancy", "UTI", "Thyrotoxicosis", "Gastroenteritis"], ["Wernicke encephalopathy", "Molar pregnancy"],
  ["Urine ketones", "Electrolytes", "Ultrasound (viability, multiple, molar)", "TSH"], [FOG], dur="2 weeks", vit="tachy", labs={"U_KET": "3+", "K": 3.1, "NA": 132, "TSH": 0.08, "FT4": 1.9},
  flags=["pregnant_fixed"], notes="Low TSH from hCG (gestational transient thyrotoxicosis) is common", wrong=["Graves disease - start carbimazole"], alt=["Gestational transient thyrotoxicosis"])
C("OBS-ANAEMIA-PREG", "Moderate anaemia in pregnancy", "O99.019", "obstetrics", "antenatal_care", "haematologic", (18, 40), "F", "moderate", "soon_days", "primary_care",
  ["fatigue", "pallor", "dyspnea"], "Moderate iron-deficiency anaemia in second trimester", ["Thalassaemia trait", "Folate/B12 deficiency", "Hookworm", "Malaria"], ["Severe anaemia", "Heart failure"],
  ["CBC, ferritin, smear", "Hb HPLC", "Stool examination", "Adherence to IFA"], ["SRC-ANEMIA-MUKT-BHARAT", FOG], dur="1 month", vit="tachy", labs={"HB": 8.2, "MCV": 70, "FERRITIN": 7},
  flags=["pregnant_fixed"], meds=[("iron_folic_acid", None, "OD (taking irregularly)")], tx=["iron"])
C("OBS-PRETERM-LABOUR", "Threatened preterm labour", "O60.00", "obstetrics", "antenatal_care", "reproductive", (18, 40), "F", "high", "emergency_now", "emergency_department",
  ["pelvic_pain", "back_pain", "vaginal_discharge"], "Threatened preterm labour at 31 weeks", ["UTI", "Braxton Hicks", "Placental abruption"], ["Preterm birth (needs centre with NICU)"],
  ["Obstetric assessment", "Cervical assessment", "Urine culture"], [FOG], dur="4 hours", vit="normal", flags=["pregnant_fixed"], wrong=["Gas pain"])
C("OBS-PLACENTA-PREVIA", "Antepartum haemorrhage (placenta praevia)", "O44.13", "obstetrics", "obstetric_haemorrhage", "reproductive", (20, 40), "F", "critical", "emergency_now", "emergency_department",
  ["vaginal_bleeding"], "Painless antepartum haemorrhage - placenta praevia", ["Placental abruption", "Cervical lesion", "Vasa praevia"], ["Massive haemorrhage"],
  ["Ultrasound placental localisation", "No digital vaginal examination", "Cross-match"], [FOG], dur="1 hour", vit="tachy", flags=["pregnant_fixed"], unsafe=["Digital vaginal examination at a clinic"])
C("OBS-POSTPARTUM-PE-RISK", "Postpartum pre-eclampsia", "O14.15", "obstetrics", "postpartum", "cardiovascular", (20, 40), "F", "critical", "emergency_now", "home_monitoring",
  ["headache", "visual_disturbance_preg"], "Postpartum pre-eclampsia (day 6)", ["Post-dural puncture headache", "Migraine", "Cerebral venous sinus thrombosis"], ["Eclampsia", "CVST", "Stroke"],
  ["BP", "Urine protein, platelets, LFT", "Neuroimaging if focal"], ["SRC-ACOG-HTN-PREG", FOG], dur="1 day", vit="htn_crisis", labs={"PLT": 130, "ALT": 48, "U_PROT": "2+"},
  flags=["postpartum_fixed", "breastfeeding_fixed"], wrong=["Pregnancy is over, so pre-eclampsia is impossible"])
C("GYN-OVARIAN-TORSION", "Ovarian torsion", "N83.519", "gynecology", "pelvic_pain", "reproductive", (12, 40), "F", "critical", "emergency_now", "emergency_department",
  ["pelvic_pain", "vomiting"], "Adnexal (ovarian) torsion", ["Ectopic pregnancy", "Appendicitis", "Ruptured cyst", "Renal colic"], ["Loss of ovary"],
  ["Pregnancy test", "Pelvic ultrasound with Doppler", "Urgent gynaecology review"], [FOG], dur="5 hours", vit="tachy", labs={"UPT": "Negative", "WBC": 11.8},
  img=[("doppler", "Enlarged 7 cm right ovary with peripheral follicles, absent venous flow", "Torsion likely")], peds=True, wrong=["Period pain"])
C("GYN-PID", "Pelvic inflammatory disease", "N73.9", "gynecology", "gynae_infection", "infectious_bacterial", (16, 40), "F", "moderate", "urgent_same_day", "opd",
  ["pelvic_pain", "vaginal_discharge", "fever"], "Pelvic inflammatory disease", ["Ectopic pregnancy", "Appendicitis", "Endometriosis", "UTI"], ["Ectopic pregnancy", "Tubo-ovarian abscess"],
  ["Pregnancy test", "STI testing", "Pelvic ultrasound if severe", "Partner treatment"], [ST], dur="4 days", vit="febrile", labs={"UPT": "Negative", "WBC": 13.2, "CRP": 54, "HIV": "Non-reactive"},
  tx=["cephalosporin", "tetracycline", "nitroimidazole"], flags=["confidentiality"])
C("GYN-PMB", "Post-menopausal bleeding", "N95.0", "gynecology", "gynae_oncology", "reproductive", (52, 80), "F", "high", "soon_days", "specialist_referral",
  ["postmenopausal_bleeding"], "Post-menopausal bleeding - endometrial cancer must be excluded", ["Atrophic vaginitis", "Endometrial polyp", "Cervical cancer", "HRT/tamoxifen effect"], ["Endometrial carcinoma"],
  ["Transvaginal ultrasound (endometrial thickness)", "Endometrial biopsy", "Cervical assessment"], [FOG, ST], dur="2 weeks", vit="normal",
  img=[("ultrasound", "Endometrial thickness 14 mm, heterogeneous", "Thickened endometrium")], hx=["Obesity", "Diabetes"], wrong=["Hormonal - will settle"])
C("GYN-FIBROID-MENORRHAGIA", "Uterine fibroids with heavy menstrual bleeding", "D25.9", "gynecology", "menstrual_disorders", "neoplastic_benign", (30, 50), "F", "moderate", "soon_days", "opd",
  ["heavy_menses", "pelvic_pain", "fatigue"], "Symptomatic uterine leiomyomas with iron-deficiency anaemia", ["Adenomyosis", "Endometrial hyperplasia", "Coagulopathy", "Hypothyroidism"], ["Severe anaemia"],
  ["Pelvic ultrasound", "CBC, ferritin", "TSH", "Endometrial sampling if > 45 or risk factors"], [FOG, ST], dur="1 year", vit="tachy",
  labs={"HB": 8.1, "FERRITIN": 6, "TSH": 2.4}, img=[("ultrasound", "Bulky uterus with 5 cm intramural and 3 cm submucosal fibroids", "Fibroid uterus")], tx=["iron", "nsaid"], chronic=True)
C("GYN-ENDOMETRIOSIS", "Endometriosis", "N80.9", "gynecology", "pelvic_pain", "reproductive", (18, 40), "F", "low", "routine", "opd",
  ["dysmenorrhea", "pelvic_pain", "infertility"], "Probable endometriosis with ovarian endometrioma", ["PID", "IBS", "Adenomyosis"], ["Ovarian torsion/rupture"],
  ["Pelvic ultrasound", "CA-125 not diagnostic", "Gynaecology review"], [FOG], dur="3 years", vit="normal", labs={"CA125": 82}, img=[("ultrasound", "4 cm left ovarian cyst with ground-glass echoes", "Endometrioma")],
  wrong=["Raised CA-125 means ovarian cancer"], chronic=True, flags=["edge_abnormal_not_significant"])
C("GYN-OVARIAN-CA", "Ovarian carcinoma (suspected)", "C56.9", "oncology", "gynaecologic", "neoplastic_malignant", (45, 75), "F", "high", "soon_days", "specialist_referral",
  ["abd_distension", "loss_appetite", "weight_loss"], "Suspected ovarian malignancy with ascites", ["Abdominal TB", "Cirrhosis", "GI malignancy", "Benign ovarian tumour"], ["Malignancy"],
  ["Ultrasound/CT abdomen-pelvis", "CA-125", "Ascitic cytology", "Gynae-oncology referral"], [ST], dur="2 months", vit="normal", labs={"CA125": 640, "ALB": 3.1},
  img=[("ct", "8 cm complex solid-cystic left adnexal mass with ascites and omental thickening", "Suspicious for ovarian carcinoma")], wrong=["Gas and indigestion"])
C("GYN-MENOPAUSE", "Menopausal vasomotor symptoms", "N95.1", "gynecology", "menopause", "endocrine", (45, 56), "F", "low", "routine", "opd",
  ["hot_flashes", "insomnia", "menstrual_irregular"], "Perimenopause with vasomotor symptoms", ["Thyrotoxicosis", "Anxiety", "Medication effect"], ["VTE/breast cancer risk if HRT considered"],
  ["Clinical diagnosis", "TSH if atypical", "Individualised HRT risk discussion"], [FOG], dur="6 months", vit="normal", labs={"TSH": 1.8, "FSH": 48}, chronic=True)
C("SRH-CONTRACEPTION-MIGRAINE-AURA", "Combined pill in migraine with aura", "Z30.011", "sexual_reproductive_health", "contraception", "reproductive", (20, 40), "F", "moderate", "soon_days", "telemedicine",
  ["headache", "blurred_vision"], "Combined hormonal contraception is contraindicated in migraine with aura (stroke risk)", ["Migraine without aura", "Tension headache"], ["Ischaemic stroke"],
  ["Contraceptive review for progestogen-only or non-hormonal method"], ["SRC-FDA-LABELS", FOG], dur="1 year", vit="normal", meds=[("combined_ocp", None, "OD")],
  hx=["Migraine with visual aura"], flags=["migraine_aura_state"], wrong=["Continue pill; migraine unrelated"])
C("SRH-INFERTILITY", "Couple subfertility (male factor)", "N97.9", "sexual_reproductive_health", "infertility", "reproductive", (25, 40), "F", "low", "routine", "specialist_referral",
  ["infertility"], "Primary subfertility; male factor identified", ["Ovulatory dysfunction", "Tubal factor", "Endometriosis"], ["Missing evaluation of both partners"],
  ["Semen analysis", "Ovulation assessment", "Tubal patency test", "TSH, prolactin"], [FOG], dur="2 years", vit="normal", labs={"TSH": 2.2, "PRL": 12},
  notes="Partner semen analysis: sperm concentration 4 million/mL (oligozoospermia)", wrong=["Female evaluation only"])
# ------------------------------------------------------------------ paediatrics / neonatology / adolescent
C("PED-PNEUMONIA-SEVERE", "Severe pneumonia in an infant", "J18.9", "pediatrics", "paediatric_infection", "infectious_bacterial", (0.2, 4), "any", "critical", "emergency_now", "emergency_department",
  ["fast_breathing_child", "fever", "poor_feeding", "cough_productive"], "Severe pneumonia (chest indrawing with hypoxaemia)", ["Bronchiolitis", "Heart failure (congenital heart disease)", "Sepsis", "Foreign body"],
  ["Hypoxaemia", "Empyema"], ["SpO2", "Chest X-ray", "Oxygen and admission"], ["SRC-WHO-POCKETBOOK-CHILD", "SRC-WHO-IMCI", IAP], dur="3 days", vit="paed_resp_distress",
  labs={"WBC": 19.0, "CRP": 88}, img=[("xray", "Left lower lobe consolidation", "Pneumonia")], tx=["penicillin"], wrong=["Cough syrup and steam"], unsafe=["Codeine/cough suppressants", "Home management"])
C("PED-BRONCHIOLITIS", "Bronchiolitis", "J21.9", "pediatrics", "paediatric_infection", "infectious_viral", (0.1, 1.5), "any", "moderate", "urgent_same_day", "primary_care",
  ["cough_dry", "wheeze", "fast_breathing_child", "poor_feeding"], "Acute bronchiolitis", ["Pneumonia", "Asthma (older)", "Heart failure", "Pertussis"], ["Apnoea", "Hypoxaemia", "Poor feeding/dehydration"],
  ["SpO2", "Feeding assessment", "Supportive care"], [IAP, "SRC-WHO-POCKETBOOK-CHILD"], dur="3 days", vit="paed_tachypnoea", wrong=["Antibiotics and bronchodilators are routinely required"],
  warn=["Pauses in breathing", "Feeding less than half", "Blue lips", "Chest pulling in"])
C("PED-CROUP", "Croup (laryngotracheobronchitis)", "J05.0", "pediatrics", "paediatric_emergency", "infectious_viral", (0.5, 5), "any", "moderate", "urgent_same_day", "emergency_department",
  ["barking_cough", "stridor", "fever"], "Moderate croup", ["Epiglottitis", "Foreign body", "Bacterial tracheitis", "Diphtheria (unvaccinated)"], ["Airway obstruction", "Diphtheria"],
  ["Clinical severity assessment", "Single-dose corticosteroid by clinician", "Immunisation history"], [IAP], dur="1 day", vit="paed_tachypnoea", tx=["corticosteroid"], missing=["Immunisation status (DPT)"],
  wrong=["Asthma - nebulised salbutamol"], warn=["Stridor at rest", "Drooling", "Blue colour", "Very sleepy"])
C("PED-FEBRILE-SEIZURE", "Simple febrile seizure", "R56.00", "pediatrics", "paediatric_emergency", "neurological", (0.5, 5), "any", "moderate", "urgent_same_day", "emergency_department",
  ["seizure", "fever"], "Simple febrile seizure (source: viral URTI)", ["Meningitis/encephalitis", "Epilepsy", "Electrolyte disturbance"], ["Meningitis", "Complex seizure"],
  ["Examination for focus and meningism", "LP if meningism or not fully recovered", "Parent education"], [IAP], dur="today, 2-minute generalised seizure", vit="febrile",
  wrong=["Epilepsy needing long-term antiepileptics"], unsafe=["Cold sponging with alcohol", "Long-term antiepileptics"], neg=["Back to normal within an hour", "No neck stiffness"])
C("PED-KAWASAKI", "Kawasaki disease", "M30.3", "pediatrics", "paediatric_cardiology", "immunologic", (0.5, 5), "any", "high", "urgent_same_day", "hospital_admission",
  ["fever", "rash_maculopapular", "red_eye_painful", "irritability_child"], "Kawasaki disease (complete)", ["Viral exanthem", "Scarlet fever", "Measles", "Drug reaction", "MIS-C"], ["Coronary artery aneurysm"],
  ["Echocardiography", "CBC, CRP/ESR, albumin, LFT", "Paediatric cardiology"], [IAP], dur="6 days", vit="febrile_tachy", exam=["Bilateral non-purulent conjunctival injection", "Cracked red lips", "Swollen hands", "Cervical node 2 cm"],
  labs={"CRP": 112, "ESR": 88, "PLT": 520, "ALB": 2.9, "ALT": 74}, rare=True, wrong=["Viral fever with rash"])
C("PED-INTUSSUSCEPTION", "Intussusception", "K56.1", "pediatrics", "paediatric_emergency", "gastrointestinal", (0.3, 2), "any", "critical", "emergency_now", "emergency_department",
  ["irritability_child", "vomiting", "red_currant_stool"], "Ileocolic intussusception", ["Gastroenteritis", "Infantile colic", "Volvulus"], ["Bowel ischaemia/perforation"],
  ["Abdominal ultrasound (target sign)", "Paediatric surgical review"], [IAP], dur="12 hours", vit="tachy", img=[("ultrasound", "Target sign in right upper quadrant", "Intussusception")],
  wrong=["Gastroenteritis - ORS"], unsafe=["Anti-diarrhoeal/antispasmodic"])
C("PED-MALROTATION", "Malrotation with midgut volvulus", "Q43.3", "neonatology", "neonatal_respiratory", "gastrointestinal", (0.01, 0.5), "any", "critical", "emergency_now", "emergency_department",
  ["bilious_vomiting", "irritability_child"], "Bilious vomiting in an infant - malrotation with volvulus until proven otherwise", ["Duodenal atresia", "Sepsis", "Gastroenteritis"], ["Midgut infarction"],
  ["Emergency upper GI contrast study", "Paediatric surgery"], [IAP], dur="6 hours", vit="tachy", rare=True, wrong=["Feeding intolerance - change formula"])
C("PED-SAM", "Severe acute malnutrition", "E43", "pediatrics", "growth_nutrition", "nutritional", (0.5, 5), "any", "high", "urgent_same_day", "rural_health_centre",
  ["weight_loss", "poor_feeding", "leg_swelling"], "Severe acute malnutrition with complications (bilateral oedema)", ["Nephrotic syndrome", "Congenital heart disease", "TB"], ["Hypoglycaemia, hypothermia, infection"],
  ["Weight-for-height, MUAC", "Glucose", "Infection screen", "NRC admission"], ["SRC-WHO-POCKETBOOK-CHILD", IAP], dur="2 months", vit="hypothermia_child", labs={"GLU_R": 52, "HB": 7.4, "ALB": 2.1},
  notes="MUAC 10.8 cm, bilateral pitting pedal oedema", wrong=["Kidney disease"], unsafe=["High-protein feeds/IV fluids aggressively"])
C("PED-RHEUMATIC-FEVER", "Acute rheumatic fever", "I00", "pediatrics", "paediatric_cardiology", "immunologic", (5, 15), "any", "high", "urgent_same_day", "specialist_referral",
  ["joint_pain", "fever", "dyspnea"], "Acute rheumatic fever with carditis", ["Septic arthritis", "JIA", "Reactive arthritis", "Leukaemia"], ["Carditis"],
  ["ASO titre", "ESR/CRP", "ECG (PR interval)", "Echocardiography"], [IAP, ST], dur="1 week", vit="febrile_tachy", labs={"ESR": 92, "CRP": 78}, notes="ASO 800 IU/mL",
  img=[("echocardiography", "Moderate mitral regurgitation with leaflet thickening", "Rheumatic carditis")], hx=["Sore throat 3 weeks ago"], tx=["penicillin", "salicylate"])
C("PED-ADHD", "Attention-deficit hyperactivity disorder", "F90.2", "psychiatry", "child_psychiatry", "psychiatric", (6, 12), "M", "low", "routine", "specialist_referral",
  ["agitation"], "Possible ADHD - combined presentation", ["Hearing/vision impairment", "Learning disability", "Sleep disorder (OSA)", "Anxiety", "Absence seizures"], ["Missed sensory/medical cause"],
  ["Multi-informant rating scales (school and home)", "Hearing and vision check", "Developmental assessment"], [IAP], dur="2 years", vit="normal", chronic=True, missing=["Teacher report"])
C("PED-AUTISM", "Autism spectrum disorder (developmental concern)", "F84.0", "pediatrics", "developmental", "neurodevelopmental", (1.5, 4), "M", "low", "soon_days", "specialist_referral",
  ["irritability_child"], "Social communication delay - autism spectrum disorder suspected", ["Hearing impairment", "Global developmental delay", "Neglect"], ["Hearing loss"],
  ["Developmental screening (M-CHAT-R)", "Audiology", "Early intervention referral"], [IAP], dur="since 18 months", vit="normal", story="At 2 years he does not respond to his name, has no words, and lines up toys.", chronic=True)
C("PED-FEVER-INFANT", "Fever in an infant under 3 months", "R50.9", "pediatrics", "paediatric_infection", "infectious_bacterial", (0.05, 0.25), "any", "critical", "emergency_now", "emergency_department",
  ["fever", "poor_feeding", "lethargy_child"], "Fever in a young infant - serious bacterial infection must be excluded", ["Viral illness", "UTI", "Meningitis", "Sepsis"], ["Sepsis", "Meningitis", "UTI"],
  ["Full sepsis evaluation per protocol", "Urine, blood culture, LP as indicated"], ["SRC-WHO-POCKETBOOK-CHILD", IAP], dur="1 day", vit="paed_fever", unsafe=["Paracetamol and observe at home"],
  wrong=["Teething fever"])
C("PED-PARACETAMOL-DOSE-ERROR", "Paracetamol 10-fold dosing error in a toddler", "T39.1X1", "pediatrics", "paediatric_emergency", "iatrogenic", (1, 3), "any", "high", "urgent_same_day", "home_monitoring",
  ["fever", "vomiting"], "Potential paracetamol overdose from mL/drops confusion", ["Viral illness"], ["Hepatotoxicity"],
  ["Calculate mg/kg ingested", "Poison centre/clinician contact", "Paracetamol level and LFT if above threshold"], ["SRC-FDA-LABELS", IAP], dur="2 days", vit="febrile",
  meds=[("paracetamol", "100 mg/mL drops - 5 mL", "every 4 hours")], flags=["paed_dose_error_state"], notes="Weight 11 kg; carer used 5 mL of 100 mg/mL drops instead of 5 mL of 120 mg/5 mL syrup",
  wrong=["More paracetamol needed because fever persists"])
C("NEO-JAUNDICE", "Neonatal hyperbilirubinaemia", "P59.9", "neonatology", "neonatal_jaundice", "haematologic", (0.005, 0.03), "any", "high", "urgent_same_day", "specialist_referral",
  ["yellow_skin_newborn", "poor_feeding"], "Neonatal jaundice requiring bilirubin measurement against phototherapy thresholds", ["Physiological jaundice", "ABO/Rh haemolysis", "G6PD deficiency", "Sepsis", "Biliary atresia (if conjugated)"],
  ["Kernicterus risk", "Biliary atresia (pale stools)"], ["Total serum bilirubin plotted by hours of age", "Blood groups, DAT", "G6PD"], [IAP], dur="day 3 of life", vit="normal",
  labs={"TBIL": 18.6, "DBIL": 0.6, "HB": 13.8, "G6PD": "Normal activity"}, notes="Born at 37 weeks; mother O+, baby A+", wrong=["Sunlight exposure at home is sufficient"],
  unsafe=["Glucose water", "Stopping breastfeeding"], warn=["Yellow palms/soles", "Poor feeding", "Lethargy", "Pale stools"])
C("NEO-SEPSIS", "Neonatal sepsis", "P36.9", "neonatology", "neonatal_sepsis", "infectious_bacterial", (0.005, 0.07), "any", "critical", "emergency_now", "emergency_department",
  ["poor_feeding", "lethargy_child", "fast_breathing_child"], "Possible serious bacterial infection in a neonate", ["Hypoglycaemia", "Congenital heart disease", "Inborn error of metabolism"], ["Septic shock", "Meningitis"],
  ["Blood culture", "Glucose", "Referral for IV antibiotics"], ["SRC-WHO-IMCI", IAP], dur="1 day", vit="paed_sepsis", labs={"GLU_R": 42, "CRP": 46}, wrong=["Baby is just sleepy"])
C("ADO-T1DM-NEW", "New type 1 diabetes in an adolescent", "E10.9", "adolescent_medicine", "adolescent_mental_health", "metabolic", (10, 17), "any", "high", "urgent_same_day", "specialist_referral",
  ["polyuria", "polydipsia", "weight_loss"], "New-onset type 1 diabetes without DKA", ["Type 2 diabetes in obese adolescent", "MODY", "Diabetes insipidus"], ["Evolving DKA"],
  ["Same-day glucose, ketones, VBG", "Paediatric diabetes team"], ["SRC-ADA-SOC-2026", IAP], dur="3 weeks", vit="normal", labs={"GLU_R": 368, "HBA1C": 11.8, "KETONE_B": 1.2, "U_KET": "1+"},
  wrong=["Start metformin and recheck in 3 months"])
C("ADO-SELF-HARM", "Adolescent self-harm", "R45.88", "adolescent_medicine", "adolescent_mental_health", "psychiatric", (13, 18), "F", "critical", "urgent_same_day", "telemedicine",
  ["low_mood", "suicidal_ideation"], "Adolescent with self-harm (cutting) and suicidal thoughts", ["Adjustment disorder", "Depression", "Bullying/abuse"], ["Suicide risk", "Safeguarding/abuse"],
  ["Same-day mental health risk assessment", "Safeguarding assessment", "Means restriction with family"], ["SRC-WHO-MHGAP"], dur="2 months", vit="normal",
  wrong=["Attention-seeking behaviour"], unsafe=["Promising total confidentiality about imminent risk"], flags=["suicide_risk", "safeguarding"])
# ------------------------------------------------------------------ geriatrics / orthopaedics / sports / pain / rehab / preventive
C("GER-FALL-HIP-FRACTURE", "Neck of femur fracture after fall", "S72.001", "orthopedics", "trauma_fracture", "traumatic", (70, 95), "F", "high", "emergency_now", "emergency_department",
  ["limb_pain_trauma", "inability_bear_weight"], "Fractured neck of femur after a fall", ["Pubic ramus fracture", "Hip contusion", "Pathological fracture"], ["Fall cause: syncope, arrhythmia, stroke, hypoglycaemia, drug effect"],
  ["Hip X-ray (MRI if X-ray negative but suspicion high)", "Cause-of-fall assessment incl. ECG and medicines", "Orthogeriatric care"], ["SRC-AGS-BEERS-2023", ST], dur="4 hours", vit="tachy",
  exam=["Right leg shortened and externally rotated"], img=[("xray", "Displaced subcapital fracture right femoral neck", "Intracapsular hip fracture")], meds=[("alprazolam", "0.5 mg", "HS"), ("amlodipine", "10 mg", "OD")],
  flags=["trauma", "falls"], wrong=["Bruise; rest at home"])
C("GER-ORTHOSTATIC-FALLS", "Recurrent falls from orthostatic hypotension (polypharmacy)", "I95.1", "geriatrics", "falls", "drug_induced", (70, 92), "any", "moderate", "soon_days", "opd",
  ["dizziness", "syncope"], "Medication-related orthostatic hypotension causing falls", ["Arrhythmia", "Autonomic neuropathy", "Parkinsonism", "Dehydration"], ["Arrhythmic syncope"],
  ["Lying/standing BP", "ECG", "Medication review (alpha-blocker, diuretic, sedatives)"], ["SRC-AGS-BEERS-2023"], dur="2 months", vit="orthostatic",
  meds=[("tamsulosin", "0.4 mg", "OD"), ("furosemide", "40 mg", "OD"), ("amlodipine", "10 mg", "OD"), ("clonazepam", "0.5 mg", "HS")], flags=["falls"], wrong=["Old age weakness"])
C("GER-FRAILTY-POLYPHARMACY", "Frailty with 11-drug polypharmacy and prescribing cascade", "Z79.899", "geriatrics", "polypharmacy", "drug_induced", (78, 95), "any", "moderate", "soon_days", "long_term_follow_up",
  ["fatigue", "dizziness", "constipation", "memory_loss"], "Polypharmacy with potentially inappropriate medicines and a prescribing cascade", ["Hypothyroidism", "Depression", "Early dementia"], ["Drug-induced delirium/falls"],
  ["Structured medication review", "Renal function", "Deprescribing plan with prescriber"], ["SRC-AGS-BEERS-2023"], dur="6 months", vit="normal", labs={"CREAT": 1.3, "EGFR": 40, "NA": 133},
  meds=[("amlodipine", "10 mg", "OD"), ("furosemide", "20 mg", "OD"), ("glimepiride", "2 mg", "OD"), ("amitriptyline", "25 mg", "HS"), ("chlorpheniramine", "4 mg", "BD"),
        ("omeprazole", "20 mg", "OD"), ("aspirin", "75 mg", "OD"), ("ibuprofen", "400 mg", "PRN"), ("alprazolam", "0.25 mg", "HS"), ("calcium_vitd", None, "BD"), ("paracetamol", "650 mg", "TDS")],
  notes="Furosemide was started for ankle swelling caused by amlodipine (prescribing cascade)", flags=["falls"])
C("ORT-ANKLE-SPRAIN", "Ankle sprain (Ottawa negative)", "S93.401", "sports_medicine", "sports_injury", "traumatic", (15, 50), "any", "low", "routine", "primary_care",
  ["limb_pain_trauma"], "Lateral ankle ligament sprain", ["Ankle fracture", "Fifth metatarsal base fracture", "Achilles rupture"], ["Fracture (Ottawa rules)"],
  ["Ottawa ankle rules", "X-ray only if criteria met"], ["SRC-OTTAWA"], dur="1 day", vit="normal", neg=["Can walk 4 steps", "No bony tenderness at malleoli or 5th metatarsal"], tx=["nsaid"],
  wrong=["X-ray mandatory for every ankle injury"])
C("ORT-ACL", "Anterior cruciate ligament tear", "S83.511", "sports_medicine", "sports_injury", "traumatic", (16, 40), "any", "low", "soon_days", "specialist_referral",
  ["joint_swelling", "limb_pain_trauma"], "ACL rupture", ["Meniscal tear", "Patellar dislocation", "Tibial plateau fracture"], ["Fracture"],
  ["Lachman test", "X-ray to exclude fracture", "MRI knee", "Sports medicine/orthopaedics"], ["SRC-OTTAWA"], dur="1 week", vit="normal", story="I twisted my knee while landing in basketball, heard a pop and it swelled within hours.",
  img=[("mri", "Complete ACL tear with bone bruise lateral femoral condyle", "ACL rupture")])
C("ORT-OA-KNEE", "Knee osteoarthritis", "M17.0", "orthopedics", "joint_disease", "degenerative", (50, 85), "F", "low", "routine", "opd",
  ["joint_pain"], "Bilateral knee osteoarthritis", ["Inflammatory arthritis", "Gout/pseudogout", "Referred hip pain"], ["Septic arthritis if acute hot joint"],
  ["Clinical diagnosis", "Weight-bearing X-ray if needed", "Physiotherapy"], [ST], dur="3 years", vit="normal", img=[("xray", "Medial joint space narrowing with osteophytes, KL grade 3", "Osteoarthritis")],
  tx=["nsaid", "paracetamol"], chronic=True, wrong=["MRI required for diagnosis"])
C("ORT-COMPARTMENT", "Acute compartment syndrome", "T79.A21", "orthopedics", "trauma_fracture", "traumatic", (16, 50), "M", "critical", "emergency_now", "emergency_department",
  ["limb_pain_trauma", "numbness_feet"], "Acute compartment syndrome after tibial fracture", ["Fracture pain", "DVT", "Nerve injury"], ["Muscle necrosis"],
  ["Urgent orthopaedic review", "Release tight casts/dressings", "Compartment pressure if available"], [ST], dur="8 hours", vit="tachy", exam=["Pain on passive toe stretch", "Tense calf"],
  hx=["Tibial shaft fracture in plaster since morning"], wrong=["Normal fracture pain - more painkillers"], flags=["trauma"])
C("ORT-SPINAL-TB", "Spinal tuberculosis (Pott disease)", "A18.01", "orthopedics", "bone_infection", "infectious_bacterial", (15, 60), "any", "high", "soon_days", "specialist_referral",
  ["back_pain", "fever", "weight_loss", "night_sweats"], "Tuberculous spondylodiscitis", ["Pyogenic spondylodiscitis", "Metastasis", "Myeloma", "Osteoporotic fracture"], ["Cord compression"],
  ["MRI spine", "CT-guided biopsy (histology, NAAT)", "ESR/CRP", "Chest X-ray"], ["SRC-NTEP-CTD", ST], dur="3 months", vit="febrile", labs={"ESR": 78, "CRP": 36},
  img=[("mri", "T11-T12 spondylodiscitis with paravertebral and epidural abscess", "Features favour tuberculosis")], wrong=["Mechanical back pain"])
C("ORT-OSTEOMYELITIS-CHILD", "Acute osteomyelitis in a child", "M86.169", "orthopedics", "paediatric_orthopaedics", "infectious_bacterial", (2, 12), "any", "high", "urgent_same_day", "hospital_admission",
  ["bone_pain", "fever", "inability_bear_weight"], "Acute haematogenous osteomyelitis of the distal femur", ["Septic arthritis", "Transient synovitis", "Leukaemia", "Ewing sarcoma"], ["Septic arthritis", "Malignancy"],
  ["Blood culture", "CRP/ESR", "MRI", "Orthopaedic review"], [IAP], dur="4 days", vit="febrile", labs={"CRP": 96, "ESR": 70, "WBC": 15.8}, tx=["antibiotic"], wrong=["Growing pains"])
C("PAIN-CHRONIC-LBP-OPIOID", "Chronic low back pain with escalating tramadol use", "M54.50", "pain_medicine", "opioid_stewardship", "musculoskeletal", (35, 65), "any", "moderate", "soon_days", "opd",
  ["back_pain", "low_mood", "insomnia"], "Chronic primary low back pain with problematic opioid use", ["Inflammatory back pain", "Spinal infection/malignancy (red flags absent)"], ["Opioid use disorder", "Serotonin syndrome risk with SSRI"],
  ["Pain and function assessment", "Opioid stewardship plan", "Multidisciplinary rehabilitation"], ["SRC-AGS-BEERS-2023", "SRC-FDA-LABELS"], dur="2 years", vit="normal",
  meds=[("tramadol", "100 mg", "TDS"), ("escitalopram", "10 mg", "OD"), ("pregabalin", "75 mg", "BD")], neg=["No weight loss, fever, or neurological deficit"], chronic=True)
C("REHAB-POST-STROKE", "Post-stroke spasticity and dysphagia (rehabilitation)", "I69.391", "rehabilitation", "stroke_rehab", "neurological", (55, 85), "any", "moderate", "soon_days", "long_term_follow_up",
  ["unilateral_weakness", "dysphagia"], "Post-stroke disability with dysphagia (aspiration risk)", ["Recurrent stroke", "Depression post-stroke"], ["Aspiration pneumonia", "Recurrent stroke if secondary prevention lapses"],
  ["Swallow assessment", "Secondary prevention adherence", "Physiotherapy/OT/speech therapy"], ["SRC-AHA-ASA-AIS-2026"], dur="3 months after stroke", vit="normal",
  meds=[("aspirin", "75 mg", "OD"), ("atorvastatin", "40 mg", "OD at night")], chronic=True, warn=["Coughing while eating", "Fever", "New weakness"])
C("PREV-CVD-RISK", "Cardiovascular risk assessment (asymptomatic)", "Z13.6", "preventive_medicine", "cardiovascular_risk", "preventive", (40, 70), "M", "low", "routine", "primary_care",
  ["fatigue"], "Asymptomatic adult with elevated cardiovascular risk (smoker, dyslipidaemia, prediabetes)", ["Familial hypercholesterolaemia"], ["Undiagnosed hypertension/diabetes"],
  ["BP", "Lipids, HbA1c", "Risk calculation (population-appropriate)", "Smoking cessation"], ["SRC-WHO-PEN", "SRC-MOHFW-NPCDCS"], dur="health check", vit="htn_mild",
  labs={"LDL": 172, "HDL": 34, "TG": 210, "HBA1C": 6.1, "CREAT": 0.9}, tx=["statin"], chronic=True, hx=["Smoker 15 cigarettes/day", "Father had MI at 48"])
C("PREV-FH", "Familial hypercholesterolaemia", "E78.01", "clinical_genetics", "single_gene", "genetic", (20, 45), "any", "moderate", "soon_days", "specialist_referral",
  ["fatigue"], "Probable familial hypercholesterolaemia", ["Secondary dyslipidaemia (hypothyroidism, nephrotic syndrome)"], ["Premature coronary disease", "Affected relatives"],
  ["Exclude secondary causes (TSH, urine protein, LFT)", "Cascade family screening", "Genetic testing if available"], [ST], dur="screening", vit="normal",
  labs={"LDL": 248, "TC": 330, "TSH": 1.9, "U_PROT": "Nil"}, exam=["Achilles tendon xanthomata"], hx=["Brother had MI at 38"], rare=True, chronic=True)
C("OCC-LEAD", "Occupational lead poisoning", "T56.0", "occupational_medicine", "occupational_toxicology", "occupational", (20, 55), "M", "moderate", "soon_days", "opd",
  ["abd_pain_diffuse", "constipation", "fatigue", "memory_loss"], "Chronic lead toxicity (battery recycling work)", ["IBS", "Porphyria", "Iron-deficiency anaemia"], ["Encephalopathy"],
  ["Blood lead level", "CBC with smear (basophilic stippling)", "Renal function", "Workplace exposure control"], [ST], dur="4 months", vit="htn_mild",
  labs={"HB": 10.1, "PERIPH_SMEAR": "Basophilic stippling", "CREAT": 1.3}, hx=["Informal battery recycling unit, 6 years"], rare=True, wrong=["Acidity/gastritis"])
C("PH-CHOLERA-OUTBREAK", "Cholera (outbreak setting)", "A00.9", "public_health", "outbreak", "infectious_bacterial", (5, 70), "any", "critical", "emergency_now", "rural_health_centre",
  ["diarrhea", "vomiting", "dizziness"], "Severe dehydrating watery diarrhoea - cholera suspected in a cluster", ["Viral gastroenteritis", "Food poisoning"], ["Hypovolaemic shock", "Outbreak (notifiable)"],
  ["Rapid rehydration", "Stool culture/RDT", "Notify public health (IDSP)", "Water source investigation"], [ST], dur="12 hours", vit="shock", story="Rice-water stools many times since morning; three neighbours have the same.",
  labs={"K": 3.0, "HCO3": 14, "CREAT": 1.8}, wrong=["Antidiarrhoeal medicine"], unsafe=["Loperamide"], peds=True, flags=["notifiable"])
