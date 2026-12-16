from .cond_base import C

ST = "SRC-ICMR-STW"
# ------------------------------------------------------------------ general practice
C("GP-VIRAL-URTI", "Acute viral upper respiratory tract infection", "J06.9", "general_practice", "acute_minor_illness", "infectious_viral", (5, 65), "any", "low", "routine", "telemedicine",
  ["sore_throat", "nasal_block", "cough_dry", "fever"], "Self-limiting viral upper respiratory infection", ["Streptococcal pharyngitis", "Influenza", "COVID-19", "Allergic rhinitis"],
  ["Epiglottitis/peritonsillar abscess (if drooling, stridor, trismus)", "Pneumonia (if breathless)"], ["Clinical assessment", "Centor/FeverPAIN-type assessment if sore throat dominant"], [ST],
  dur="3 days", vit="febrile", neg=["No breathlessness", "Able to swallow", "No drooling"], tx=["paracetamol"], wrong=["Antibiotics are needed for a cold"], unsafe=["Azithromycin 'to be safe'"],
  peds=True, warn=["Breathing difficulty", "Unable to swallow", "Fever > 5 days", "Drowsiness"])
C("GP-ISOLATED-HIGH-BP", "Single elevated clinic blood pressure (unconfirmed hypertension)", "R03.0", "general_practice", "preventive_screening", "cardiovascular", (30, 70), "any", "low", "routine", "primary_care",
  ["headache"], "Elevated blood pressure reading not yet confirmed as hypertension", ["White-coat hypertension", "Essential hypertension", "Pain/anxiety-related rise"], ["Hypertensive urgency/emergency symptoms"],
  ["Repeat with correct technique", "Home or ambulatory BP monitoring", "Cardiovascular risk assessment"], ["SRC-AHA-ACC-HBP-2025", "SRC-WHO-PEN"], dur="1 week", vit="htn_mild",
  wrong=["Lifelong antihypertensive from one reading"], chronic=True, alt=["Possible stage 1/2 hypertension pending out-of-office confirmation"], missing=["Home BP readings"])
C("GP-INCIDENTAL-ALT", "Mildly raised ALT on a routine health check", "R74.01", "general_practice", "chronic_disease_review", "gastrointestinal", (25, 60), "any", "low", "routine", "opd",
  ["fatigue"], "Mild isolated ALT elevation - common causes to be assessed", ["MASLD (fatty liver)", "Alcohol", "Drug/supplement effect", "Hepatitis B/C", "Muscle injury"], ["Chronic viral hepatitis"],
  ["Repeat LFT", "Alcohol and supplement history", "HBsAg, anti-HCV", "Ultrasound if persistent"], ["SRC-AASLD", "SRC-INASL"], dur="incidental", vit="normal",
  labs={"ALT": 62, "AST": 38, "ALP": 90, "TBIL": 0.8, "ALB": 4.4}, wrong=["Liver disease requiring liver tonic"], unsafe=["Herbal 'liver detox' products"], flags=["edge_abnormal_not_significant"])
C("GP-HEALTH-CHECK-NORMAL", "Normal health check with anxious patient", "Z00.00", "general_practice", "preventive_screening", "preventive", (25, 55), "any", "low", "routine", "opd",
  ["anxiety"], "Normal screening results; no disease identified", ["Health anxiety", "Thyroid dysfunction (excluded)"], ["Over-investigation harms"],
  ["Age-appropriate screening schedule", "Reassurance with explanation of ranges"], ["SRC-MOHFW-NPCDCS", "SRC-WHO-PEN"], dur="annual check", vit="normal",
  labs={"HB": 13.8, "GLU_F": 92, "HBA1C": 5.3, "TSH": 2.1, "CREAT": 0.9, "LDL": 96, "ALT": 22, "VITD": 26}, notes="Vitamin D 26 ng/mL is mildly below the printed range",
  wrong=["Calling a mildly low vitamin D a disease that explains all symptoms"], flags=["edge_abnormal_not_significant"])
# ------------------------------------------------------------------ anaesthesiology
C("ANA-PREOP-DAPT", "Pre-operative assessment: elective surgery soon after coronary stent", "Z01.818", "anesthesiology", "perioperative_assessment", "cardiovascular", (45, 80), "any", "high", "soon_days", "specialist_referral",
  ["chest_pain_pressure"], "Elective non-cardiac surgery planned 3 months after drug-eluting stent on dual antiplatelet therapy", ["Stable coronary disease", "Unrecognised active ischaemia"],
  ["Stent thrombosis if antiplatelets stopped", "Surgical bleeding"], ["Cardiology-surgery-anaesthesia joint decision on timing and antiplatelet plan", "ECG", "Functional capacity assessment"], [ST, "SRC-CSI"],
  dur="surgery planned next week", vit="normal", meds=[("aspirin", "75 mg", "OD"), ("clopidogrel", "75 mg", "OD"), ("atorvastatin", "40 mg", "OD at night")],
  hx=["Drug-eluting stent 3 months ago"], wrong=["Stop both antiplatelets 7 days before any surgery"], unsafe=["Patient stopping clopidogrel on own before surgery"], notes="Elective hernia repair planned")
C("ANA-SUX-APNOEA", "Prolonged apnoea after suxamethonium (pseudocholinesterase deficiency)", "T88.59", "anesthesiology", "anaesthetic_complications", "genetic", (18, 60), "any", "high", "soon_days", "postoperative",
  ["fatigue"], "Suxamethonium apnoea due to butyrylcholinesterase deficiency (post-event review)", ["Residual non-depolarising block", "Opioid effect", "Myasthenia"], ["Recurrence with future anaesthesia; relatives at risk"],
  ["Plasma cholinesterase activity and genotype", "Alert card", "Family testing"], [ST], dur="surgery 2 days ago", vit="normal", labs={"CHE": 1200}, rare=True,
  notes="Required 4 hours of postoperative ventilation after a short procedure", wrong=["Anaesthetic overdose by the team"])
C("ANA-MALIGNANT-HYPERTHERMIA", "Malignant hyperthermia (history and family risk)", "T88.3", "anesthesiology", "anaesthetic_complications", "genetic", (10, 60), "any", "critical", "soon_days", "specialist_referral",
  ["fever", "muscle_weakness_proximal"], "Personal/family history suggestive of malignant hyperthermia susceptibility before planned surgery", ["Neuroleptic malignant syndrome", "Sepsis", "Thyroid storm"],
  ["Fatal MH reaction with triggering agents"], ["Anaesthesia team informed pre-operatively", "Trigger-free anaesthetic planning", "Specialist susceptibility testing / genetics"], [ST], dur="pre-op visit",
  vit="normal", story="My brother developed very high fever and stiff muscles during an operation and needed ICU; I am having surgery next month.", rare=True,
  wrong=["Not relevant because it happened to a relative"])
# ------------------------------------------------------------------ immunology
C("IMM-CVID", "Common variable immunodeficiency", "D83.9", "immunology", "primary_immunodeficiency", "immunologic", (15, 50), "any", "moderate", "soon_days", "specialist_referral",
  ["cough_productive", "fever", "diarrhea"], "Recurrent sinopulmonary infections with hypogammaglobulinaemia - CVID suspected", ["Secondary hypogammaglobulinaemia (drugs, nephrotic, lymphoma)", "Bronchiectasis from TB", "HIV", "Cystic fibrosis"],
  ["Lymphoma", "Bronchiectasis progression"], ["Serum IgG/IgA/IgM", "Vaccine antibody responses", "Exclude secondary causes (HIV, urine protein, lymphoma)", "Immunology referral"], [ST], dur="3 years",
  vit="febrile", labs={"IGG": 240, "IGA": 12, "HIV": "Non-reactive", "U_PROT": "Nil", "WBC": 6.8}, hx=["Pneumonia 4 times in 3 years", "Chronic sinusitis"], rare=True, chronic=True,
  wrong=["Weak immunity - multivitamins"])
C("IMM-HAE", "Hereditary angioedema", "D84.1", "immunology", "primary_immunodeficiency", "immunologic", (12, 45), "any", "high", "urgent_same_day", "specialist_referral",
  ["drooling_trismus", "abd_pain_diffuse"], "Recurrent angioedema without urticaria - hereditary angioedema suspected", ["ACE-inhibitor angioedema", "Allergic angioedema", "Acquired C1-inhibitor deficiency"],
  ["Laryngeal attack (airway)"], ["C4 level, C1-inhibitor level and function", "Family history", "Immunology referral and emergency plan"], [ST], dur="recurrent for 5 years", vit="normal",
  hx=["Mother had similar swellings"], rare=True, wrong=["Allergy - antihistamines and steroids will prevent attacks"], warn=["Throat or tongue swelling", "Voice change", "Breathing difficulty"])
