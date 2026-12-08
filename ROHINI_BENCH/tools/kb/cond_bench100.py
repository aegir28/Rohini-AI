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
