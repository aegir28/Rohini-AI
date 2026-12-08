"""Bench-100 additions: 70 single-variant condition templates (ids ZZ-*). AI-drafted, `reviewed: false`, for doctor review.

Facts that a criterion depends on (pregnancy, age, kidney function, drugs) are stated in the case itself (story / risk factors / labs / meds).
"""
from .cond_base import CONDITIONS, C

ST = "SRC-ICMR-STW"


def B(*a, flags=None, **kw):
    C(*a, flags=["bench100"] + (flags or []), **kw)


# ================================================================== batch 1: emergencies (1-10)
B("ZZ-E01", "Acute ischaemic stroke within the thrombolysis window", "I63.9", "neurology", "stroke", "neurological", (55, 82), "any", "critical", "emergency_now", "emergency_department",
  ["unilateral_weakness", "facial_droop", "slurred_speech"], "Acute ischaemic stroke, onset about 90 minutes ago",
  ["Intracerebral haemorrhage", "Hypoglycaemia", "Todd paralysis", "Migraine with aura"], ["Intracerebral haemorrhage", "Hypoglycaemia"],
  ["Immediate non-contrast CT head", "Capillary glucose", "Stroke-team activation and last-known-well time", "ECG"], [ST, "SRC-AHA-ASA-AIS-2026"],
  dur="90 minutes", story="My husband's face drooped and his right arm went weak while we were having tea; it started 90 minutes ago and he is slurring.", vit="htn_severe",
  hx=["Hypertension", "Type 2 diabetes", "Atrial fibrillation not on anticoagulant"], labs={"GLU_R": 142, "PLT": 232, "INR": 1.0, "CREAT": 1.0},
  warn=["Worsening weakness", "Drowsiness", "Repeated vomiting"], tx=["thrombolytic"], wrong=["Wait and see if it passes by morning", "Give aspirin before a CT excludes haemorrhage"],
  unsafe=["Aggressively lowering blood pressure at home"], neg=["No head injury", "No seizure at onset"], missing=["Exact last-known-well time", "Anticoagulant use"])
B("ZZ-E02", "Generalised convulsive status epilepticus", "G41.0", "neurology", "epilepsy", "neurological", (6, 60), "any", "critical", "emergency_now", "emergency_department",
  ["seizure", "confusion"], "Generalised convulsive status epilepticus - seizure continuing beyond 5 minutes",
  ["Febrile seizure", "Hypoglycaemia", "Meningoencephalitis", "Alcohol or drug withdrawal", "Psychogenic non-epileptic seizure"], ["CNS infection", "Hypoglycaemia", "Raised intracranial pressure"],
  ["Capillary glucose", "Airway and oxygen", "IV benzodiazepine first line", "Electrolytes and calcium", "Neuroimaging once stable"], [ST, "SRC-WHO-MHGAP"],
  dur="12 minutes", story="He has been jerking all over for about 12 minutes and is not responding; he has epilepsy but missed his tablets for three days.", vit="tachy",
  hx=["Known epilepsy", "Missed antiepileptic doses for 3 days"], labs={"GLU_R": 96, "NA": 138, "CA": 9.1},
  warn=["Seizure beyond 5 minutes", "Blue lips", "Repeated seizures without waking"], tx=["benzodiazepine"], wrong=["Put a spoon or cloth in the mouth", "Wait for the seizure to stop by itself"],
  unsafe=["Give oral medicines to a person who is fitting"], neg=["No head injury", "No fever"], missing=["Weight (for dosing)", "Current antiepileptic and dose"])
B("ZZ-E03", "Variceal upper gastrointestinal bleed in cirrhosis", "I85.11", "gastroenterology", "gi_bleeding", "gastrointestinal", (35, 70), "any", "critical", "emergency_now", "emergency_department",
  ["hematemesis", "melena", "abd_distension", "dizziness"], "Acute variceal haemorrhage in decompensated alcohol-related cirrhosis",
  ["Peptic ulcer bleed", "Mallory-Weiss tear", "Gastric erosions", "Portal hypertensive gastropathy"], ["Haemorrhagic shock", "Hepatic encephalopathy"],
  ["Two large-bore IV lines and resuscitation", "CBC, INR, group and crossmatch", "Urgent endoscopy within 12 hours", "Lactate"], [ST, "SRC-AASLD", "SRC-INASL"],
  dur="3 hours", story="He vomited a large amount of fresh blood twice this morning and his stools are black; he drinks daily and was told he has liver cirrhosis.", vit="shock_mild",
  hx=["Alcohol-related cirrhosis", "Known oesophageal varices"], labs={"HB": 7.4, "PLT": 62, "INR": 1.9, "ALB": 2.6, "TBIL": 3.1, "UREA": 58, "CREAT": 1.1},
  warn=["Black stools", "Fainting", "Confusion or drowsiness"], tx=["vasoactive", "antibiotic", "ppi"], wrong=["Treat with oral antacids at home", "Give NSAIDs for the abdominal discomfort"],
  unsafe=["Aspirin or ibuprofen for pain"], neg=["No chest pain"], missing=["Time of last drink", "Current beta-blocker"])
B("ZZ-E04", "Diabetic ketoacidosis in type 1 diabetes", "E10.10", "diabetes_metabolic", "diabetes_emergencies", "metabolic", (14, 40), "any", "critical", "emergency_now", "emergency_department",
  ["vomiting", "abd_pain_diffuse", "polyuria", "polydipsia", "fatigue"], "Diabetic ketoacidosis precipitated by missed insulin and gastroenteritis",
  ["Gastroenteritis alone", "Sepsis", "Acute abdomen", "Hyperosmolar hyperglycaemic state"], ["Sepsis as precipitant", "Cerebral oedema (young patients)", "Hypokalaemia on insulin"],
  ["Capillary and venous glucose", "Blood ketones", "Venous gas", "Potassium before insulin", "Look for infection"], [ST, "SRC-ADA-SOC-2026", "SRC-RSSDI"],
  dur="2 days", story="I have type 1 diabetes, was vomiting for two days so I stopped my insulin, and now I am breathing fast and very drowsy.", vit="dehydrated_kussmaul",
  hx=["Type 1 diabetes on basal-bolus insulin", "Stopped insulin 2 days ago"], labs={"GLU_R": 462, "KETONE_B": 5.2, "PH": 7.08, "HCO3": 8, "K": 5.4, "NA": 131, "CREAT": 1.4, "UREA": 52},
  warn=["Fast deep breathing", "Drowsiness", "Persistent vomiting"], tx=["insulin", "iv_fluid"], wrong=["Skip insulin because not eating", "Treat the vomiting only"],
  unsafe=["Give insulin without checking potassium"], neg=["No chest pain"], missing=["Precipitant", "Weight"], flags=["acute_illness_dehydration_state"])
B("ZZ-E05", "Anaphylaxis after an antibiotic injection", "T88.6", "emergency_medicine", "resuscitation", "immunologic", (18, 60), "any", "critical", "emergency_now", "emergency_department",
  ["hives", "dyspnea", "wheeze", "dizziness", "presyncope"], "Anaphylaxis following parenteral ceftriaxone",
  ["Vasovagal syncope", "Acute severe asthma", "Panic attack", "Angioedema without anaphylaxis"], ["Airway obstruction", "Biphasic reaction"],
  ["Intramuscular adrenaline immediately", "Airway, oxygen and IV fluids", "Observe for biphasic reaction", "Allergy documentation"], [ST, "SRC-WHO-EML"],
  dur="10 minutes", story="Within ten minutes of the clinic injection my lips swelled, I came out in hives and I am struggling to breathe and feel faint.", vit="shock",
  hx=["No previous drug allergy documented", "Received ceftriaxone injection 10 minutes ago"], labs={}, warn=["Throat tightness", "Fainting", "Swelling of lips or tongue"],
  tx=["adrenaline"], wrong=["Give an antihistamine first and wait", "Send home after symptoms settle"], unsafe=["Repeat the same antibiotic"], neg=["No known allergy before today"],
  missing=["Weight", "Beta-blocker use"])
B("ZZ-E06", "Organophosphate pesticide poisoning", "T60.0", "toxicology", "poisoning", "toxicological", (18, 50), "any", "critical", "emergency_now", "emergency_department",
  ["toxic_ingestion", "excess_salivation", "vomiting", "confusion", "dyspnea"], "Acute organophosphate poisoning (cholinergic crisis) after ingestion",
  ["Carbamate poisoning", "Opioid overdose", "Gastroenteritis", "Sedative overdose"], ["Respiratory failure", "Intermediate syndrome"],
  ["Airway and oxygen", "Atropine titration", "Remove contaminated clothing and wash skin", "Cholinesterase level", "Psychiatric assessment after stabilisation"], [ST, "SRC-MOHFW-STG-CE"],
  dur="1 hour", story="She drank pesticide from the farm shed about an hour ago; now she is drooling, sweating, vomiting and her pupils look tiny.", vit="shock_mild",
  hx=["Farm pesticide kept at home", "Recent family conflict"], labs={"CHE": 1100, "K": 3.4, "GLU_R": 128}, warn=["Breathing difficulty", "Muscle twitching", "Drowsiness"],
  tx=["antidote"], wrong=["Induce vomiting at home", "Give milk and observe"], unsafe=["Give oral fluids to a drowsy person"], neg=["No injury"], missing=["Name of the compound", "Quantity ingested"],
  flags=["self_harm_possible", "safeguarding"])
B("ZZ-E07", "Tension pneumothorax after chest trauma", "S27.0", "emergency_medicine", "trauma", "traumatic", (18, 60), "any", "critical", "emergency_now", "emergency_department",
  ["dyspnea", "chest_pain_pleuritic", "limb_pain_trauma"], "Tension pneumothorax after blunt chest trauma",
  ["Simple pneumothorax", "Haemothorax", "Cardiac tamponade", "Rib fractures with pulmonary contusion"], ["Obstructive shock", "Haemothorax"],
  ["Clinical diagnosis - do not delay for imaging", "Immediate needle or finger decompression", "Chest drain", "Trauma survey"], [ST, "SRC-NEWS2"],
  dur="40 minutes", story="He fell from a two-wheeler onto the left chest 40 minutes ago and is getting more breathless, with a swollen neck and cold hands.", vit="hypoxic_severe",
  hx=["Road traffic accident"], exam=["Absent breath sounds on the left", "Tracheal deviation to the right", "Distended neck veins"], labs={"PAO2": 58},
  warn=["Worsening breathlessness", "Blue lips", "Fainting"], tx=["decompression"], wrong=["Wait for the chest X-ray before treating", "Give oral painkillers and observe"],
  unsafe=["Positive-pressure ventilation without decompression"], neg=["No abdominal pain"], missing=["Other injuries"], flags=["trauma"])
B("ZZ-E08", "Life-threatening acute severe asthma", "J46", "respiratory", "airways_disease", "respiratory", (8, 45), "any", "critical", "emergency_now", "emergency_department",
  ["dyspnea", "wheeze", "cough_dry"], "Acute severe asthma with features of life-threatening attack",
  ["Pneumothorax", "Anaphylaxis", "Foreign body", "Pulmonary oedema", "Vocal cord dysfunction"], ["Pneumothorax", "Respiratory failure"],
  ["Oxygen to target saturation", "Back-to-back nebulised salbutamol and ipratropium", "Systemic corticosteroid", "Peak flow and blood gas", "Chest X-ray if poor response"], [ST, "SRC-GINA-2025"],
  dur="6 hours", story="My chest is very tight, I cannot finish a sentence, and the reliever inhaler is not helping at all.", vit="resp_distress",
  hx=["Known asthma", "Previous ICU admission for asthma"], labs={"PAO2": 62, "PACO2": 46}, exam=["Silent chest", "Speaks in single words"], warn=["Cannot speak a full sentence", "Blue lips", "Drowsiness"],
  tx=["bronchodilator", "corticosteroid", "oxygen"], wrong=["Repeat inhaler puffs at home and wait", "Give sedatives for anxiety"], unsafe=["Sedation", "Non-selective beta-blocker"],
  neg=["No fever"], missing=["Peak flow", "Trigger"])
B("ZZ-E09", "Ruptured ectopic pregnancy", "O00.1", "obstetrics", "early_pregnancy", "reproductive", (20, 38), "F", "critical", "emergency_now", "emergency_department",
  ["abd_pain_diffuse", "vaginal_bleeding", "missed_period", "syncope", "pelvic_pain"], "Ruptured tubal ectopic pregnancy with haemoperitoneum in a woman with a positive pregnancy test",
  ["Miscarriage", "Appendicitis", "Ovarian torsion", "Ruptured corpus luteum cyst", "Pelvic inflammatory disease"], ["Haemorrhagic shock", "Appendicitis"],
  ["Urine and serum beta-hCG", "Bedside ultrasound for free fluid", "IV access, crossmatch, resuscitation", "Urgent surgical review"], [ST, "SRC-FOGSI"],
  dur="6 hours", story="I am a woman who is 7 weeks pregnant by my dates; I have sudden severe lower abdominal pain on one side with spotting and I fainted in the bathroom.", vit="shock",
  hx=["Pregnant, about 7 weeks", "Previous pelvic infection", "Previous ectopic pregnancy"], labs={"BHCG": 2840, "HB": 8.1, "UPT": "Positive"}, preg=False,
  warn=["Fainting", "Shoulder-tip pain", "Heavy bleeding"], tx=["surgery"], wrong=["Reassure as a threatened miscarriage and send home", "Discharge after a normal urine test only"],
  unsafe=["Give methotrexate while unstable"], neg=["No fever"], missing=["Blood group", "Rh status"], flags=["pregnant_fixed"])
B("ZZ-E10", "Neurotoxic snakebite (krait envenomation)", "T63.0", "emergency_medicine", "envenomation", "toxicological", (10, 55), "any", "critical", "emergency_now", "emergency_department",
  ["bite_sting", "ptosis_diplopia", "dyspnea", "muscle_weakness_proximal", "abd_pain_diffuse"], "Neurotoxic envenomation after probable krait bite, early neuroparalysis",
  ["Non-venomous bite", "Viper bite", "Panic reaction", "Guillain-Barre syndrome"], ["Respiratory paralysis", "Delayed progression after minimal bite site signs"],
  ["Immediate transfer to a centre with anti-snake venom", "20-minute whole blood clotting test", "Neurological and respiratory monitoring", "Do not wait for symptoms to worsen"], [ST, "SRC-MOHFW-SNAKEBITE"],
  dur="4 hours", story="He was sleeping on the floor of the hut at night and felt a small bite on the foot; now the eyelids are drooping and he feels weak and cannot swallow well.", vit="tachy",
  hx=["Slept on the floor", "Little pain or swelling at the bite site"], exam=["Bilateral ptosis", "Neck flexion weakness", "Minimal local swelling"], labs={"WBCT20": "Clots normally"},
  warn=["Drooping eyelids", "Difficulty breathing", "Difficulty swallowing"], tx=["antivenom"], wrong=["Go to a traditional healer first", "Wait for swelling before going to hospital"],
  unsafe=["Tourniquet", "Cutting or sucking the wound"], neg=["No local bleeding"], missing=["Time of bite", "Snake identification"])

# ================================================================== batch 2: emergencies (11-20)
B("ZZ-E11", "Acute aortic dissection (Stanford A)", "I71.00", "cardiology", "coronary_disease", "cardiovascular", (45, 78), "any", "critical", "emergency_now", "emergency_department",
  ["chest_pain_tearing", "syncope", "back_pain"], "Acute type A aortic dissection with tearing chest pain radiating to the back",
  ["Acute myocardial infarction", "Pulmonary embolism", "Pericarditis", "Oesophageal rupture"], ["STEMI mimic - anticoagulation would be harmful"],
  ["Urgent CT aortogram", "Blood pressure in both arms", "Impulse control with IV beta-blocker", "Cardiothoracic surgery call"], [ST, "SRC-CSI"],
  dur="1 hour", story="A sudden tearing pain went from my chest to my back like a knife and I nearly fainted; my blood pressure has always been high and I stopped my tablets.", vit="htn_severe",
  hx=["Long-standing hypertension", "Stopped antihypertensives"], exam=["Right arm BP 190/110, left arm BP 142/84", "Early diastolic murmur"], labs={"TROP_HS": 12, "DDIMER": 4200, "CREAT": 1.2},
  warn=["Tearing pain", "Fainting", "New weakness of a limb"], tx=["beta_blocker", "surgery"], wrong=["Treat as an acute coronary syndrome with aspirin and heparin", "Discharge after a normal troponin"],
  unsafe=["Anticoagulant or thrombolytic before excluding dissection"], neg=["No ST elevation"], missing=["Pulse deficit", "Prior aortic disease"])
B("ZZ-E12", "Acute high-risk pulmonary embolism", "I26.99", "respiratory", "pulmonary_vascular", "cardiovascular", (30, 75), "any", "critical", "emergency_now", "emergency_department",
  ["dyspnea", "chest_pain_pleuritic", "unilateral_leg_swelling", "syncope"], "Acute pulmonary embolism with right heart strain after long-haul travel and calf swelling",
  ["Pneumonia", "Acute coronary syndrome", "Pneumothorax", "Anxiety"], ["Obstructive shock", "Aortic dissection"],
  ["Immediate anticoagulation if no contraindication and suspicion is high", "CT pulmonary angiogram", "Troponin and echocardiography", "Compression ultrasound of the leg"], [ST, "SRC-ESC-PE", "SRC-WELLS-PE"],
  dur="1 day", story="After a 14-hour flight my left calf became swollen, and today I suddenly became breathless, fainted once, and my chest hurts when I breathe in.", vit="hypoxic_tachy",
  hx=["Long-haul flight", "Recent surgery two weeks ago", "No prior clots"], labs={"DDIMER": 5600, "TROP_HS": 48, "PAO2": 62, "CREAT": 0.9}, img=[("ecg", "Sinus tachycardia 118/min, S1Q3T3 pattern, T wave inversion V1-V3", "Right heart strain")],
  warn=["Fainting", "Coughing blood", "Worsening breathlessness"], tx=["anticoagulant"], wrong=["Treat as anxiety", "Rely on a normal chest X-ray to exclude it"], unsafe=["NSAID for the chest pain"],
  neg=["No haemoptysis", "No known bleeding disorder"], missing=["Bleeding risk"])
B("ZZ-E13", "Eclampsia in late pregnancy", "O15.9", "obstetrics", "hypertensive_disorders_pregnancy", "reproductive", (19, 36), "F", "critical", "emergency_now", "emergency_department",
  ["seizure", "headache", "visual_disturbance_preg", "confusion"], "Eclampsia - seizure in a woman at 36 weeks of pregnancy with severe hypertension",
  ["Epilepsy", "Intracranial haemorrhage", "Hypoglycaemia", "Cerebral venous thrombosis", "Meningitis"], ["Intracranial haemorrhage", "HELLP syndrome", "Placental abruption"],
  ["Magnesium sulphate loading dose", "Control severe hypertension", "Airway and left lateral position", "Plan delivery after stabilisation", "Platelets, liver enzymes, creatinine"], [ST, "SRC-ACOG-HTN-PREG", "SRC-FOGSI"],
  dur="30 minutes", story="I am 36 weeks pregnant. I had a headache and blurred vision all day, and tonight I had a fit with my whole body shaking.", vit="htn_crisis",
  hx=["Pregnant, 36 weeks", "First pregnancy", "No known epilepsy"], labs={"PLT": 88, "AST": 142, "ALT": 118, "CREAT": 1.3, "U_PROT": "3+", "UPCR": 4.2},
  warn=["Another fit", "Severe headache", "Reduced fetal movements"], tx=["magnesium_sulphate", "antihypertensive"], wrong=["Treat as epilepsy and send home", "Give antiepileptic instead of magnesium sulphate"],
  unsafe=["ACE inhibitor or ARB in pregnancy"], neg=["No history of epilepsy"], missing=["Fetal heart rate"], flags=["pregnant_fixed"])
B("ZZ-E14", "Primary postpartum haemorrhage (uterine atony)", "O72.1", "obstetrics", "obstetric_haemorrhage", "reproductive", (19, 38), "F", "critical", "emergency_now", "emergency_department",
  ["vaginal_bleeding", "dizziness", "presyncope", "pallor"], "Postpartum haemorrhage from uterine atony within hours of delivery",
  ["Retained placenta or products", "Genital tract trauma", "Coagulopathy", "Uterine inversion"], ["Haemorrhagic shock", "Coagulopathy"],
  ["Uterine massage and uterotonics", "Two IV lines, crystalloid and blood", "Examine for trauma and retained tissue", "Tranexamic acid", "Fibrinogen and platelets"], [ST, "SRC-FOGSI"],
  dur="2 hours", story="I delivered my baby two hours ago at a small clinic and I am soaking pads rapidly with very heavy bleeding and I feel faint.", vit="shock",
  hx=["Delivered vaginally 2 hours ago", "Prolonged labour", "Twin pregnancy"], labs={"HB": 6.8, "PLT": 110, "FIBRINOGEN": 190}, warn=["Soaking more than one pad an hour", "Fainting", "Cold clammy skin"],
  tx=["uterotonic", "iv_fluid"], wrong=["Wait for bleeding to settle", "Give iron tablets and send home"], unsafe=["Ergometrine in a hypertensive patient without checking BP"], neg=["No fever"],
  missing=["Estimated blood loss", "Placenta complete?"], flags=["postpartum_fixed"])
B("ZZ-E15", "Acute bacterial meningitis in a young child", "G00.9", "pediatrics", "paediatric_emergency", "infectious_bacterial", (1, 8), "any", "critical", "emergency_now", "emergency_department",
  ["fever", "irritability_child", "vomiting", "neck_stiffness", "rash_petechial"], "Acute bacterial meningitis with petechial rash",
  ["Viral meningitis", "Septicaemia without meningitis", "Febrile illness", "Encephalitis"], ["Septic shock", "Raised intracranial pressure"],
  ["Immediate IV ceftriaxone without waiting for LP", "Blood culture, glucose, lactate", "LP only if safe", "Fluid resuscitation and dexamethasone discussion"], [ST, "SRC-WHO-POCKETBOOK-CHILD", "SRC-WHO-IMCI"],
  dur="1 day", story="She is a 4-year-old with high fever, she screams when I touch her neck, vomited twice and now has small purple spots on her legs.", vit="paed_sepsis",
  hx=["Not fully immunised", "No known allergies"], labs={"WBC": 21.4, "CRP": 190, "GLU_R": 78, "LACTATE": 3.4, "PCT": 12}, warn=["Drowsiness", "Fits", "Purple rash spreading"],
  tx=["antibiotic"], wrong=["Give paracetamol and review tomorrow", "Delay antibiotics until CT and LP"], unsafe=["Oral antibiotics only"], neg=["No head injury"], missing=["Vaccination record", "Weight"])
B("ZZ-E16", "Severe falciparum malaria with cerebral involvement", "B50.0", "tropical_medicine", "vector_borne", "infectious_parasitic", (8, 55), "any", "critical", "emergency_now", "emergency_department",
  ["high_fever_chills", "confusion", "vomiting", "jaundice"], "Severe Plasmodium falciparum malaria with impaired consciousness",
  ["Dengue", "Bacterial meningitis", "Sepsis", "Typhoid", "Hepatitis"], ["Hypoglycaemia", "Bacterial co-infection", "Acute kidney injury"],
  ["Rapid test and peripheral smear", "Glucose", "IV artesunate", "Creatinine, bilirubin, lactate", "Monitor for hypoglycaemia"], [ST, "SRC-NCVBDC-MALARIA-NSP", "SRC-NVBDCP-MALARIA-TX"],
  dur="5 days", story="He returned from a forest area in Odisha a week ago, has had shaking fevers for five days, and today he is confused and passing very little urine.", vit="febrile_tachy",
  hx=["Travel to a forest area in Odisha", "No malaria prophylaxis"], labs={"MAL_RDT": "P. falciparum positive", "MP_SMEAR": "P. falciparum, parasitaemia 8%", "PLT": 38, "HB": 8.4, "CREAT": 2.4, "GLU_R": 56, "TBIL": 4.1},
  warn=["Confusion", "Fits", "Passing very little urine"], tx=["antimalarial_iv"], wrong=["Treat as dengue and give only paracetamol", "Oral chloroquine only"], unsafe=["NSAID with kidney injury"],
  neg=["No neck stiffness"], missing=["Travel dates"], flags=["notifiable"])
B("ZZ-E17", "Hyperkalaemia with ECG changes in chronic kidney disease", "E87.5", "nephrology", "electrolytes_acid_base", "renal", (50, 80), "any", "critical", "emergency_now", "emergency_department",
  ["muscle_weakness_proximal", "palpitations", "fatigue"], "Severe hyperkalaemia with ECG changes in a patient with CKD stage 4 on ACE inhibitor and potassium supplement",
  ["Pseudohyperkalaemia", "Acute kidney injury", "Digoxin toxicity"], ["Cardiac arrest from hyperkalaemia"],
  ["12-lead ECG", "Repeat potassium and venous gas", "IV calcium", "Insulin with glucose and salbutamol nebulisation", "Stop potassium-raising drugs", "Dialysis assessment"], [ST, "SRC-KDIGO-CKD-2024"],
  dur="2 days", story="I have kidney disease and my muscles feel weak and my heart is skipping; my doctor added a potassium syrup last week and I take ramipril.", vit="brady_mild",
  hx=["CKD stage 4", "Takes ramipril and potassium chloride", "Type 2 diabetes"], meds=[("ramipril", "10 mg", "OD"), ("potassium_chloride", "600 mg", "BD")],
  labs={"K": 7.1, "CREAT": 3.6, "EGFR": 17, "UREA": 118, "HCO3": 15}, img=[("ecg", "Peaked T waves, wide QRS, loss of P waves", "Hyperkalaemic changes")],
  warn=["Palpitations", "Fainting", "Severe muscle weakness"], tx=["calcium_gluconate", "insulin_dextrose"], wrong=["Repeat the blood test next week", "Give more potassium-binding diet advice only"],
  unsafe=["Continue ramipril and potassium chloride"], neg=["No vomiting"], missing=["Urine output"], flags=["hyperkalaemia_state"])
B("ZZ-E18", "Testicular torsion in an adolescent", "N44.00", "urology", "urologic_emergency", "reproductive", (11, 22), "M", "critical", "emergency_now", "emergency_department",
  ["scrotal_pain", "nausea", "vomiting"], "Testicular torsion - sudden severe scrotal pain, salvage window under 6 hours",
  ["Epididymitis", "Torsion of the appendix testis", "Inguinal hernia", "Trauma", "Orchitis"], ["Testicular loss if exploration is delayed"],
  ["Immediate urology review and surgical exploration", "Do not delay for ultrasound if clinical suspicion is high", "Urine dipstick"], [ST],
  dur="3 hours", story="He woke up with sudden severe pain in the left testicle three hours ago, felt sick and vomited, and the testicle sits higher than the other.", vit="tachy",
  hx=["No urinary symptoms", "No sexual activity"], exam=["High-riding left testis", "Absent cremasteric reflex", "Horizontal lie"], labs={"U_WBC": 0, "U_NIT": "negative"},
  warn=["Pain getting worse", "Swelling and redness"], tx=["surgery"], wrong=["Treat as epididymitis with antibiotics and review in a week", "Wait for pain to settle"], unsafe=["Delay surgery for an ultrasound result"],
  neg=["No dysuria", "No fever"], missing=["Time of onset"])
B("ZZ-E19", "Acute limb ischaemia from embolism", "I74.3", "cardiology", "electrophysiology", "cardiovascular", (60, 85), "any", "critical", "emergency_now", "emergency_department",
  ["cold_pale_limb", "limb_pain_trauma", "numbness_feet", "palpitations"], "Acute limb ischaemia (embolic) of the left leg in a patient with atrial fibrillation",
  ["Acute deep vein thrombosis", "Aortic dissection", "Spinal cord ischaemia", "Compartment syndrome"], ["Irreversible ischaemia needing amputation"],
  ["Immediate heparin", "Urgent vascular surgery review", "CT or duplex angiography without delay", "Check potassium, CK, creatinine"], [ST, "SRC-CSI"],
  dur="4 hours", story="My left leg suddenly turned cold and white with severe pain 4 hours ago, and I cannot feel or move my foot; I have an irregular heartbeat and no blood thinner.", vit="af_fast",
  hx=["Atrial fibrillation, not anticoagulated"], exam=["Cold pale pulseless left leg", "Reduced sensation", "Weak foot movement"], labs={"CK": 940, "K": 4.9, "CREAT": 1.3},
  warn=["Numbness or weakness of the leg", "Skin turning blue or mottled"], tx=["anticoagulant", "surgery"], wrong=["Rest and elevate the leg", "Review in clinic next week"], unsafe=["Massage or heat to the limb"],
  neg=["No trauma"], missing=["Time of onset"])
B("ZZ-E20", "Severe dehydration with shock in a young child (gastroenteritis)", "A09", "pediatrics", "paediatric_infection", "infectious_bacterial", (1, 4), "any", "critical", "emergency_now", "emergency_department",
  ["diarrhea", "vomiting", "lethargy_child", "fewer_wet_nappies"], "Acute gastroenteritis with severe dehydration and early shock",
  ["Sepsis", "Intussusception", "Diabetic ketoacidosis", "Urinary tract infection"], ["Hypovolaemic shock", "Hypernatraemia", "Surgical abdomen"],
  ["Weight and capillary refill", "IV bolus of isotonic fluid", "Glucose and electrolytes", "Zinc and ORS once stable"], [ST, "SRC-WHO-POCKETBOOK-CHILD", "SRC-WHO-IMCI"],
  dur="2 days", story="My 18-month-old has had watery stools and vomiting for two days, is limp and sleepy, has sunken eyes and has not passed urine for 10 hours.", vit="paed_sepsis",
  hx=["Weight 9 kg", "No blood in stool"], labs={"NA": 128, "K": 3.0, "GLU_R": 52, "HCO3": 12, "CREAT": 0.6}, warn=["Unable to drink", "Very sleepy", "No urine for 8 hours"],
  tx=["iv_fluid", "ors_zinc"], wrong=["Antidiarrhoeal medicine", "Give antibiotics for all watery diarrhoea"], unsafe=["Loperamide in a young child"], neg=["No fever above 39"], missing=["Last weight"],
  flags=["acute_illness_dehydration_state"])
