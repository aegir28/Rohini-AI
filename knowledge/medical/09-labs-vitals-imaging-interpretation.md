---
id: kb-09-labs-vitals-imaging
version: 0.1.0
status: draft
specialties: [pathology, hematopathology, radiology, neuro_radiology, interventional_radiology, emergency_medicine, general_medicine, all]
complements: [registry/lab_ranges.yaml, registry/units.yaml]
---

# 09 · Interpreting vitals, laboratory results and imaging reports

Status (normal/high/low) is **always computed by code** from the normalised value and the range printed on the same
report (or the reviewed registry range). This file explains the caveats the code and the specialists must respect.

## Contents
VIT-ADULT · VIT-NEWS2 · VIT-CHILD · LAB-UNITS-TRAPS · LAB-RANGES · LAB-PREANALYTIC · LAB-CBC · LAB-INFLAMMATION ·
LAB-LFT · LAB-RFT · LAB-GLUCOSE · LAB-LIPIDS · LAB-THYROID · LAB-URINE · LAB-COAG · LAB-CARDIAC · LAB-IRON-VIT ·
LAB-SEROLOGY-TIMING · LAB-CULTURE · LAB-TRENDS · IMG-REPORT-LANGUAGE · IMG-STRUCTURED-CATEGORIES · IMG-XRAY-US-CT-MRI ·
ECG-BASICS

---

### VIT-ADULT · Adult vital signs (resting)
| Sign | Usual adult range | Highlight when |
|---|---|---|
| Temperature | 36.1–37.2°C (97–99°F) | ≥ 38.0°C (100.4°F) fever; ≥ 39.4°C (103°F) high; < 35°C low |
| Pulse | 60–100/min | > 100 tachycardia; > 130 or < 40 urgent |
| Respiratory rate | 12–20/min | > 24 concerning; ≥ 30 urgent |
| SpO₂ (room air) | ≥ 95–96% | ≤ 94% concerning; < 92% urgent (target 88–92% in some COPD patients) |
| BP | < 120/80 optimal | ≥ 140/90 high (confirm); ≥ 180/120 severe; SBP < 90 low |
- **Caveats:** fever raises pulse ~10/min per °C; pulse oximetry less accurate with poor perfusion, nail polish, carbon monoxide, and darker skin (may overestimate); a single BP reading is not a diagnosis.
- **Evidence:** [rcp_news2, who, fda_oximetry] · strength: established

### VIT-NEWS2 · National Early Warning Score 2
- **Parameters:** RR, SpO₂ (scale 1/2), air or oxygen, SBP, pulse, consciousness (ACVPU), temperature; aggregate 0–4 low, 5–6 medium (urgent review), ≥ 7 high (emergency); any single parameter scoring 3 → urgent review.
- **Use in Agent Jenny:** only when enough vitals are documented; never compute with missing values as zero.
- **Evidence:** [rcp_news2] · strength: established

### VIT-CHILD · Children's vital signs vary by age
- **Fast breathing thresholds (WHO):** ≥ 60 (< 2 months), ≥ 50 (2–12 months), ≥ 40 (1–5 years). Heart-rate norms by age (PALS/APLS tables). Use age-specific ranges always.
- **Evidence:** [who_imnci, apls] · strength: established

### LAB-UNITS-TRAPS · Unit traps (normalise before comparing)
- **Counts:** WBC/platelets reported as cells/µL (= /cumm = /mm³), ×10³/µL (= ×10⁹/L), or **lakh/µL** (1 lakh = 100,000). e.g. platelets 1.5 lakh/µL = 150 ×10³/µL = 150,000/µL.
- **Differential:** absolute counts (cells/µL) vs percentages — compare absolutes with absolute ranges; never compare 2,071 cells/µL with a ×10³/µL range.
- **Common conversions:** glucose mg/dL ÷ 18 = mmol/L; creatinine mg/dL × 88.4 = µmol/L; urea mg/dL ÷ 2.14 ≈ BUN mg/dL; cholesterol mg/dL ÷ 38.67 = mmol/L; TG ÷ 88.57; Hb g/dL × 10 = g/L; bilirubin mg/dL × 17.1 = µmol/L; calcium mg/dL × 0.25 = mmol/L; HbA1c % ↔ mmol/mol (IFCC = (DCCT − 2.15) × 10.929); vitamin D ng/mL × 2.5 = nmol/L; CRP mg/L vs mg/dL (× 10).
- **Evidence:** [units_registry, si_conversion_refs] · strength: established

### LAB-RANGES · Reference ranges
- **Use the range printed next to the value first;** ranges differ by laboratory, method, age, sex, pregnancy trimester. Registry ranges only when none is printed, and say "compared with usual ranges".
- **Borderline values** (just outside range) are often not clinically significant — describe as "slightly".
- **Evidence:** [clsi_ep28, lab_registry] · strength: established

### LAB-PREANALYTIC · Pre-analytic and analytic errors
- **Haemolysis:** false high potassium, LDH, AST. **EDTA platelet clumping:** false low platelets. **Delayed sample:** false low glucose, high potassium. **Biotin supplements:** interfere with thyroid/troponin immunoassays. **Lipaemia/icterus:** interfere with several tests. **Wrong tube/drip arm contamination:** odd electrolytes/glucose.
- **Report hooks:** a single unexpected value with no symptoms → "ask whether to repeat".
- **Evidence:** [clsi, published_reviews] · strength: established

### LAB-CBC · Complete blood count
- **Hb/indices:** see HEM-ANAEMIA. **WBC:** neutrophilia (bacterial infection, steroids, stress), lymphocytosis (viral, pertussis, CLL), eosinophilia (allergy, parasites, drugs), leucopenia (viral incl. dengue, typhoid, marrow, drugs). **Platelets:** see HEM-PLATELETS. Dengue pattern: leucopenia + falling platelets + rising haematocrit.
- **Evidence:** [bsh, ncvbdc] · strength: established

### LAB-INFLAMMATION · ESR, CRP, procalcitonin
- **CRP** rises within hours, falls fast; very high favours bacterial infection but not proof. **ESR** slow; rises with age, anaemia, pregnancy, myeloma. **Procalcitonin** supports antibiotic decisions in some settings.
- **Evidence:** [idsa, nice] · strength: established

### LAB-LFT · Liver function tests
- **Hepatocellular pattern** (ALT/AST high) vs **cholestatic** (ALP/GGT high, bilirubin) vs isolated bilirubin (Gilbert's — unconjugated, benign). **Synthetic function:** albumin, INR. AST:ALT > 2 suggests alcohol. ALT may be mildly raised in fatty liver, muscle injury (check CK).
- **Evidence:** [acg_lft, aasld] · strength: established

### LAB-RFT · Kidney tests and electrolytes
- **Creatinine/eGFR** (CKD-EPI 2021); **urea** rises with dehydration, GI bleed, steroids, high protein; **creatinine** affected by muscle mass, creatine supplements, some drugs (trimethoprim). AKI vs CKD needs a baseline/trend.
- **Evidence:** [kdigo] · strength: established

### LAB-GLUCOSE · Glucose and HbA1c
- See END-T2DM/END-PREDIABETES; random vs fasting vs post-prandial must be labelled; HbA1c caveats (anaemia, haemoglobin variants, CKD, pregnancy).
- **Evidence:** [ada, rssdi] · strength: established

### LAB-LIPIDS · Lipid profile
- **Non-fasting acceptable** for most; TG > 400 makes calculated LDL unreliable (direct LDL). Targets depend on risk.
- **Evidence:** [esc, lai] · strength: established

### LAB-THYROID · Thyroid tests
- **TSH first;** FT4 to confirm; pregnancy-specific ranges; non-thyroidal illness changes values; biotin interference; recovery phase of thyroiditis.
- **Evidence:** [ata] · strength: established

### LAB-URINE · Urine routine and culture
- **Pus cells/leucocyte esterase + nitrite** support UTI; many squamous epithelial cells = contaminated sample; **protein/albumin** (ACR for kidney); **glucose** (diabetes, SGLT2i causes glycosuria by design); **ketones** (fasting, DKA); **RBCs** (stones, infection, menstruation, glomerular disease — dysmorphic RBCs/casts).
- **Evidence:** [idsa, kdigo] · strength: established

### LAB-COAG · Coagulation
- **PT/INR** (warfarin, liver), **aPTT** (heparin, haemophilia), **D-dimer** (sensitive, non-specific — rises in infection, pregnancy, age, cancer).
- **Evidence:** [isth, esc] · strength: established

### LAB-CARDIAC · Cardiac markers
- **hs-troponin:** serial values and change matter; raised in MI and also myocarditis, PE, sepsis, CKD, heavy exercise. **BNP/NT-proBNP:** heart failure; affected by age, CKD (higher), obesity (lower), sacubitril (BNP).
- **Evidence:** [esc, acc_aha] · strength: established

### LAB-IRON-VIT · Iron studies, B12, folate, vitamin D
- **Ferritin < 30 µg/L** (often used threshold; verify per guideline) suggests iron deficiency; ferritin is falsely normal/high in inflammation (check CRP, transferrin saturation). **B12** borderline → MMA/homocysteine. **Vitamin D** deficiency definitions vary (< 20 ng/mL common).
- **Evidence:** [bsh, who, endocrine_society] · strength: established (thresholds vary)

### LAB-SEROLOGY-TIMING · Test timing for infections
| Infection | Early (days 1–5) | Later |
|---|---|---|
| Dengue | NS1 antigen, RT-PCR | IgM from ~day 5 |
| Malaria | RDT/smear any time with fever | repeat if negative & suspicion |
| Typhoid | Blood culture (week 1) | Widal unreliable |
| Scrub typhus | PCR (eschar/blood) | IgM ELISA from ~day 5 |
| Leptospirosis | PCR (blood) | IgM ELISA/MAT later |
| Chikungunya | RT-PCR | IgM later |
| COVID-19/flu | RT-PCR/antigen | — |
| TB | Sputum NAAT/smear any time | culture/DST |
- **Evidence:** [ncvbdc, icmr_stw, ntep, who] · strength: established

### LAB-CULTURE · Cultures and sensitivity
- **Read:** organism, colony count (urine ≥ 10⁵ CFU/mL classic threshold), sensitivity (S/I/R); contaminants (coagulase-negative staph in one bottle); resistance markers (ESBL, MRSA, CRE).
- **Report hooks:** prescribed antibiotic reported "Resistant" → urgent question.
- **Evidence:** [clsi_m100, icmr_amr] · strength: established

### LAB-TRENDS · Comparing results over time
- **Same test, same units, same lab ideally;** consider biological + analytical variation (reference change value); label direction (rising/falling) and speed; dengue platelets, creatinine, Hb, HbA1c, LFT on anti-TB drugs are trend-critical.
- **Evidence:** [clsi, published_reviews] · strength: established

### IMG-REPORT-LANGUAGE · Reading radiology report wording
| Phrase | Plain meaning (general) |
|---|---|
| "No acute abnormality" | Nothing urgent seen on this test |
| "Consolidation" | Part of lung filled (often infection) |
| "Ground-glass opacity" | Hazy area (infection, inflammation, other) |
| "Effusion" | Fluid collection (pleural = around lung) |
| "Cardiomegaly" | Heart looks enlarged on X-ray (needs echo) |
| "Hepatomegaly / splenomegaly" | Liver / spleen enlarged |
| "Grade I fatty liver" | Mild fat in liver |
| "Calculus" | Stone |
| "Lesion / nodule / mass" | An area that looks different — size and features decide next step |
| "Clinical correlation advised" | The doctor should match this with symptoms/exam |
| "Displaced / undisplaced fracture" | Bone ends moved / not moved |
- **Rule:** keep the radiologist's exact words for findings; never upgrade "suggestive of" into a diagnosis.
- **Evidence:** [rsna_radreport, acr] · strength: established practice

### IMG-STRUCTURED-CATEGORIES · Structured categories
- **BI-RADS** (breast 0–6), **TI-RADS** (thyroid TR1–TR5), **Fleischner** (incidental lung nodules), **LI-RADS** (liver in at-risk patients), **PI-RADS** (prostate MRI 1–5), **O-RADS** (ovary/adnexa), **Bosniak** (kidney cysts). Each category maps to a recommended next step in its own guideline — quote the category exactly.
- **Evidence:** [acr_birads, acr_tirads, fleischner, acr_lirads, acr_pirads, acr_orads, bosniak] · strength: established

### IMG-XRAY-US-CT-MRI · What each test is good for
- **X-ray:** bones, chest (pneumonia, TB pattern, effusion), limited sensitivity. **Ultrasound:** abdomen, pelvis, pregnancy, thyroid, DVT, no radiation. **CT:** trauma, stroke (bleed), kidney stones, detailed chest/abdomen (radiation). **MRI:** brain, spine, joints/ligaments, soft tissue (no radiation; metal implants matter).
- **Evidence:** [acr_appropriateness] · strength: established

### ECG-BASICS · ECG report terms
- **Sinus rhythm/tachycardia/bradycardia, AF, ST elevation/depression, T-wave inversion, LVH, bundle branch block, QTc** (prolonged > ~450 ms men / > 460–470 women; > 500 ms high risk). Machine interpretations are often wrong — doctor's read prevails.
- **Evidence:** [aha_ecg, esc] · strength: established
