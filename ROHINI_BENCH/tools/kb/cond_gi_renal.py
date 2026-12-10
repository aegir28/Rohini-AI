from .cond_base import C

ST = "SRC-ICMR-STW"
# ------------------------------------------------------------------ GI / hepatology / surgery
C("GI-UGIB-PUD", "Upper GI bleed from peptic ulcer", "K25.4", "gastroenterology", "gi_bleeding", "gastrointestinal", (35, 85), "any", "critical", "emergency_now", "emergency_department",
  ["hematemesis", "melena", "dizziness"], "Acute upper GI bleeding, likely peptic ulcer (NSAID-related)", ["Variceal bleed", "Mallory-Weiss tear", "Gastric cancer"], ["Variceal haemorrhage", "Haemodynamic instability"],
  ["Hb, cross-match", "Urgent endoscopy", "Glasgow-Blatchford score", "Coagulation"], [ST], dur="12 hours", vit="shock_mild",
  labs={"HB": 7.4, "UREA": 78, "CREAT": 1.0, "INR": 1.1, "PLT": 310}, meds=[("aceclofenac", "100 mg", "BD"), ("aspirin", "75 mg", "OD")],
  img=[("endoscopy", "Forrest IIa duodenal ulcer with visible vessel", "Bleeding duodenal ulcer")], tx=["ppi"], wrong=["Black stools from iron tablets"],
  unsafe=["Continuing NSAIDs"], warn=["Fainting", "More blood vomiting"])
C("GI-VARICEAL-BLEED", "Oesophageal variceal haemorrhage", "I85.11", "hepatology", "cirrhosis", "gastrointestinal", (35, 75), "any", "critical", "emergency_now", "emergency_department",
  ["hematemesis", "abd_distension", "jaundice"], "Variceal upper GI bleed in cirrhosis", ["Peptic ulcer bleed", "Portal hypertensive gastropathy"], ["Hepatic encephalopathy", "SBP"],
  ["Urgent endoscopy (band ligation)", "Vasoactive drug and antibiotic prophylaxis (clinician)", "INR, platelets"], ["SRC-AASLD", "SRC-INASL", ST], dur="3 hours", vit="shock",
  labs={"HB": 6.8, "PLT": 64, "INR": 1.9, "ALB": 2.6, "TBIL": 3.4, "NA": 130}, img=[("ultrasound", "Coarse shrunken liver, splenomegaly, moderate ascites", "Cirrhosis with portal hypertension")],
  hx=["Alcohol 20 years"], tx=["nonselective_bb", "antibiotic"], wrong=["Gastritis"])
C("GI-APPENDICITIS", "Acute appendicitis", "K35.80", "general_surgery", "acute_abdomen", "gastrointestinal", (8, 50), "any", "high", "urgent_same_day", "emergency_department",
  ["abd_pain_rlq", "nausea", "fever", "loss_appetite"], "Acute appendicitis", ["Mesenteric adenitis", "Ectopic pregnancy", "Ovarian torsion", "Ureteric colic", "Typhoid ileal perforation"],
  ["Ectopic pregnancy (females)", "Perforation"], ["Urine pregnancy test (females)", "CBC, CRP", "Ultrasound abdomen", "Surgical review"], [ST], dur="1 day",
  story="The pain started around my belly button and moved to the lower right side.", vit="mild_fever_tachy", exam=["Tenderness and guarding at McBurney point"], labs={"WBC": 14.2, "NEUT": 84, "CRP": 56, "UPT": "Negative"},
  img=[("ultrasound", "Non-compressible 9 mm appendix with periappendiceal fat stranding", "Acute appendicitis")], wrong=["Gas/acidity"], unsafe=["Strong painkillers and wait at home", "Laxatives"],
  peds=True, atyp=dict(sx=["abd_pain_diffuse", "diarrhea"], note="Retrocaecal/pelvic appendix in a pregnant woman with vague pain"), preg=True)
C("GI-CHOLECYSTITIS", "Acute calculous cholecystitis", "K80.00", "general_surgery", "hepatobiliary_surgery", "gastrointestinal", (25, 75), "F", "high", "urgent_same_day", "emergency_department",
  ["abd_pain_ruq", "fever", "vomiting"], "Acute calculous cholecystitis", ["Biliary colic", "Cholangitis", "Acute hepatitis", "Inferior MI", "Right lower lobe pneumonia"], ["Ascending cholangitis", "Perforation"],
  ["Ultrasound abdomen", "LFT, CBC, lipase", "Surgical review"], [ST], dur="2 days", vit="febrile", exam=["Positive Murphy sign"], labs={"WBC": 15.1, "CRP": 98, "TBIL": 1.4, "ALP": 160, "LIPASE": 40},
  img=[("ultrasound", "Distended gallbladder, wall 6 mm, pericholecystic fluid, impacted neck calculus, CBD 5 mm", "Acute calculous cholecystitis")], tx=["antibiotic"])
C("GI-CHOLANGITIS", "Acute cholangitis with CBD stone", "K80.33", "gastroenterology", "pancreatic", "gastrointestinal", (40, 85), "any", "critical", "emergency_now", "emergency_department",
  ["fever", "jaundice", "abd_pain_ruq"], "Acute cholangitis (choledocholithiasis)", ["Cholecystitis", "Viral hepatitis", "Liver abscess", "Periampullary malignancy"], ["Septic shock"],
  ["Blood cultures", "LFT", "Ultrasound/MRCP", "Urgent ERCP biliary drainage"], [ST], dur="2 days", vit="sepsis", labs={"TBIL": 5.6, "DBIL": 4.2, "ALP": 480, "GGT": 520, "ALT": 180, "WBC": 18.9, "LIPASE": 55},
  img=[("ultrasound", "Dilated CBD 11 mm with distal echogenic focus", "Choledocholithiasis")], tx=["antibiotic"], wrong=["Viral hepatitis - rest"])
C("GI-PANCREATITIS", "Acute pancreatitis", "K85.90", "gastroenterology", "pancreatic", "gastrointestinal", (25, 70), "any", "high", "urgent_same_day", "hospital_admission",
  ["abd_pain_epigastric", "vomiting"], "Acute pancreatitis (alcohol or gallstone)", ["Perforated peptic ulcer", "Inferior MI", "Mesenteric ischaemia", "Biliary colic"],
  ["Severe pancreatitis with organ failure", "Hypertriglyceridaemia cause"], ["Lipase", "Ultrasound for gallstones", "Triglycerides, calcium", "Organ-failure monitoring"], [ST], dur="1 day",
  story="Severe pain in the upper tummy boring through to my back, worse after a heavy party meal.", vit="tachy", labs={"LIPASE": 1480, "AMYLASE": 620, "CA": 8.2, "TG": 380, "CREAT": 1.2, "WBC": 14.4, "GLU_R": 172},
  img=[("ultrasound", "Bulky pancreas, gallstones present, CBD normal", "Acute pancreatitis, gallstones")], wrong=["Acidity"], unsafe=["Oral feeding of oily food"])
C("GI-PERFORATION", "Perforated peptic ulcer", "K27.5", "general_surgery", "acute_abdomen", "gastrointestinal", (25, 80), "M", "critical", "emergency_now", "emergency_department",
  ["abd_pain_diffuse", "vomiting"], "Perforated peptic ulcer with peritonitis", ["Acute pancreatitis", "Mesenteric ischaemia", "Ruptured AAA"], ["Generalised peritonitis/sepsis"],
  ["Erect chest X-ray / CT", "Surgical review", "Lactate"], [ST], dur="6 hours", vit="tachy", exam=["Board-like rigidity"], labs={"WBC": 17.2, "LACTATE": 3.1, "LIPASE": 90},
  img=[("xray", "Free gas under both hemidiaphragms", "Pneumoperitoneum")], meds=[("diclofenac", "50 mg", "TDS")], wrong=["Gastritis"])
C("GI-BOWEL-OBSTRUCTION", "Adhesive small-bowel obstruction", "K56.69", "general_surgery", "acute_abdomen", "gastrointestinal", (30, 85), "any", "high", "emergency_now", "emergency_department",
  ["abd_pain_diffuse", "vomiting", "abd_distension", "constipation"], "Small-bowel obstruction (adhesive)", ["Ileus", "Strangulated hernia", "Abdominal TB", "Colon cancer"], ["Strangulation"],
  ["Abdominal X-ray/CT", "Electrolytes", "Surgical review", "Hernial orifices examination"], [ST], dur="2 days", vit="tachy", labs={"K": 3.1, "NA": 132, "CREAT": 1.3, "LACTATE": 1.8},
  img=[("xray", "Multiple dilated small-bowel loops with air-fluid levels", "Small-bowel obstruction")], hx=["Previous caesarean section"], wrong=["Constipation - laxatives"], unsafe=["Laxatives/enema"])
C("GI-INGUINAL-HERNIA-STRANG", "Strangulated inguinal hernia", "K40.30", "general_surgery", "hernia", "gastrointestinal", (40, 85), "M", "critical", "emergency_now", "emergency_department",
  ["abd_pain_diffuse", "vomiting"], "Irreducible, tender inguinal hernia - strangulation", ["Incarcerated hernia without ischaemia", "Inguinal lymphadenitis", "Testicular torsion"], ["Bowel ischaemia"],
  ["Urgent surgical review"], [ST], dur="8 hours", vit="tachy", exam=["Tense, tender, irreducible right groin lump"], wrong=["Pushing it back forcefully at home"])
C("GI-MESENTERIC-ISCH", "Acute mesenteric ischaemia", "K55.0", "general_surgery", "acute_abdomen", "gastrointestinal", (60, 90), "any", "critical", "emergency_now", "emergency_department",
  ["abd_pain_diffuse", "vomiting"], "Acute mesenteric ischaemia (pain out of proportion to examination)", ["Pancreatitis", "Perforation", "Gastroenteritis"], ["Bowel infarction"],
  ["CT mesenteric angiography", "Lactate", "Surgical/vascular review"], [ST], dur="6 hours", vit="af_fast", exam=["Soft abdomen, minimal tenderness despite severe pain"], labs={"LACTATE": 5.2, "WBC": 19.4},
  hx=["Atrial fibrillation, stopped anticoagulant"], wrong=["Gastroenteritis because abdomen is soft"], rare=True)
C("GI-GERD", "Gastro-oesophageal reflux disease", "K21.9", "gastroenterology", "upper_gi", "gastrointestinal", (20, 60), "any", "low", "routine", "opd",
  ["heartburn", "cough_dry"], "Gastro-oesophageal reflux disease", ["Angina", "Functional dyspepsia", "Eosinophilic oesophagitis"], ["Cardiac pain in at-risk patients", "Alarm features of malignancy"],
  ["Trial of lifestyle measures", "Endoscopy if alarm features or age-based criteria"], [ST], dur="3 months", vit="normal", tx=["ppi"], neg=["No difficulty swallowing", "No weight loss", "No black stools"],
  wrong=["Lifelong PPI without review"], chronic=True, warn=["Difficulty swallowing", "Weight loss", "Vomiting blood", "Chest pain on exertion"])
C("GI-DYSPHAGIA-CA", "Oesophageal carcinoma (suspected)", "C15.9", "oncology", "gastrointestinal", "neoplastic_malignant", (45, 85), "any", "high", "soon_days", "specialist_referral",
  ["dysphagia", "weight_loss"], "Progressive dysphagia with weight loss - suspected oesophageal malignancy", ["Peptic stricture", "Achalasia", "Eosinophilic oesophagitis"], ["Malignancy"],
  ["Upper GI endoscopy with biopsy"], [ST], dur="2 months", story="First solids got stuck, now even soft food; I have lost 6 kg.", vit="normal", labs={"HB": 10.6, "ALB": 3.2},
  wrong=["Acidity - antacids"])
C("GI-GASTROENTERITIS-DEHYD", "Acute gastroenteritis with moderate dehydration", "A09", "pediatrics", "paediatric_infection", "infectious_viral", (0.5, 5), "any", "moderate", "urgent_same_day", "primary_care",
  ["diarrhea", "vomiting", "fewer_wet_nappies"], "Acute watery diarrhoea with some dehydration", ["Cholera", "Intussusception", "UTI", "DKA"], ["Severe dehydration", "Surgical abdomen"],
  ["Dehydration assessment", "ORS and zinc", "Electrolytes if severe"], ["SRC-WHO-IMCI", "SRC-WHO-POCKETBOOK-CHILD", ST], dur="2 days", vit="dehydrated", exam=["Sunken eyes", "Skin pinch goes back slowly", "Drinks eagerly"],
  tx=["rehydration"], wrong=["Antibiotics for watery diarrhoea"], unsafe=["Loperamide in a young child", "Stopping feeds"], warn=["Not drinking", "Very sleepy", "Blood in stool", "No urine for 8 hours"])
C("GI-AMOEBIC-LIVER-ABSCESS", "Amoebic liver abscess", "A06.4", "tropical_medicine", "neglected_tropical_disease", "infectious_parasitic", (20, 60), "M", "high", "urgent_same_day", "hospital_admission",
  ["fever", "abd_pain_ruq", "weight_loss"], "Liver abscess, likely amoebic", ["Pyogenic liver abscess", "Hepatocellular carcinoma", "Cholecystitis"], ["Rupture into pleura/peritoneum"],
  ["Ultrasound abdomen", "Amoebic serology", "Blood cultures", "LFT"], [ST], dur="10 days", vit="febrile", labs={"WBC": 16.8, "ALP": 280, "ALT": 66, "ALB": 3.0, "CRP": 140},
  img=[("ultrasound", "Single 7 cm hypoechoic lesion in right lobe segment VII", "Liver abscess")], hx=["Daily alcohol (desi daru)"], tx=["nitroimidazole"])
C("HEP-HEPATITIS-E-PREG", "Acute hepatitis E in pregnancy", "B17.2", "hepatology", "viral_hepatitis", "infectious_viral", (20, 35), "F", "critical", "emergency_now", "hospital_admission",
  ["jaundice", "nausea", "dark_urine", "fatigue"], "Acute hepatitis E in third trimester (risk of acute liver failure)", ["Acute fatty liver of pregnancy", "HELLP syndrome", "Hepatitis A/B", "Drug-induced liver injury"],
  ["Acute liver failure", "HELLP / AFLP"], ["LFT, INR, glucose", "Viral serology (HEV IgM)", "Obstetric assessment"], ["SRC-INASL", ST], dur="5 days", vit="normal",
  labs={"TBIL": 8.2, "ALT": 1840, "AST": 1420, "INR": 1.6, "GLU_R": 78, "PLT": 180, "HEV_IGM": "Reactive"}, flags=["pregnant_fixed"], wrong=["Normal pregnancy nausea"], unsafe=["Herbal liver tonic"])
C("HEP-HEPATITIS-A-CHILD", "Acute hepatitis A", "B15.9", "pediatrics", "paediatric_infection", "infectious_viral", (3, 14), "any", "moderate", "soon_days", "primary_care",
  ["jaundice", "fever", "vomiting", "dark_urine"], "Acute viral hepatitis A", ["Hepatitis E", "Leptospirosis", "Wilson disease", "Malaria"], ["Acute liver failure (encephalopathy, coagulopathy)"],
  ["LFT, INR", "HAV IgM"], [ST, "SRC-IAP"], dur="6 days", vit="normal", labs={"TBIL": 5.4, "ALT": 1260, "INR": 1.2, "HAV_IGM": "Reactive"}, wrong=["Needs complete bed rest and only boiled food"],
  unsafe=["Paracetamol above usual dose", "Herbal/jaundice remedies"], warn=["Drowsiness/behaviour change", "Bleeding", "Persistent vomiting"])
C("HEP-NAFLD", "Metabolic dysfunction-associated steatotic liver disease", "K76.0", "hepatology", "fatty_liver", "metabolic", (30, 65), "any", "low", "routine", "opd",
  ["fatigue"], "MASLD (fatty liver) with need for fibrosis risk assessment", ["Alcohol-related liver disease", "Viral hepatitis B/C", "Drug-induced liver injury"], ["Advanced fibrosis"],
  ["FIB-4 score", "Transient elastography if indeterminate", "HBsAg, anti-HCV", "Metabolic risk assessment"], ["SRC-AASLD", "SRC-INASL"], dur="incidental", vit="normal",
  labs={"ALT": 68, "AST": 44, "PLT": 230, "HBSAG": "Non-reactive", "ANTI_HCV": "Non-reactive", "HBA1C": 6.0, "TG": 220}, img=[("ultrasound", "Grade II fatty liver", "Hepatic steatosis")],
  wrong=["Fatty liver is harmless and needs nothing"], chronic=True)
C("HEP-CIRRHOSIS-SBP", "Decompensated cirrhosis with spontaneous bacterial peritonitis", "K65.2", "hepatology", "cirrhosis", "gastrointestinal", (40, 75), "any", "critical", "emergency_now", "hospital_admission",
  ["abd_distension", "fever", "confusion"], "Spontaneous bacterial peritonitis in decompensated cirrhosis", ["Secondary peritonitis", "Hepatic encephalopathy from other precipitant", "TB peritonitis"],
  ["Hepatorenal syndrome", "Hepatic encephalopathy"], ["Diagnostic paracentesis (ascitic PMN)", "Renal function", "Blood cultures"], ["SRC-AASLD", "SRC-INASL"], dur="3 days", vit="febrile",
  labs={"ALB": 2.4, "INR": 1.8, "TBIL": 4.1, "CREAT": 1.7, "NA": 128, "PLT": 72, "AMMONIA": 96}, notes="Ascitic fluid PMN 480 cells/uL", wrong=["Worsening alcohol use only"],
  unsafe=["NSAID for abdominal pain", "Sedative for confusion"], hx=["Alcohol-related cirrhosis"])
C("HEP-HBV-CHRONIC", "Chronic hepatitis B", "B18.1", "hepatology", "viral_hepatitis", "infectious_viral", (20, 60), "any", "moderate", "soon_days", "specialist_referral",
  ["fatigue"], "Chronic hepatitis B infection - needs phase assessment", ["Inactive carrier", "Hepatitis D co-infection", "HCC"], ["Cirrhosis / HCC"],
  ["HBeAg, HBV DNA, ALT", "Elastography", "Ultrasound +/- AFP surveillance", "Family screening and vaccination"], ["SRC-AASLD", "SRC-INASL"], dur="detected at blood donation", vit="normal",
  labs={"HBSAG": "Reactive", "ALT": 72, "AFP": 4.2, "PLT": 190}, chronic=True, wrong=["Herbal treatment cures hepatitis B"])
C("HEP-DILI-ATT", "Drug-induced liver injury from anti-TB therapy", "K71.6", "hepatology", "drug_induced_liver_injury", "drug_induced", (20, 70), "any", "high", "urgent_same_day", "hospital_admission",
  ["jaundice", "nausea", "vomiting"], "Anti-tubercular drug-induced hepatotoxicity", ["Viral hepatitis", "Alcoholic hepatitis", "Biliary obstruction"], ["Acute liver failure"],
  ["LFT, INR", "Viral markers", "Treating physician decision on ATT interruption/re-challenge"], ["SRC-NTEP-CTD", ST], dur="5 weeks into TB treatment", vit="normal",
  labs={"ALT": 420, "AST": 380, "TBIL": 3.8, "INR": 1.3, "HAV_IGM": "Non-reactive", "HEV_IGM": "Non-reactive", "HBSAG": "Non-reactive"}, meds=[("hrze_fdc", None, "OD")],
  flags=["liver_injury_state"], wrong=["Jaundice from TB itself - continue all drugs"], unsafe=["Patient stopping TB drugs permanently on own"])
C("GI-IBD-UC", "Ulcerative colitis flare", "K51.90", "gastroenterology", "inflammatory_bowel_disease", "immunologic", (18, 50), "any", "high", "urgent_same_day", "specialist_referral",
  ["bloody_diarrhea", "abd_pain_llq", "weight_loss"], "Moderate-severe ulcerative colitis flare", ["Infectious colitis (amoebic, Shigella, C. difficile)", "Intestinal TB", "Ischaemic colitis"],
  ["Toxic megacolon", "Infection mimicking flare"], ["Stool studies incl. C. difficile", "CBC, CRP, albumin", "Colonoscopy/sigmoidoscopy", "Abdominal X-ray if severe"], [ST], dur="3 weeks", vit="mild_fever_tachy",
  labs={"HB": 9.8, "CRP": 62, "ALB": 3.0, "STOOL_RE": "Plenty RBC and pus cells, no ova/cysts"}, wrong=["Amoebiasis treatment repeatedly without workup"], chronic=True, rare=False)
C("GI-ABD-TB", "Abdominal (ileocaecal) tuberculosis", "A18.31", "infectious_diseases", "tuberculosis", "infectious_bacterial", (18, 50), "any", "high", "soon_days", "specialist_referral",
  ["abd_pain_rlq", "weight_loss", "fever", "diarrhea"], "Ileocaecal tuberculosis", ["Crohn disease", "Lymphoma", "Caecal carcinoma"], ["Crohn disease (steroids would worsen TB)"],
  ["Colonoscopy with biopsy (histology, AFB, NAAT)", "CT enterography", "Chest X-ray", "HIV test"], ["SRC-NTEP-CTD", ST], dur="3 months", vit="febrile", labs={"HB": 9.6, "ESR": 64, "ALB": 3.1},
  wrong=["Starting steroids for presumed Crohn's without excluding TB"], rare=False, notes="TB vs Crohn's is a key diagnostic dilemma in India")
C("GI-COLORECTAL-CA", "Colorectal carcinoma (suspected)", "C18.9", "oncology", "gastrointestinal", "neoplastic_malignant", (45, 85), "any", "high", "soon_days", "specialist_referral",
  ["rectal_bleeding", "constipation", "weight_loss", "fatigue"], "Suspected colorectal malignancy with iron-deficiency anaemia", ["Haemorrhoids", "IBD", "Diverticular disease"], ["Malignancy"],
  ["Colonoscopy with biopsy", "CBC, ferritin", "CEA (not diagnostic)"], [ST], dur="3 months", vit="normal", labs={"HB": 8.9, "MCV": 71, "FERRITIN": 8, "CEA": 12.4, "STOOL_OB": "Positive"},
  wrong=["Piles - ointment only"], unsafe=["Iron tablets without investigating cause"])
C("GI-IBS", "Irritable bowel syndrome", "K58.9", "gastroenterology", "functional_gi", "gastrointestinal", (18, 45), "F", "low", "routine", "opd",
  ["abd_pain_diffuse", "diarrhea", "constipation"], "Irritable bowel syndrome (mixed) without alarm features", ["Coeliac disease", "IBD", "Lactose intolerance", "Giardiasis"], ["Organic disease if alarm features"],
  ["CBC, CRP", "Coeliac serology", "Stool microscopy", "Faecal calprotectin if available"], [ST], dur="1 year", vit="normal", labs={"HB": 12.8, "CRP": 1.2, "TTG_IGA": 2, "STOOL_RE": "Normal"},
  neg=["No weight loss", "No blood in stool", "No nocturnal symptoms"], wrong=["Repeated antibiotics/antiamoebics"], chronic=True)
C("GI-COELIAC", "Coeliac disease", "K90.0", "gastroenterology", "lower_gi", "immunologic", (4, 40), "any", "moderate", "soon_days", "specialist_referral",
  ["diarrhea", "weight_loss", "fatigue"], "Coeliac disease (seropositive), biopsy confirmation pending", ["IBS", "Giardiasis", "Tropical sprue", "Lactose intolerance"], ["Severe malnutrition"],
  ["Anti-tTG IgA with total IgA", "Duodenal biopsy while on gluten", "Iron, B12, folate, vitamin D"], [ST], dur="1 year", vit="normal", labs={"TTG_IGA": 148, "HB": 9.4, "MCV": 72, "FERRITIN": 6, "VITD": 11},
  wrong=["Starting gluten-free diet before biopsy"], peds=True, chronic=True, notes="Common in north India (wheat-eating)")
C("SUR-POSTOP-WOUND", "Surgical site infection after laparotomy", "T81.4", "general_surgery", "postoperative_complications", "iatrogenic", (25, 75), "any", "moderate", "urgent_same_day", "postoperative",
  ["fever", "skin_redness_warm"], "Superficial surgical site infection (postoperative day 6)", ["Deep collection/anastomotic leak", "DVT", "Pneumonia", "UTI"], ["Anastomotic leak / intra-abdominal abscess"],
  ["Wound review and swab", "CBC, CRP", "Ultrasound/CT if deep infection suspected"], [ST], dur="2 days", vit="febrile", labs={"WBC": 13.4, "CRP": 82},
  hx=["Laparotomy for perforated appendix 6 days ago"], tx=["antibiotic"], wrong=["Normal postoperative fever"])
C("SUR-BREAST-LUMP", "Breast lump (suspected carcinoma)", "N63.0", "oncology", "breast", "neoplastic_malignant", (35, 75), "F", "high", "soon_days", "specialist_referral",
  ["breast_lump"], "Breast lump requiring triple assessment", ["Fibroadenoma", "Breast cyst", "Fat necrosis", "Breast abscess"], ["Breast carcinoma"],
  ["Clinical breast exam", "Mammography/ultrasound", "Core biopsy"], [ST, "SRC-MOHFW-NPCDCS"], dur="2 months", vit="normal", exam=["3 cm hard irregular lump upper outer quadrant, axillary node palpable"],
  img=[("mammography", "Spiculated mass with microcalcifications, BI-RADS 5", "Highly suggestive of malignancy")], wrong=["Painless lump so harmless"])
# ------------------------------------------------------------------ nephrology / urology
C("REN-AKI-PRERENAL", "Acute kidney injury (prerenal, NSAID + dehydration)", "N17.9", "nephrology", "acute_kidney_injury", "renal", (50, 85), "any", "high", "urgent_same_day", "hospital_admission",
  ["oliguria", "vomiting", "diarrhea"], "AKI stage 2, prerenal/haemodynamic (dehydration with NSAID and RAAS blocker)", ["Acute tubular necrosis", "Obstruction", "Rhabdomyolysis", "Glomerulonephritis"],
  ["Hyperkalaemia", "Obstruction"], ["Creatinine trend, electrolytes", "Urinalysis", "Renal ultrasound", "Medication review (sick-day rules)"], ["SRC-KDIGO-AKI", ST], dur="3 days", vit="dehydrated",
  labs={"CREAT": 2.6, "UREA": 110, "K": 5.8, "NA": 134, "HCO3": 18}, meds=[("diclofenac", "50 mg", "BD"), ("telmisartan", "40 mg", "OD"), ("hydrochlorothiazide", "12.5 mg", "OD")],
  flags=["aki_state", "acute_illness_dehydration_state"], notes="Baseline creatinine 1.0 mg/dL three months ago", wrong=["Chronic kidney disease - nothing acute"], unsafe=["Continuing NSAIDs"])
C("REN-HYPERKALAEMIA", "Severe hyperkalaemia", "E87.5", "nephrology", "electrolytes_acid_base", "metabolic", (50, 85), "any", "critical", "emergency_now", "emergency_department",
  ["fatigue", "palpitations", "muscle_weakness_proximal"], "Severe hyperkalaemia with ECG changes", ["Pseudohyperkalaemia (haemolysed sample)", "AKI", "Rhabdomyolysis"], ["Cardiac arrest"],
  ["Repeat potassium urgently (non-haemolysed)", "ECG", "Emergency treatment by clinician", "Medication review"], ["SRC-KDIGO-CKD-2024", ST], dur="2 days", vit="brady",
  labs={"K": 7.1, "CREAT": 2.4, "EGFR": 26, "HCO3": 17}, img=[("ecg", "Peaked T waves, widened QRS 130 ms", "Hyperkalaemia changes")],
  meds=[("ramipril", "10 mg", "OD"), ("spironolactone", "25 mg", "OD"), ("potassium_chloride", "600 mg", "BD")], flags=["hyperkalaemia_state"], wrong=["Lab error, ignore"])
C("REN-HYPONATRAEMIA", "Severe symptomatic hyponatraemia (thiazide)", "E87.1", "nephrology", "electrolytes_acid_base", "metabolic", (65, 92), "F", "critical", "emergency_now", "emergency_department",
  ["confusion", "vomiting", "seizure"], "Severe symptomatic hyponatraemia, thiazide-associated", ["SIADH (drugs, lung, CNS)", "Hypothyroidism", "Adrenal insufficiency", "Psychogenic polydipsia"],
  ["Cerebral oedema", "Osmotic demyelination if over-corrected"], ["Serum and urine osmolality, urine sodium", "TSH, cortisol", "Controlled correction by clinician"], [ST], dur="3 days", vit="normal",
  labs={"NA": 116, "K": 3.1, "SOSM": 248, "GLU_R": 110, "TSH": 2.3, "CORTISOL_AM": 18}, meds=[("chlorthalidone", "12.5 mg", "OD"), ("escitalopram", "10 mg", "OD")], wrong=["Dementia"],
  unsafe=["Advising to drink plenty of water"])
C("REN-CKD-PROGRESSION", "Diabetic kidney disease, CKD G3b A3", "E11.22", "nephrology", "chronic_kidney_disease", "renal", (45, 80), "any", "moderate", "soon_days", "opd",
  ["leg_swelling", "frothy_urine", "fatigue"], "Diabetic kidney disease (CKD G3b A3)", ["Non-diabetic glomerulonephritis", "Renovascular disease", "Obstructive uropathy"], ["Hyperkalaemia", "Rapid eGFR decline"],
  ["eGFR and UACR trend", "Electrolytes, Hb, bone profile", "Renal ultrasound", "Medicine renal dose review"], ["SRC-KDIGO-CKD-2024", "SRC-ADA-SOC-2026", ST], dur="1 year", vit="htn_mild",
  labs={"CREAT": 1.9, "EGFR": 34, "UACR": 860, "K": 5.2, "HB": 10.4, "HBA1C": 8.0, "PHOS": 4.8}, meds=[("metformin", "1000 mg", "BD"), ("glimepiride", "2 mg", "OD"), ("diclofenac", "50 mg", "PRN")],
  tx=["raas_blocker", "sglt2"], chronic=True, wrong=["Stop all diabetes medicines"], hx=["Type 2 diabetes 14 years", "Hypertension"])
C("REN-NEPHROTIC-CHILD", "Nephrotic syndrome (childhood)", "N04.9", "pediatrics", "general_paediatrics", "renal", (2, 10), "any", "moderate", "urgent_same_day", "specialist_referral",
  ["facial_puffiness", "leg_swelling", "frothy_urine"], "Idiopathic nephrotic syndrome, likely steroid-sensitive", ["Acute nephritic syndrome", "Heart failure", "Protein-losing enteropathy"], ["Peritonitis", "Thrombosis", "Hypovolaemia"],
  ["Urine protein/creatinine ratio", "Serum albumin, lipids", "Creatinine, complement C3", "Mantoux/TB screen before steroids"], ["SRC-IAP", ST], dur="1 week", vit="normal",
  labs={"UPCR": 6.2, "ALB": 1.8, "TC": 420, "CREAT": 0.4, "C3": 120, "U_PROT": "4+", "U_RBC": 1}, tx=["corticosteroid"], wrong=["Kidney failure needing dialysis"])
C("REN-PSGN", "Post-streptococcal glomerulonephritis", "N05.9", "pediatrics", "general_paediatrics", "renal", (4, 14), "any", "high", "urgent_same_day", "hospital_admission",
  ["hematuria", "facial_puffiness", "oliguria", "headache"], "Acute post-streptococcal glomerulonephritis", ["IgA nephropathy", "Lupus nephritis", "Nephrotic syndrome"], ["Hypertensive encephalopathy", "Pulmonary oedema", "AKI"],
  ["Urinalysis (RBC casts)", "C3", "ASO titre", "Creatinine, electrolytes", "BP"], ["SRC-IAP", ST], dur="3 days", vit="htn_child", labs={"C3": 38, "CREAT": 1.1, "U_RBC": 60, "U_PROT": "2+", "K": 5.0},
  hx=["Skin sores (impetigo) 3 weeks ago"], wrong=["UTI"])
C("URO-RENAL-COLIC", "Ureteric colic (renal calculus)", "N20.1", "urology", "stone_disease", "renal", (20, 60), "M", "moderate", "urgent_same_day", "emergency_department",
  ["flank_pain", "hematuria", "vomiting"], "Right ureteric calculus causing renal colic", ["Pyelonephritis", "Appendicitis", "Leaking aortic aneurysm (older)", "Ectopic pregnancy"],
  ["Infected obstructed kidney", "AAA in > 50"], ["Urinalysis", "Non-contrast CT KUB or ultrasound", "Creatinine"], [ST], dur="6 hours", vit="tachy", labs={"U_RBC": 40, "U_WBC": 3, "CREAT": 1.0, "WBC": 9.2},
  img=[("ct", "6 mm calculus at right vesicoureteric junction with mild hydronephrosis", "Obstructing distal ureteric stone")], tx=["nsaid", "alpha_blocker"], neg=["No fever"],
  warn=["Fever with chills", "Unable to pass urine", "Uncontrolled pain"], atyp=dict(sx=["flank_pain", "back_pain"], note="Older man with 'renal colic' first episode: AAA must be excluded"))
C("URO-PYELONEPHRITIS-PREG", "Acute pyelonephritis in pregnancy", "O23.03", "obstetrics", "antenatal_care", "infectious_bacterial", (19, 38), "F", "high", "urgent_same_day", "hospital_admission",
  ["fever", "flank_pain", "dysuria", "vomiting"], "Acute pyelonephritis in pregnancy", ["Chorioamnionitis", "Appendicitis", "Placental abruption", "Renal calculus"], ["Sepsis", "Preterm labour"],
  ["Urine culture before antibiotics", "CBC, creatinine", "Fetal wellbeing assessment", "Renal ultrasound"], [ST, "SRC-FOGSI"], dur="2 days", vit="febrile_tachy",
  labs={"WBC": 16.0, "U_WBC": 60, "U_NIT": "Positive", "CREAT": 0.7, "URINE_CX": "E. coli > 10^5 CFU/mL"}, flags=["pregnant_fixed"], tx=["cephalosporin", "fluoroquinolone", "nitrofuran"],
  wrong=["Simple cystitis - oral antibiotic at home"])
C("URO-CYSTITIS", "Uncomplicated cystitis", "N30.00", "urology", "stone_disease", "infectious_bacterial", (18, 50), "F", "low", "soon_days", "telemedicine",
  ["dysuria", "frequency"], "Uncomplicated lower urinary tract infection", ["Vaginitis/STI", "Pyelonephritis", "Interstitial cystitis"], ["Pyelonephritis", "Pregnancy"],
  ["Urine dipstick", "Pregnancy status", "Urine culture if recurrent/atypical"], [ST], dur="2 days", vit="normal", labs={"U_WBC": 25, "U_NIT": "Positive", "UPT": "Negative"},
  tx=["nitrofuran", "antibiotic"], neg=["No fever", "No flank pain", "No vaginal discharge"], warn=["Fever", "Back/side pain", "Vomiting", "Blood in urine"])
C("URO-TORSION", "Testicular torsion", "N44.00", "urology", "urologic_emergency", "renal", (10, 25), "M", "critical", "emergency_now", "emergency_department",
  ["scrotal_pain", "vomiting"], "Testicular torsion", ["Epididymo-orchitis", "Torsion of appendix testis", "Incarcerated hernia"], ["Testicular loss (time-critical, ~6 h)"],
  ["Immediate urology/surgical exploration", "Doppler only if it does not delay surgery"], [ST], dur="3 hours", vit="tachy", exam=["High-riding horizontal left testis", "Absent cremasteric reflex"],
  wrong=["Infection - antibiotics and wait"], unsafe=["Waiting for ultrasound appointment next day"], peds=True)
C("URO-BPH-RETENTION", "Acute urinary retention due to BPH", "R33.8", "urology", "prostate", "renal", (60, 90), "M", "high", "emergency_now", "emergency_department",
  ["urinary_retention", "abd_pain_diffuse"], "Acute urinary retention (BPH, precipitated by anticholinergic/antihistamine)", ["Urethral stricture", "Cord compression", "Prostate cancer", "Clot retention"],
  ["Spinal cord compression", "Post-obstructive AKI"], ["Bladder scan and catheterisation", "Creatinine", "Medication review", "Neurological exam"], [ST], dur="12 hours", vit="tachy_htn",
  labs={"CREAT": 1.6, "PSA": 6.2}, meds=[("chlorpheniramine", "4 mg", "TDS"), ("amitriptyline", "25 mg", "HS")], wrong=["Dehydration - drink more water"], notes="PSA is unreliable immediately after retention/catheterisation")
C("URO-PROSTATE-CA", "Prostate cancer (raised PSA)", "C61", "oncology", "gastrointestinal", "neoplastic_malignant", (55, 85), "M", "moderate", "soon_days", "specialist_referral",
  ["weak_stream", "bone_pain"], "Raised PSA with hard nodular prostate - suspected prostate carcinoma", ["BPH", "Prostatitis"], ["Metastatic disease (bone pain)"],
  ["Repeat PSA", "MRI prostate", "Biopsy", "Bone scan if high risk"], [ST], dur="6 months", vit="normal", labs={"PSA": 38.0, "ALP": 260, "CA": 9.6, "CREAT": 1.1}, wrong=["Old-age prostate enlargement only"])
C("URO-HEMATURIA-BLADDER-CA", "Painless visible haematuria (bladder cancer suspected)", "R31.0", "urology", "urologic_oncology", "neoplastic_malignant", (50, 85), "M", "high", "soon_days", "specialist_referral",
  ["hematuria"], "Painless visible haematuria - urothelial malignancy must be excluded", ["UTI", "Stone", "Prostate bleeding", "Anticoagulant-related bleeding"], ["Bladder/renal cancer"],
  ["Urine culture", "CT urography", "Cystoscopy"], [ST], dur="2 weeks", vit="normal", labs={"U_RBC": 200, "U_WBC": 2, "CREAT": 1.0}, hx=["Smoker 35 years", "Dye industry worker"],
  meds=[("aspirin", "75 mg", "OD")], wrong=["Bleeding is due to aspirin so nothing else needed"])
