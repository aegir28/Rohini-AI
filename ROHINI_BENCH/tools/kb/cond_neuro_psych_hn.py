from .cond_base import C

ST = "SRC-ICMR-STW"
MH = "SRC-WHO-MHGAP"
# ------------------------------------------------------------------ neurology / neurosurgery
C("NEU-STROKE-ISCH", "Acute ischaemic stroke", "I63.9", "neurology", "stroke", "cardiovascular", (45, 90), "any", "critical", "emergency_now", "emergency_department",
  ["unilateral_weakness", "facial_droop", "slurred_speech"], "Acute ischaemic stroke within the thrombolysis window", ["Intracerebral haemorrhage", "Hypoglycaemia", "Todd's paresis", "Migraine with aura"],
  ["Intracerebral haemorrhage", "Hypoglycaemia mimic"], ["Immediate non-contrast CT/MRI brain", "Capillary glucose", "Time last known well", "CT angiography for large-vessel occlusion"],
  ["SRC-AHA-ASA-AIS-2026", ST], dur="70 minutes", story="My father suddenly could not lift his right arm and his speech became slurred during breakfast.", vit="htn_mild",
  labs={"GLU_R": 132, "PLT": 240, "INR": 1.0}, img=[("ct", "No haemorrhage; subtle loss of grey-white differentiation left insula", "Early ischaemic change, no bleed")],
  warn=["Any new weakness, facial droop or speech difficulty: call emergency immediately"], tx=["antiplatelet", "statin", "anticoagulant"],
  wrong=["Waiting to see if it improves", "Labelling as Bell's palsy"], unsafe=["Giving aspirin before brain imaging", "Advising home remedies or oil massage"],
  atyp=dict(sx=["vertigo", "vomiting", "dizziness"], note="Posterior circulation stroke presenting with vertigo and vomiting (missed as 'gastric')"), hx=["Atrial fibrillation not on anticoagulation"])
C("NEU-TIA", "Transient ischaemic attack", "G45.9", "neurology", "stroke", "cardiovascular", (45, 90), "any", "high", "urgent_same_day", "opd",
  ["unilateral_weakness", "slurred_speech"], "Transient ischaemic attack (resolved focal deficit)", ["Migraine aura", "Focal seizure", "Hypoglycaemia"], ["Imminent stroke"],
  ["Urgent specialist assessment", "Brain imaging", "Carotid Doppler", "ECG/Holter for AF", "Lipids, glucose"], ["SRC-AHA-ASA-AIS-2026", ST], dur="yesterday, lasted 20 minutes", vit="htn_mild",
  img=[("doppler", "70-80% stenosis of left internal carotid artery", "Significant left ICA stenosis")], tx=["antiplatelet", "statin"], wrong=["Symptoms resolved so no action needed"], hx=["Smoker", "Hypertension"])
C("NEU-SAH", "Subarachnoid haemorrhage", "I60.9", "neurosurgery", "neuro_oncology", "cardiovascular", (25, 70), "any", "critical", "emergency_now", "emergency_department",
  ["thunderclap_headache", "vomiting", "neck_stiffness", "photophobia"], "Suspected aneurysmal subarachnoid haemorrhage", ["Migraine", "Meningitis", "Reversible cerebral vasoconstriction syndrome", "Cervical artery dissection"],
  ["Subarachnoid haemorrhage"], ["Non-contrast CT brain urgently", "Lumbar puncture if CT negative beyond 6 h", "CT angiography"], [ST], dur="3 hours",
  vit="htn_mild", img=[("ct", "Hyperdense blood in basal cisterns and Sylvian fissures", "Subarachnoid haemorrhage")], wrong=["Migraine - take painkiller and sleep"],
  unsafe=["Advising strong analgesic and rest at home"], warn=["Drowsiness", "Seizure", "Weakness"],
  atyp=dict(sx=["headache", "neck_pain"], note="Sentinel headache: sudden severe headache resolving partially, normal examination"))
C("NEU-MENINGITIS-BACT", "Acute bacterial meningitis", "G00.9", "neurology", "neuroinfection", "infectious_bacterial", (1, 70), "any", "critical", "emergency_now", "emergency_department",
  ["fever", "headache", "neck_stiffness", "confusion", "photophobia"], "Acute bacterial meningitis", ["Viral meningitis", "Cerebral malaria", "Subarachnoid haemorrhage", "TB meningitis"],
  ["Meningococcal sepsis", "Raised intracranial pressure"], ["Blood cultures and empirical antibiotics without delay", "Lumbar puncture (after CT if indicated)", "CSF analysis"], [ST, "SRC-WHO-POCKETBOOK-CHILD"],
  dur="1 day", vit="febrile_tachy", labs={"WBC": 19.6, "CRP": 210, "CSF_WBC": 1800, "CSF_PROT": 220, "CSF_GLU": 18, "CSF_GRAM": "Gram-positive diplococci", "GLU_R": 110},
  tx=["cephalosporin", "corticosteroid"], wrong=["Viral fever"], unsafe=["Delaying antibiotics until LP is done"], peds=True, warn=["Rash that doesn't fade", "Drowsiness", "Seizure"])
C("NEU-TBM", "Tuberculous meningitis", "A17.0", "neurology", "neuroinfection", "infectious_bacterial", (5, 60), "any", "critical", "urgent_same_day", "hospital_admission",
  ["headache", "fever", "vomiting", "confusion"], "Tuberculous meningitis (subacute)", ["Partially treated bacterial meningitis", "Cryptococcal meningitis", "Neurocysticercosis", "Brain abscess"],
  ["Hydrocephalus", "HIV co-infection"], ["MRI brain with contrast", "CSF analysis incl. CBNAAT, ADA", "HIV test", "Chest X-ray"], ["SRC-NTEP-CTD", ST], dur="3 weeks", vit="febrile",
  labs={"CSF_WBC": 240, "CSF_PROT": 180, "CSF_GLU": 28, "NA": 129, "HIV": "Non-reactive"}, img=[("mri", "Basal meningeal enhancement with mild communicating hydrocephalus", "Basal meningitis pattern")],
  wrong=["Tension headache"], peds=True, missing=["TB contact history", "BCG status"])
C("NEU-EPILEPSY-NEW", "First unprovoked generalised seizure", "G40.909", "neurology", "epilepsy", "neurological", (12, 60), "any", "moderate", "urgent_same_day", "emergency_department",
  ["seizure", "confusion"], "First generalised tonic-clonic seizure, cause to be determined", ["Syncope with myoclonic jerks", "Provoked seizure (hypoglycaemia, hyponatraemia, alcohol withdrawal)", "Neurocysticercosis", "Psychogenic non-epileptic seizure"],
  ["Structural brain lesion", "Metabolic cause", "CNS infection"], ["Glucose, sodium, calcium", "EEG", "MRI brain", "Driving/safety advice"], [ST], dur="today", vit="normal",
  labs={"GLU_R": 104, "NA": 138, "CA": 9.2}, img=[("ct", "Single ring-enhancing 8 mm lesion with scolex in right frontal lobe", "Neurocysticercosis (single cyst)")],
  wrong=["Epilepsy diagnosed and lifelong drugs started without workup"], unsafe=["Advising driving the next day", "Putting objects in mouth during fits"], warn=["Fit lasting > 5 minutes", "Repeated fits", "Not waking up"],
  peds=True, notes="Neurocysticercosis is a leading cause of acquired epilepsy in India")
C("NEU-STATUS-EPILEPTICUS", "Status epilepticus", "G41.9", "neurology", "epilepsy", "neurological", (2, 70), "any", "critical", "emergency_now", "prehospital",
  ["seizure"], "Convulsive status epilepticus", ["Prolonged psychogenic event", "Eclampsia", "Hypoglycaemia"], ["Hypoglycaemia", "Eclampsia in pregnancy", "CNS infection"],
  ["Airway/oxygen", "Glucose", "Benzodiazepine by clinician", "Electrolytes, drug levels"], [ST], dur="12 minutes", vit="tachy", story="He has been fitting continuously for 12 minutes and is not waking up between fits.",
  meds=[("phenytoin", "100 mg", "TDS")], wrong=["Waiting for the fit to stop on its own"], unsafe=["Putting spoon in mouth", "Making him smell a shoe/onion"], peds=True)
C("NEU-MIGRAINE", "Migraine without aura", "G43.009", "neurology", "headache", "neurological", (14, 50), "F", "low", "routine", "opd",
  ["headache", "nausea", "photophobia"], "Migraine without aura", ["Tension-type headache", "Medication-overuse headache", "Sinusitis", "Refractive error"],
  ["Secondary headache red flags (thunderclap, fever with neck stiffness, new headache > 50, focal deficit)"], ["Headache diary", "Neurological examination", "Analgesic use count"], [ST],
  dur="2 years, attacks twice a month", story="Throbbing one-sided headache with vomiting; I need a dark room; it lasts most of the day.", vit="normal", tx=["nsaid", "triptan"],
  wrong=["Ordering CT/MRI for typical migraine without red flags is mandatory"], chronic=True, alt=["Migraine; consider medication-overuse if analgesics > 10 days/month"],
  atyp=dict(sx=["headache", "blurred_vision"], note="New headache after age 50 with jaw pain (giant cell arteritis must be considered instead)"))
C("NEU-IIH", "Idiopathic intracranial hypertension", "G93.2", "neurology", "headache", "neurological", (18, 40), "F", "high", "soon_days", "specialist_referral",
  ["headache", "blurred_vision", "tinnitus"], "Idiopathic intracranial hypertension with papilloedema", ["Cerebral venous sinus thrombosis", "Brain tumour", "Migraine"], ["Cerebral venous sinus thrombosis", "Vision loss"],
  ["Fundoscopy", "MRI brain with MR venography", "Lumbar puncture opening pressure", "Visual fields"], [ST], dur="2 months", vit="normal", exam=["Bilateral papilloedema"],
  hx=["BMI 34", "Recent weight gain"], meds=[("doxycycline", "100 mg", "BD")], wrong=["Migraine - painkillers only"], rare=True, warn=["Vision dimming", "Double vision"])
C("NEU-GBS", "Guillain-Barre syndrome", "G61.0", "neurology", "neuromuscular", "neurological", (15, 75), "any", "critical", "emergency_now", "hospital_admission",
  ["ascending_weakness", "numbness_feet", "back_pain"], "Guillain-Barre syndrome", ["Spinal cord compression", "Hypokalaemic periodic paralysis", "Myasthenia gravis", "Snake bite neurotoxicity"],
  ["Respiratory failure", "Autonomic instability"], ["Vital capacity / single breath count", "Nerve conduction study", "CSF (albumino-cytological dissociation)", "Potassium"], [ST],
  dur="5 days", story="Two weeks after loose motions my legs became weak and now my arms are weak too.", vit="normal", exam=["Areflexia", "Symmetrical weakness 3/5 legs, 4/5 arms"],
  labs={"K": 4.0, "CSF_PROT": 140, "CSF_WBC": 2, "CK": 120}, img=[("emg_ncs", "Prolonged distal latencies and conduction block", "Demyelinating polyneuropathy")],
  wrong=["Weakness from viral fever - rest at home"], warn=["Breathing difficulty", "Difficulty swallowing"])
C("NEU-MG-CRISIS", "Myasthenia gravis (new onset)", "G70.00", "neurology", "neuromuscular", "immunologic", (20, 70), "any", "high", "urgent_same_day", "specialist_referral",
  ["ptosis_diplopia", "muscle_weakness_proximal"], "Myasthenia gravis, generalised", ["Brainstem stroke", "Thyroid eye disease", "Botulism", "Lambert-Eaton"], ["Myasthenic crisis (bulbar/respiratory)"],
  ["Acetylcholine receptor antibody", "CT thorax (thymoma)", "Repetitive nerve stimulation", "Thyroid function"], [ST], dur="3 weeks", story="My eyelids droop by evening and I see double; climbing stairs is getting harder.",
  vit="normal", labs={"ACHR_AB": "Positive (12 nmol/L)", "TSH": 1.6}, tx=["fluoroquinolone", "macrolide"], wrong=["Tiredness from overwork"], rare=True, flags=["myasthenia_state"],
  warn=["Difficulty swallowing or breathing"])
C("NEU-PARKINSON", "Parkinson disease", "G20", "neurology", "movement_disorders", "degenerative", (55, 85), "any", "moderate", "routine", "specialist_referral",
  ["tremor", "memory_loss"], "Parkinson disease (clinical diagnosis)", ["Drug-induced parkinsonism (metoclopramide, haloperidol)", "Essential tremor", "Vascular parkinsonism"],
  ["Drug-induced parkinsonism (reversible)"], ["Medication review for dopamine antagonists", "Neurology assessment"], [ST], dur="1 year", story="My right hand shakes at rest and my walking has become slow and shuffling.",
  vit="normal", meds=[("metoclopramide", "10 mg", "TDS")], wrong=["Essential tremor"], chronic=True, alt=["Drug-induced parkinsonism until metoclopramide effect excluded"])
C("NEU-DEMENTIA", "Dementia (likely Alzheimer type) with reversible contributors", "F03.90", "geriatrics", "delirium_dementia", "degenerative", (70, 95), "any", "moderate", "soon_days", "opd",
  ["memory_loss", "confusion"], "Progressive cognitive decline consistent with dementia; reversible causes to be excluded", ["Depression (pseudodementia)", "Hypothyroidism", "B12 deficiency", "Normal pressure hydrocephalus", "Drug effects"],
  ["Delirium superimposed", "Reversible causes"], ["Cognitive screening test", "B12, TSH, glucose, sodium, calcium", "Brain imaging", "Medication review"], ["SRC-AGS-BEERS-2023"],
  dur="2 years", vit="normal", labs={"B12": 160, "TSH": 2.4, "NA": 137}, meds=[("amitriptyline", "25 mg", "HS"), ("chlorpheniramine", "4 mg", "TDS")],
  wrong=["Normal ageing"], chronic=True, flags=["dementia_state"])
C("NEU-DELIRIUM", "Delirium in an older adult (UTI precipitated)", "F05", "geriatrics", "delirium_dementia", "neurological", (75, 98), "any", "high", "urgent_same_day", "emergency_department",
  ["confusion", "agitation"], "Delirium (acute confusion) with likely infective precipitant", ["Dementia progression", "Stroke", "Drug toxicity", "Hypoglycaemia", "Urinary retention"],
  ["Sepsis", "Hyponatraemia", "Subdural haematoma after fall"], ["Infection screen", "Glucose, electrolytes", "Medication review", "Bladder scan"], ["SRC-AGS-BEERS-2023", ST],
  dur="2 days", vit="mild_fever_tachy", labs={"NA": 128, "WBC": 13.6, "U_WBC": 45, "U_NIT": "Positive", "CREAT": 1.4}, wrong=["Dementia/old age - nothing to do"],
  unsafe=["Sedating with benzodiazepines"], flags=["delirium_state"])
C("NEU-CORD-COMPRESSION", "Malignant spinal cord compression", "G95.20", "oncology", "oncologic_emergency", "neoplastic_malignant", (45, 85), "any", "critical", "emergency_now", "emergency_department",
  ["back_pain", "ascending_weakness", "urinary_retention"], "Metastatic spinal cord compression", ["Disc prolapse", "Vertebral osteomyelitis/TB spine", "Guillain-Barre"], ["Permanent paraplegia if delayed"],
  ["Urgent whole-spine MRI", "Oncology/neurosurgery referral"], [ST], dur="1 week", vit="normal", exam=["Sensory level at T10", "Brisk knee jerks"],
  img=[("mri", "T9 vertebral metastasis with epidural extension compressing the cord", "Metastatic cord compression")], hx=["Carcinoma breast treated 3 years ago"],
  wrong=["Muscular back pain"], unsafe=["Advising bed rest and massage"], flags=["oncology_history"])
C("NEU-CAUDA-EQUINA", "Cauda equina syndrome", "G83.4", "neurosurgery", "spine", "musculoskeletal", (25, 65), "any", "critical", "emergency_now", "emergency_department",
  ["back_pain", "saddle_anesthesia", "urinary_retention"], "Cauda equina syndrome from central disc prolapse", ["Simple sciatica", "Spinal epidural abscess"], ["Permanent sphincter dysfunction"],
  ["Emergency MRI lumbosacral spine", "Bladder scan", "Neurosurgical review"], [ST], dur="1 day", vit="normal", img=[("mri", "Large central L4-L5 disc extrusion compressing cauda equina", "Cauda equina compression")],
  wrong=["Sciatica - physiotherapy"], unsafe=["Advising rest and painkillers for a week"])
C("NEU-BELL-PALSY", "Bell palsy", "G51.0", "neurology", "neuromuscular", "neurological", (15, 70), "any", "low", "urgent_same_day", "opd",
  ["facial_droop"], "Idiopathic lower motor neurone facial palsy (Bell palsy)", ["Stroke (forehead sparing)", "Ramsay Hunt syndrome", "Lyme disease", "Parotid tumour"], ["Stroke"],
  ["Neurological examination confirming forehead involvement", "Ear/vesicle examination"], [ST], dur="1 day", vit="normal", exam=["Unable to wrinkle forehead on left", "No limb weakness"],
  tx=["corticosteroid"], wrong=["Stroke without examination of forehead"], warn=["Limb weakness", "Speech difficulty"])
C("NEU-PERIPH-NEUROPATHY-DM", "Diabetic peripheral neuropathy", "E11.42", "diabetes_metabolic", "type2_diabetes", "metabolic", (40, 80), "any", "moderate", "routine", "opd",
  ["numbness_feet"], "Diabetic sensorimotor polyneuropathy", ["B12 deficiency (metformin)", "Alcohol neuropathy", "Hypothyroidism", "Leprosy"], ["Insensate foot - ulcer risk"],
  ["Monofilament test", "B12 level", "HbA1c", "Foot examination"], ["SRC-ADA-SOC-2026"], dur="1 year", vit="normal", labs={"HBA1C": 8.9, "B12": 170},
  meds=[("metformin", "1000 mg", "BD")], tx=["gabapentinoid", "tca"], chronic=True, alt=["Mixed diabetic and B12-deficiency neuropathy"])
C("NEU-SPINE-SCIATICA", "Lumbar radiculopathy (sciatica)", "M54.16", "orthopedics", "spine", "musculoskeletal", (25, 60), "any", "low", "routine", "opd",
  ["back_pain"], "L5 radiculopathy (sciatica) without red flags", ["Hip pathology", "Piriformis syndrome", "Spinal TB"], ["Cauda equina syndrome", "Infection/malignancy"],
  ["Clinical examination incl. straight-leg raise and neurology", "MRI only if red flags or no improvement"], [ST], dur="3 weeks", story="Pain from my back shooting down my right leg to the big toe.",
  vit="normal", tx=["nsaid", "gabapentinoid"], wrong=["Immediate surgery needed"], neg=["No bladder or bowel problems", "No saddle numbness", "No fever or weight loss"],
  warn=["Numbness around private parts", "Loss of bladder or bowel control", "Leg weakness"])
C("NEU-HYDROCEPHALUS-NPH", "Normal pressure hydrocephalus", "G91.2", "neurosurgery", "hydrocephalus", "neurological", (65, 85), "any", "moderate", "soon_days", "specialist_referral",
  ["memory_loss", "frequency"], "Possible normal pressure hydrocephalus (gait, cognition, urinary triad)", ["Alzheimer disease", "Vascular dementia", "Parkinsonism"], ["Treatable dementia missed"],
  ["CT/MRI brain", "Gait assessment", "Neurosurgical evaluation (tap test)"], [ST], dur="1 year", vit="normal", story="He walks as if his feet are stuck to the floor, forgets things and leaks urine.",
  img=[("ct", "Ventriculomegaly disproportionate to sulcal enlargement, Evans index 0.36", "Suggestive of NPH")], rare=True)
# ------------------------------------------------------------------ psychiatry
C("PSY-DEPRESSION-SI", "Major depressive episode with suicidal ideation", "F32.2", "psychiatry", "mood_disorders", "psychiatric", (16, 70), "any", "critical", "urgent_same_day", "telemedicine",
  ["low_mood", "insomnia", "suicidal_ideation", "fatigue"], "Severe depressive episode with active suicidal ideation", ["Bipolar depression", "Hypothyroidism", "Substance use", "Grief reaction"],
  ["Imminent suicide risk"], ["Same-day suicide risk assessment", "Means restriction", "Safety plan", "Thyroid function"], [MH, ST], dur="6 weeks", story="I feel nothing will get better; I have been thinking that my family would be better off without me.",
  vit="normal", labs={"TSH": 2.0}, tx=["ssri"], wrong=["Advising to think positive and do yoga only"], unsafe=["Leaving the person alone without crisis contact", "Prescribing large quantities of tablets"],
  warn=["Plans or means for self-harm", "Saying goodbye", "Giving away belongings"], flags=["suicide_risk"], peds=False)
C("PSY-BIPOLAR-MANIA", "Bipolar disorder, manic episode", "F31.2", "psychiatry", "mood_disorders", "psychiatric", (18, 50), "any", "high", "urgent_same_day", "emergency_department",
  ["decreased_need_sleep", "agitation", "hallucinations"], "Manic episode with psychotic features", ["Substance-induced psychosis", "Thyrotoxicosis", "Schizophrenia", "Organic brain disease"],
  ["Risk to self/others", "Medical cause (thyroid, drugs, encephalitis)"], ["TSH, toxicology", "Risk assessment", "Psychiatric admission assessment"], [MH], dur="10 days", vit="tachy",
  labs={"TSH": 1.8}, wrong=["Normal excitement"], unsafe=["Antidepressant alone"], flags=["capacity_concern"])
C("PSY-FIRST-PSYCHOSIS", "First-episode psychosis", "F23", "psychiatry", "psychosis", "psychiatric", (16, 35), "any", "high", "urgent_same_day", "specialist_referral",
  ["hallucinations", "agitation", "insomnia"], "First-episode psychosis", ["Substance (cannabis) induced psychosis", "Encephalitis (autoimmune)", "Temporal lobe epilepsy", "Delirium"],
  ["Autoimmune/infective encephalitis", "Risk to self/others"], ["Organic workup (glucose, TSH, HIV, VDRL, toxicology, MRI if atypical)", "Psychiatry review"], [MH], dur="1 month", vit="normal",
  labs={"TSH": 2.1, "HIV": "Non-reactive", "VDRL": "Non-reactive"}, wrong=["Spiritual possession - faith healer"], unsafe=["Restraint at home/chaining"], peds=False)
C("PSY-PANIC", "Panic disorder", "F41.0", "psychiatry", "anxiety", "psychiatric", (18, 45), "any", "low", "routine", "opd",
  ["palpitations", "anxiety", "dyspnea", "chest_pain_pressure"], "Panic disorder (after medical causes excluded)", ["Arrhythmia (SVT)", "Thyrotoxicosis", "Hypoglycaemia", "Asthma"],
  ["Cardiac arrhythmia or ACS in a person with risk factors"], ["ECG", "TSH", "Glucose", "Psychological therapy referral"], [MH], dur="4 months", vit="normal", labs={"TSH": 1.5, "HB": 13.2},
  img=[("ecg", "Normal sinus rhythm", "Normal")], tx=["ssri", "benzodiazepine"], wrong=["Labelling as panic before any cardiac or thyroid check"], unsafe=["Long-term benzodiazepines as first line"])
C("PSY-ALCOHOL-WITHDRAWAL", "Alcohol withdrawal with risk of delirium tremens", "F10.230", "psychiatry", "substance_use", "toxicological", (25, 65), "M", "high", "urgent_same_day", "emergency_department",
  ["tremor", "agitation", "hallucinations", "diaphoresis"], "Moderate-severe alcohol withdrawal", ["Hepatic encephalopathy", "Wernicke encephalopathy", "Sepsis", "Hypoglycaemia"],
  ["Wernicke encephalopathy", "Withdrawal seizures / delirium tremens"], ["Thiamine before glucose (clinician)", "Electrolytes incl. Mg", "LFT", "Glucose"], [ST], dur="2 days since last drink", vit="tachy_htn",
  labs={"MG": 1.4, "K": 3.2, "ALT": 88, "AST": 196, "GGT": 410, "PLT": 110, "MCV": 104}, wrong=["Anxiety attack"], unsafe=["Advising to have a drink to settle symptoms"])
C("PSY-EATING-DISORDER", "Anorexia nervosa with medical instability", "F50.01", "adolescent_medicine", "eating_disorders", "psychiatric", (13, 22), "F", "high", "urgent_same_day", "specialist_referral",
  ["weight_loss", "missed_period", "dizziness"], "Anorexia nervosa with medical instability", ["Hyperthyroidism", "Coeliac disease", "Type 1 diabetes", "Inflammatory bowel disease"],
  ["Refeeding syndrome", "Bradycardia/arrhythmia", "Hypokalaemia"], ["BMI centile", "ECG", "Electrolytes incl. phosphate, magnesium", "Orthostatic vitals"], [ST], dur="6 months", vit="brady",
  labs={"K": 3.0, "PHOS": 2.4, "MG": 1.6, "GLU_R": 64}, wrong=["Dieting phase"], flags=["capacity_concern"])
C("PSY-POSTPARTUM-DEP", "Postpartum depression", "F53.0", "psychiatry", "perinatal_psychiatry", "psychiatric", (19, 40), "F", "high", "urgent_same_day", "primary_care",
  ["low_mood", "insomnia", "anxiety"], "Postpartum depression", ["Postpartum psychosis", "Hypothyroidism (postpartum thyroiditis)", "Anaemia", "Baby blues (<2 weeks)"],
  ["Postpartum psychosis", "Risk to mother or baby"], ["EPDS screening", "Risk assessment including thoughts of harm to self/baby", "TSH, Hb"], [MH, "SRC-FOGSI"], dur="5 weeks after delivery",
  vit="normal", labs={"TSH": 3.4, "HB": 10.1}, flags=["postpartum_fixed", "breastfeeding_fixed"], tx=["ssri"], wrong=["Normal baby blues"])
C("PSY-OPIOID-OD", "Opioid toxicity", "T40.2", "toxicology", "drug_overdose", "toxicological", (18, 80), "any", "critical", "emergency_now", "prehospital",
  ["confusion", "sleepiness"], "Opioid toxicity with respiratory depression", ["Hypoglycaemia", "Stroke", "Benzodiazepine co-ingestion"], ["Respiratory arrest"],
  ["Airway and breathing support", "Naloxone by clinician/trained responder", "Glucose"], [ST], dur="1 hour", vit="brady_hypoxic", exam=["Pinpoint pupils", "RR 6/min"],
  meds=[("tramadol", "100 mg", "TDS"), ("alprazolam", "0.5 mg", "HS")], wrong=["Deep sleep"], unsafe=["Leaving the person to sleep it off"])
# ------------------------------------------------------------------ ENT
C("ENT-EPIGLOTTITIS", "Acute epiglottitis / supraglottitis", "J05.10", "ent", "head_neck_emergency", "infectious_bacterial", (3, 60), "any", "critical", "emergency_now", "emergency_department",
  ["sore_throat", "stridor", "drooling_trismus", "fever"], "Acute epiglottitis", ["Peritonsillar abscess", "Retropharyngeal abscess", "Croup", "Foreign body"], ["Complete airway obstruction"],
  ["Keep patient upright and calm; airway-capable team", "Avoid throat examination with tongue depressor outside controlled setting"], [ST], dur="12 hours", vit="febrile_tachy",
  wrong=["Simple sore throat"], unsafe=["Forcing child to lie down", "Examining throat with spatula at clinic"], peds=True)
C("ENT-PERITONSILLAR", "Peritonsillar abscess (quinsy)", "J36", "ent", "head_neck_emergency", "infectious_bacterial", (12, 45), "any", "high", "urgent_same_day", "emergency_department",
  ["sore_throat", "drooling_trismus", "fever"], "Peritonsillar abscess", ["Tonsillitis", "Infectious mononucleosis", "Parapharyngeal abscess"], ["Airway compromise / deep neck space spread"],
  ["ENT examination", "Needle aspiration/drainage", "CBC"], [ST], dur="4 days", vit="febrile", exam=["Uvula deviated to left", "Bulge of right soft palate"], tx=["penicillin"], wrong=["Viral pharyngitis"])
C("ENT-SUDDEN-SNHL", "Sudden sensorineural hearing loss", "H91.20", "ent", "otology", "neurological", (25, 70), "any", "high", "urgent_same_day", "specialist_referral",
  ["hearing_loss_sudden", "tinnitus"], "Sudden sensorineural hearing loss (otologic emergency)", ["Ear wax", "Otitis media with effusion", "Vestibular schwannoma", "Stroke (AICA)"],
  ["Treatable time-critical SSNHL", "Posterior circulation stroke if with vertigo/neurology"], ["Pure-tone audiometry urgently", "ENT review within days", "MRI internal auditory canals"], [ST],
  dur="2 days", vit="normal", img=[("audiometry", "Right sensorineural loss 60 dB across three contiguous frequencies; left normal", "Sudden SNHL right")], tx=["corticosteroid"],
  wrong=["Wax - ear drops and wait"])
C("ENT-EPISTAXIS-POSTERIOR", "Posterior epistaxis on anticoagulation", "R04.0", "ent", "rhinology", "cardiovascular", (55, 85), "any", "high", "emergency_now", "emergency_department",
  ["nasal_bleed", "dizziness"], "Persistent epistaxis, likely posterior, on anticoagulant", ["Anterior epistaxis", "Coagulopathy", "Nasal tumour"], ["Haemodynamic compromise", "Supratherapeutic INR"],
  ["INR/CBC", "ENT packing/cautery", "BP"], [ST], dur="2 hours", vit="tachy", labs={"INR": 5.6, "HB": 10.4}, meds=[("acenocoumarol", "3 mg", "OD")], wrong=["Tilt head back and wait"],
  unsafe=["Advising patient to stop anticoagulant permanently on their own"])
C("ENT-AOM-CHILD", "Acute otitis media", "H66.90", "ent", "otology", "infectious_bacterial", (1, 8), "any", "low", "soon_days", "primary_care",
  ["ear_pain", "fever", "irritability_child"], "Acute otitis media", ["Otitis externa", "Referred pain (teething)", "Mastoiditis"], ["Mastoiditis", "Meningitis"],
  ["Otoscopy", "Pain control", "Review if no improvement 48-72 h"], [ST, "SRC-IAP"], dur="2 days", vit="febrile", exam=["Bulging red right tympanic membrane"], tx=["penicillin", "analgesic"],
  wrong=["Antibiotic ear drops for intact drum AOM"], unsafe=["Putting oil in the ear"], warn=["Swelling behind ear", "Stiff neck", "Drowsiness"])
C("ENT-HNSCC", "Laryngeal carcinoma (suspected)", "C32.9", "oncology", "head_neck", "neoplastic_malignant", (45, 80), "M", "high", "soon_days", "specialist_referral",
  ["hoarseness", "neck_swelling", "weight_loss"], "Suspected laryngeal malignancy", ["Laryngitis", "Vocal cord nodule", "Laryngeal TB"], ["Airway obstruction"], ["Laryngoscopy with biopsy", "CT neck"],
  [ST, "SRC-MOHFW-NPCDCS"], dur="2 months", vit="normal", hx=["Smoker and bidi user 30 years", "Alcohol"], wrong=["Throat infection - antibiotics"])
C("ENT-SINUSITIS", "Acute bacterial rhinosinusitis", "J01.90", "ent", "rhinology", "infectious_bacterial", (18, 60), "any", "low", "routine", "opd",
  ["nasal_block", "facial_pain_sinus", "fever"], "Acute rhinosinusitis (likely bacterial: double worsening > 10 days)", ["Viral URTI", "Allergic rhinitis", "Dental abscess"],
  ["Orbital or intracranial complication"], ["Clinical diagnosis", "Imaging only if complications"], [ST], dur="12 days", vit="febrile", tx=["penicillin"], wrong=["CT sinuses routinely required"],
  warn=["Eye swelling or double vision", "Severe headache", "Confusion"])
C("ENT-BPPV", "Benign paroxysmal positional vertigo", "H81.10", "ent", "otology", "neurological", (40, 80), "any", "low", "routine", "opd",
  ["vertigo"], "Benign paroxysmal positional vertigo", ["Vestibular neuritis", "Posterior circulation stroke", "Meniere disease"], ["Posterior circulation stroke"],
  ["Dix-Hallpike test", "HINTS exam when continuous vertigo", "Neurological examination"], [ST], dur="1 week", story="The room spins for under a minute when I turn over in bed.", vit="normal",
  wrong=["Long-term vestibular sedatives"], neg=["No weakness, speech or vision problems"], warn=["Continuous vertigo with walking difficulty", "Double vision", "Slurred speech"])
# ------------------------------------------------------------------ ophthalmology
C("EYE-ACG", "Acute angle-closure glaucoma", "H40.21", "ophthalmology", "glaucoma", "ophthalmic", (45, 85), "F", "critical", "emergency_now", "emergency_department",
  ["halos_eye_pain", "red_eye_painful", "headache", "vomiting"], "Acute angle-closure glaucoma", ["Migraine", "Acute conjunctivitis", "Uveitis", "Keratitis"], ["Permanent vision loss within hours"],
  ["Urgent ophthalmology review", "Intraocular pressure measurement"], [ST], dur="6 hours", vit="normal", exam=["Fixed mid-dilated pupil", "Hazy cornea"],
  meds=[("amitriptyline", "10 mg", "HS")], wrong=["Migraine with vomiting", "Conjunctivitis eye drops"], unsafe=["Advising sleep and painkillers"], rare=False)
C("EYE-RETINAL-DETACH", "Rhegmatogenous retinal detachment", "H33.009", "ophthalmology", "retina", "ophthalmic", (40, 75), "any", "high", "emergency_now", "specialist_referral",
  ["floaters_flashes", "blurred_vision"], "Retinal detachment", ["Posterior vitreous detachment", "Vitreous haemorrhage", "Migraine aura"], ["Macula-threatening detachment"], ["Dilated fundus examination urgently"], [ST],
  dur="1 day", vit="normal", hx=["High myopia"], wrong=["Eye strain"])
C("EYE-CRAO", "Central retinal artery occlusion", "H34.10", "ophthalmology", "acute_vision_loss", "cardiovascular", (55, 85), "any", "critical", "emergency_now", "emergency_department",
  ["vision_loss_sudden"], "Central retinal artery occlusion (ocular stroke)", ["Vitreous haemorrhage", "Retinal detachment", "Giant cell arteritis"], ["Giant cell arteritis", "Concurrent cerebral stroke"],
  ["Immediate stroke-pathway evaluation", "ESR/CRP", "Carotid imaging, ECG"], [ST, "SRC-AHA-ASA-AIS-2026"], dur="2 hours", vit="htn_mild", labs={"ESR": 18, "CRP": 3}, exam=["Cherry-red spot", "Relative afferent pupillary defect"],
  wrong=["Cataract - routine appointment"])
C("EYE-GCA", "Giant cell arteritis", "M31.6", "rheumatology", "vasculitis", "immunologic", (55, 90), "any", "critical", "urgent_same_day", "specialist_referral",
  ["headache", "blurred_vision", "myalgia"], "Giant cell arteritis", ["Migraine", "Polymyalgia rheumatica alone", "Dental pain"], ["Irreversible vision loss"],
  ["ESR/CRP", "Temporal artery ultrasound/biopsy", "Urgent steroid decision by clinician"], ["SRC-EULAR"], dur="3 weeks", story="New headache at my temples, my jaw aches when chewing, and the vision blurred briefly yesterday.",
  vit="normal", labs={"ESR": 92, "CRP": 64, "PLT": 480, "HB": 11.4}, wrong=["Tension headache"], rare=True, tx=["corticosteroid"])
C("EYE-CONJUNCTIVITIS", "Acute viral conjunctivitis", "B30.9", "ophthalmology", "red_eye", "infectious_viral", (5, 60), "any", "low", "routine", "primary_care",
  ["eye_discharge"], "Acute viral conjunctivitis", ["Bacterial conjunctivitis", "Keratitis", "Uveitis", "Acute angle-closure"], ["Keratitis/uveitis (pain, photophobia, reduced vision)"],
  ["Visual acuity", "Exclude red flags"], [ST], dur="2 days", vit="normal", neg=["Vision normal", "No severe pain", "No light sensitivity"], wrong=["Steroid eye drops"],
  unsafe=["Steroid drops without slit-lamp examination"], warn=["Reduced vision", "Severe pain", "Light sensitivity"], peds=True)
C("EYE-DIABETIC-RETINOPATHY", "Proliferative diabetic retinopathy", "E11.3599", "ophthalmology", "retina", "metabolic", (40, 75), "any", "high", "soon_days", "specialist_referral",
  ["blurred_vision"], "Proliferative diabetic retinopathy", ["Cataract", "Hypertensive retinopathy", "Refractive change from hyperglycaemia"], ["Vitreous haemorrhage / tractional detachment"],
  ["Dilated fundus exam", "OCT", "Glycaemic, BP and lipid optimisation"], ["SRC-ADA-SOC-2026"], dur="2 months", vit="htn_mild", labs={"HBA1C": 10.2},
  img=[("fundoscopy", "Neovascularisation of the disc, dot-blot haemorrhages, hard exudates", "PDR")], chronic=True, hx=["Type 2 diabetes 15 years"])
# ------------------------------------------------------------------ dental / oral
C("ORAL-LUDWIG", "Ludwig angina", "K12.2", "dentistry_oral", "odontogenic_infection", "infectious_bacterial", (18, 70), "any", "critical", "emergency_now", "emergency_department",
  ["toothache", "neck_swelling", "drooling_trismus", "fever"], "Ludwig angina (submandibular space infection)", ["Dental abscess", "Sialadenitis", "Peritonsillar abscess"], ["Airway obstruction"],
  ["Airway assessment", "CT neck", "Surgical drainage", "IV antibiotics"], [ST], dur="3 days", vit="febrile_tachy", exam=["Board-like floor of mouth swelling", "Tongue elevated"], hx=["Lower molar caries"],
  wrong=["Simple tooth infection - painkillers"], tx=["penicillin", "nitroimidazole"])
C("ORAL-OSMF", "Oral submucous fibrosis", "K13.5", "dentistry_oral", "oral_premalignancy", "neoplastic_premalignant", (20, 55), "any", "moderate", "soon_days", "specialist_referral",
  ["restricted_mouth_opening", "oral_white_patch"], "Oral submucous fibrosis (potentially malignant disorder)", ["Scleroderma", "Lichen planus", "Oral cancer"], ["Malignant transformation"],
  ["Oral examination, mouth opening measurement", "Biopsy of suspicious area", "Areca nut cessation"], ["SRC-MOHFW-NPCDCS"], dur="1 year", vit="normal", hx=["Gutkha/areca nut chewing 10 years"], chronic=True)
C("ORAL-CA", "Oral squamous cell carcinoma (suspected)", "C06.9", "oncology", "head_neck", "neoplastic_malignant", (35, 80), "any", "high", "soon_days", "specialist_referral",
  ["oral_ulcer_nonhealing", "neck_swelling", "weight_loss"], "Suspected oral cavity carcinoma", ["Traumatic ulcer (sharp tooth)", "Aphthous ulcer", "TB ulcer"], ["Malignancy"],
  ["Biopsy", "Neck node assessment", "Head and neck oncology referral"], ["SRC-MOHFW-NPCDCS", ST], dur="6 weeks", vit="normal", hx=["Tobacco chewing (khaini) 20 years"],
  wrong=["Mouth ulcer gel and wait more weeks"])
C("ORAL-DENTAL-ABSCESS", "Periapical dental abscess", "K04.7", "dentistry_oral", "odontogenic_infection", "infectious_bacterial", (12, 70), "any", "low", "soon_days", "opd",
  ["toothache", "fever"], "Periapical abscess", ["Pericoronitis", "Maxillary sinusitis", "Trigeminal neuralgia"], ["Spreading facial cellulitis / Ludwig angina"],
  ["Dental review for drainage/root canal or extraction", "Antibiotics only if systemic features/spread"], [ST], dur="3 days", vit="mild_fever_tachy", tx=["penicillin", "nsaid"],
  wrong=["Antibiotics alone without dental treatment"], warn=["Swelling spreading to neck or eye", "Difficulty swallowing/breathing"])
