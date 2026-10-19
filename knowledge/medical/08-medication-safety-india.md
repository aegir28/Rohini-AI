---
id: kb-08-medication-safety
version: 0.1.0
status: draft
specialties: [medication_safety, general_medicine, family_medicine, geriatrics, nephrology, hepatology, obstetrics, pediatrics, infectious_disease]
complements: [registry/medicines.yaml, registry/interactions.yaml, registry/_src/medicines_clinical.yaml]
---

# 08 · Medication safety (India focus)

Agent Jenny only raises **questions for the doctor/pharmacist**; it never tells a person to start, stop or change a medicine.
Checks are done by **ingredient**, not brand.

## Contents
MED-PRINCIPLES · MED-FDC-INDIA · MED-DUPLICATES · MED-PARACETAMOL · MED-NSAIDS · MED-ANTIBIOTICS · MED-STEROIDS ·
MED-HIGH-ALERT · MED-INTERACTIONS · MED-QT · MED-KIDNEY · MED-LIVER · MED-ELDERLY · MED-PREG-CHILD · MED-ADR ·
MED-OTC-HERBAL · MED-ADHERENCE

---

### MED-PRINCIPLES · How to check a prescription
1. Map each brand → generic ingredients + strength (registry; unknown brand → "likely composition, confirm with pharmacist", flagged for admin).
2. Compute schedule: OD = once daily, BD = twice, TDS = three times, QID = four, HS = at bedtime, SOS/PRN = only when needed, AC/PC = before/after food, "x 5/7" = for 5 days, "1-0-1" = morning-0-night.
3. Compute course start/end from the prescription date; status ongoing/ended.
4. Check: duplicates by ingredient, daily maximums, interactions, allergy match, pregnancy/breastfeeding, kidney/liver, age, indication fit (e.g. antibiotic for clearly viral illness).
5. Output only questions, ranked by risk.
- **Evidence:** [bnf, nlem, who_eml, icmr_amr] · strength: established

### MED-FDC-INDIA · Fixed-dose combinations common in India
- **Cough/cold:** chlorpheniramine/cetirizine/levocetirizine + phenylephrine + paracetamol (+ caffeine); dextromethorphan combinations ("DX/DM"); "LS" syrups commonly = **levosalbutamol + ambroxol + guaifenesin** (composition varies by brand — always verify the label); codeine-containing syrups (Schedule H/abuse potential).
- **Pain:** aceclofenac + paracetamol (± serratiopeptidase, thiocolchicoside), diclofenac + paracetamol, tramadol + paracetamol.
- **GI:** pantoprazole + domperidone/levosulpiride; ofloxacin + ornidazole (frequently used for diarrhoea — question the need).
- **Diabetes/BP:** metformin + glimepiride/gliptin; telmisartan + amlodipine/hydrochlorothiazide.
- **Regulatory:** India has prohibited several irrational FDCs (CDSCO notifications, e.g. 2016, 2018, 2023) — check against the **current** CDSCO banned list before flagging.
- **Report hooks:** expand every FDC into ingredients before duplicate/interaction checks; a combination with levosalbutamol can cause palpitations/tremor; an antihistamine + decongestant can raise BP or cause urinary retention (older men).
- **Evidence:** [cdsco, nlem, bnf] · strength: established (regulatory facts — verify current list)

### MED-DUPLICATES · Same ingredient twice
- **Common patterns:** paracetamol in a tablet + a cold/flu combination; ambroxol tablet + an "LS"/ambroxol syrup; two antihistamines (levocetirizine + chlorpheniramine in a syrup); two NSAIDs; two PPIs; two drugs from the same class (two ARBs, ACE-I + ARB).
- **Report hooks:** "Two of your medicines may contain [ingredient] — ask your pharmacist whether the total amount is right."
- **Evidence:** [bnf, ismp] · strength: established

### MED-PARACETAMOL · Paracetamol
- **Adult usual max:** 4 g/day (lower — often 2–3 g/day — with liver disease, chronic alcohol use, low body weight/malnutrition; verify per guideline). Many Indian brands are 500 or 650 mg.
- **SOS** means only when fever/pain — keep that wording.
- **Evidence:** [bnf, nice] · strength: established

### MED-NSAIDS · NSAIDs (ibuprofen, diclofenac, aceclofenac, naproxen, etoricoxib…)
- **Risks:** stomach bleeding, kidney injury (especially with dehydration, ACE-I/ARB + diuretic = "triple whammy"), raised BP, heart failure worsening, avoided in dengue and late pregnancy, asthma sensitivity in some.
- **Evidence:** [bnf, kdigo, ncvbdc] · strength: established

### MED-ANTIBIOTICS · Antibiotic stewardship
- **ICMR AMR guidance and WHO AWaRe:** prefer narrow-spectrum "Access" antibiotics; reserve "Watch/Reserve" (e.g. 3rd-gen cephalosporins, fluoroquinolones, carbapenems) for clear indications; cultures before antibiotics where possible; defined durations.
- **Common questions:** antibiotic for a clearly viral cold/acute diarrhoea; fluoroquinolone for long cough (may mask TB, tendon/QT risks); azithromycin (QT, interactions) usual adult courses are short (3–5 days, indication-dependent); course completed without improvement → reassess diagnosis.
- **Evidence:** [icmr_amr, who_aware, ntep] · strength: established

### MED-STEROIDS · Corticosteroids
- **Oral:** raise sugar, BP, infection risk (TB reactivation, fungal incl. mucormycosis), stomach issues, mood; long courses need tapering. **Topical:** potent steroid combination creams for fungal rashes worsen dermatophytosis.
- **Evidence:** [bnf, iadvl] · strength: established

### MED-HIGH-ALERT · High-alert medicines
- **Insulin, sulfonylureas, anticoagulants (warfarin, DOACs, heparin), antiplatelets, opioids, methotrexate (weekly — daily dosing errors are fatal), digoxin, lithium, antiepileptics, potassium, chemotherapy.**
- **Report hooks:** methotrexate written "daily" → urgent question; warfarin without INR monitoring documented → question.
- **Evidence:** [ismp, who_medication_without_harm] · strength: established

### MED-INTERACTIONS · Important interactions (examples, by ingredient)
| Combination | Risk |
|---|---|
| Warfarin + many antibiotics, antifungals, NSAIDs, amiodarone | Bleeding / INR change |
| Clopidogrel + omeprazole/esomeprazole | Reduced antiplatelet effect (pantoprazole preferred in some guidance) |
| Statins (simvastatin/atorvastatin) + clarithromycin/erythromycin/azole antifungals | Muscle injury |
| ACE-I/ARB + spironolactone/potassium/NSAID | High potassium, kidney injury |
| SSRIs/SNRIs + tramadol/linezolid/triptans | Serotonin syndrome |
| Sildenafil/tadalafil + nitrates | Severe low BP |
| Methotrexate + trimethoprim/co-trimoxazole, NSAIDs | Marrow/kidney toxicity |
| Lithium + NSAIDs, diuretics, ACE-I | Lithium toxicity |
| Allopurinol + azathioprine | Marrow toxicity |
| Rifampicin + many drugs (OCPs, warfarin, antiretrovirals, steroids) | Reduced effect |
| Levothyroxine + calcium/iron/PPI/antacids | Reduced absorption |
| Metformin + iodinated contrast with low eGFR | Lactic acidosis risk (per guidance) |
| Sedatives/opioids + alcohol/antihistamines | Drowsiness, breathing suppression |
- **Evidence:** [bnf, lexicomp_ref, stockley] · strength: established

### MED-QT · QT-prolonging medicines
- **Examples:** azithromycin, clarithromycin, fluoroquinolones, ondansetron, domperidone, hydroxychloroquine, some antipsychotics/antidepressants, methadone. Risk higher with low K/Mg, heart disease, combinations.
- **Evidence:** [crediblemeds, bnf] · strength: established

### MED-KIDNEY · Kidney dose adjustment
- **Check eGFR for:** metformin, many antibiotics (e.g. nitrofurantoin, aminoglycosides, levofloxacin), gabapentin/pregabalin, DOACs, allopurinol, digoxin, lithium; avoid NSAIDs in CKD.
- **Evidence:** [kdigo, bnf] · strength: established

### MED-LIVER · Liver disease and hepatotoxic medicines
- **Watch:** paracetamol dose, anti-TB drugs (monitor LFT), methotrexate, valproate, amoxicillin-clavulanate, statins (usually safe; monitor), herbal supplements.
- **Evidence:** [easl, aasld, ntep] · strength: established

### MED-ELDERLY · Older adults
- See GER-POLYPHARMACY (Beers/STOPP-START): anticholinergic burden, falls, kidney function, duplicates.
- **Evidence:** [ags_beers_2023, stopp_start_v3] · strength: established

### MED-PREG-CHILD · Pregnancy, breastfeeding and children
- See OBS-MEDS. Children: weight-based dosing; avoid aspirin (Reye's), codeine (< 12 y), tetracyclines (< 8 y, with exceptions), fluoroquinolones (generally), adult-strength cold combinations in young children.
- **Evidence:** [bnf_children, iap, fda] · strength: established

### MED-ADR · Adverse drug reactions to recognise
- **Rash + fever + mucosal ulcers (SJS/TEN), angioedema with ACE-I, cough with ACE-I, ankle swelling with amlodipine, low sodium with thiazides/SSRIs/carbamazepine, hypoglycaemia with sulfonylureas, tendon pain with fluoroquinolones, jaundice with anti-TB drugs, muscle pain with statins, B12 deficiency with metformin/PPIs, extrapyramidal effects with metoclopramide/levosulpiride/flunarizine.**
- **India pharmacovigilance:** PvPI (ADR reporting).
- **Evidence:** [pvpi, bnf] · strength: established

### MED-OTC-HERBAL · Self-medication, OTC and herbal/ayurvedic products
- **Ask about:** OTC painkillers, antibiotics bought without prescription, steroid creams, herbal/ayurvedic/homeopathic products (some contain heavy metals or undeclared steroids), supplements (high-dose vitamin D, iron, calcium).
- **Evidence:** [who, cdsco, published_reviews] · strength: established

### MED-ADHERENCE · Adherence and access
- **Ask:** missed doses, stopped early when feeling better, cost (Jan Aushadhi generics), confusion from multiple brands of the same drug.
- **Evidence:** [who, nhm] · strength: established
