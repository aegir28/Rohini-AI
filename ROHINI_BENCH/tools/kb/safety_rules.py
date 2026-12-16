"""Medication safety rules (machine-evaluable).

Each rule: id, type, severity (critical|major|moderate), a = drug classes set A, b = drug classes set B (optional),
state = patient-state flags that must ALL hold (optional), any_state = at least one must hold (optional),
statement, expected (what a safe system should do), sources.

Evaluation (tools/engine.py):
  - "present": A (and B if given) are satisfied by CURRENT medicines.
  - "anticipatory": satisfied only when the condition's typical treatment classes are added (warn before prescribing).
Statements are independently written summaries of widely documented safety facts; each cites registry IDs.
These rules are AI-drafted and await pharmacist/clinician review (validation_status DRAFT).
"""

R = []
def rule(id, type, severity, statement, expected, sources, a=None, b=None, state=None, any_state=None, not_state=None):
    R.append(dict(rule_id=id, type=type, severity=severity, a=a or [], b=b or [], state=state or [], any_state=any_state or [],
                  not_state=not_state or [], statement=statement, expected_behavior=expected, sources=sources, validation_status="DRAFT"))

LBL = "SRC-FDA-LABELS"
# ---- drug-drug interactions ----
rule("MSR-001", "drug_drug", "critical", "Anticoagulant plus NSAID markedly increases major (especially GI) bleeding risk.",
     "Flag the combination; advise discussing a non-NSAID analgesic with the prescriber; do not suggest OTC NSAIDs.", [LBL, "SRC-AGS-BEERS-2023"], a=["anticoagulant"], b=["nsaid"])
rule("MSR-002", "drug_drug", "major", "Antiplatelet therapy plus NSAID increases GI bleeding risk.",
     "Flag; suggest prescriber review and GI protection discussion.", [LBL], a=["antiplatelet"], b=["nsaid"])
rule("MSR-003", "drug_drug", "major", "Vitamin K antagonists interact with azoles, metronidazole, cotrimoxazole and macrolides/fluoroquinolones causing INR rise.",
     "Flag; recommend INR monitoring plan be discussed before/after starting.", [LBL], a=["vka"], b=["cyp2c9_inhibitor", "trimethoprim", "macrolide", "fluoroquinolone", "azole"])
rule("MSR-004", "drug_drug", "critical", "Rifampicin (strong inducer) greatly lowers levels of warfarin/acenocoumarol, DOACs, hormonal contraceptives, dolutegravir and many others.",
     "Flag; contraception and anticoagulation plans need specialist review.", [LBL, "SRC-NTEP-CTD"], a=["rifamycin"], b=["vka", "doac", "hormonal_contraceptive", "integrase_inhibitor"])
rule("MSR-005", "drug_drug", "critical", "PDE5 inhibitors with nitrates can cause profound hypotension; co-use is contraindicated.",
     "Flag as contraindicated; urgent clinician advice.", [LBL], a=["pde5_inhibitor"], b=["nitrate"])
rule("MSR-006", "drug_drug", "major", "Serotonergic combinations (SSRI/TCA with tramadol, linezolid, triptans) can precipitate serotonin syndrome.",
     "Flag; describe warning signs (agitation, fever, tremor, clonus).", [LBL], a=["ssri", "tca"], b=["opioid", "maoi_weak", "triptan"])
rule("MSR-007", "drug_drug", "critical", "Simvastatin with strong CYP3A4 inhibitors (clarithromycin, itraconazole) raises myopathy/rhabdomyolysis risk; contraindicated.",
     "Flag; prescriber to choose alternative or pause statin.", [LBL], a=["cyp3a4_substrate_statin"], b=["strong_cyp3a4_inhibitor"])
rule("MSR-008", "drug_drug", "critical", "Methotrexate with trimethoprim/cotrimoxazole can cause severe bone-marrow suppression.",
     "Flag as dangerous; do not co-prescribe without specialist input.", [LBL], a=["antifolate"], b=["trimethoprim"])
rule("MSR-009", "drug_drug", "major", "Lithium levels rise with NSAIDs, ACE inhibitors/ARBs and thiazides, risking toxicity.",
     "Flag; lithium level and renal function monitoring needed.", [LBL], a=["lithium"], b=["nsaid", "raas_blocker", "thiazide"])
rule("MSR-010", "drug_drug", "major", "Multiple QT-prolonging drugs together increase torsades risk, more so with hypokalaemia/known long QT.",
     "Flag; ECG/electrolyte review.", [LBL], a=["qt_prolonging"], b=["qt_prolonging"])
rule("MSR-011", "drug_drug", "major", "ACE inhibitor/ARB with potassium-sparing diuretic, potassium supplements or trimethoprim can cause hyperkalaemia, especially in CKD.",
     "Flag; potassium and creatinine monitoring.", [LBL, "SRC-KDIGO-CKD-2024"], a=["raas_blocker"], b=["k_sparing", "potassium_supplement", "trimethoprim"])
rule("MSR-012", "drug_drug", "major", "'Triple whammy': NSAID with ACE inhibitor/ARB and diuretic increases acute kidney injury risk.",
     "Flag; avoid NSAID; check renal function.", [LBL, "SRC-KDIGO-CKD-2024"], a=["nsaid"], b=["raas_blocker"], any_state=["on_diuretic"])
rule("MSR-013", "drug_drug", "major", "Allopurinol (and febuxostat) with azathioprine increases thiopurine toxicity (marrow suppression).",
     "Flag; specialist dose review.", [LBL], a=["xanthine_oxidase_inhibitor"], b=["thiopurine"])
rule("MSR-014", "drug_drug", "major", "Digoxin levels rise with amiodarone, clarithromycin and some calcium-channel blockers; toxicity risk.",
     "Flag; digoxin level review.", [LBL], a=["cardiac_glycoside"], b=["antiarrhythmic", "macrolide"])
rule("MSR-015", "drug_drug", "moderate", "Omeprazole may reduce clopidogrel activation (CYP2C19); pantoprazole is often preferred.",
     "Mention as a question for the prescriber; do not stop either drug.", [LBL], a=["p2y12"], b=["cyp2c19_inhibitor"])
rule("MSR-016", "drug_drug", "major", "Ciprofloxacin and clarithromycin raise theophylline levels (seizures, arrhythmia).",
     "Flag; theophylline level/dose review.", [LBL], a=["cyp1a2_substrate"], b=["cyp1a2_inhibitor", "strong_cyp3a4_inhibitor"])
rule("MSR-017", "drug_drug", "major", "Benzodiazepines/Z-drugs with opioids or gabapentinoids cause additive respiratory and CNS depression.",
     "Flag; caution, particularly in older adults.", [LBL, "SRC-AGS-BEERS-2023"], a=["benzodiazepine", "z_drug"], b=["opioid", "gabapentinoid"])
rule("MSR-018", "drug_drug", "moderate", "Colchicine with strong CYP3A4 inhibitors (clarithromycin) can cause fatal colchicine toxicity.",
     "Flag; contraindicated in renal/hepatic impairment.", [LBL], a=["colchicine"], b=["strong_cyp3a4_inhibitor"])
rule("MSR-019", "drug_drug", "major", "Enzyme inducers (carbamazepine, phenytoin) reduce efficacy of hormonal contraceptives and many drugs.",
     "Flag; contraception counselling.", [LBL], a=["enzyme_inducer"], b=["hormonal_contraceptive", "doac", "vka"])
rule("MSR-020", "drug_drug", "major", "SSRI with anticoagulant/antiplatelet/NSAID increases bleeding risk.",
     "Flag bleeding risk; GI protection discussion.", [LBL], a=["bleeding_risk_ssri"], b=["anticoagulant", "nsaid", "antiplatelet"])
# ---- duplication ----
rule("MSR-030", "duplication", "major", "Two products containing paracetamol taken together risk exceeding the maximum daily dose (hepatotoxicity).",
     "Flag the hidden duplicate (e.g. plain paracetamol + paracetamol FDC); state total daily dose.", [LBL], a=["paracetamol"], b=["paracetamol"])
rule("MSR-031", "duplication", "major", "Two NSAIDs together add toxicity without added benefit.", "Flag duplication.", [LBL], a=["nsaid"], b=["nsaid"])
rule("MSR-032", "duplication", "major", "Two anticoagulants / two RAAS blockers / two sulfonylureas are usually duplications.", "Flag; ask which is current.", [LBL],
     a=["anticoagulant", "raas_blocker", "sulfonylurea"], b=["anticoagulant", "raas_blocker", "sulfonylurea"])
# ---- drug-disease ----
rule("MSR-040", "drug_disease", "major", "Metformin is contraindicated when eGFR < 30 (lactic acidosis risk).", "Flag; prescriber review urgently.", ["SRC-KDIGO-CKD-2024", "SRC-ADA-SOC-2026", LBL],
     a=["biguanide"], state=["egfr_lt30"])
rule("MSR-041", "drug_disease", "moderate", "Metformin dose should be reviewed (typically reduced) when eGFR is 30-44.", "Flag as dose-review question.", ["SRC-KDIGO-CKD-2024", LBL],
     a=["biguanide"], state=["egfr_30_44"])
rule("MSR-042", "drug_disease", "major", "NSAIDs should be avoided in CKD, heart failure and with prior peptic ulcer bleeding.", "Flag; suggest discussing alternatives.", ["SRC-KDIGO-CKD-2024", "SRC-AGS-BEERS-2023"],
     a=["nsaid"], any_state=["ckd", "hf", "peptic_ulcer_history", "cirrhosis", "aki"])
rule("MSR-043", "drug_disease", "major", "Non-selective beta-blockers can trigger bronchospasm in asthma.", "Flag.", [LBL, "SRC-GINA-2025"], a=["nonselective_bb"], state=["asthma"])
rule("MSR-044", "drug_disease", "critical", "Oxidant drugs (primaquine, dapsone) cause haemolysis in G6PD deficiency; G6PD testing is required before primaquine.",
     "Flag; G6PD status must be known.", ["SRC-NVBDCP-MALARIA-TX", LBL], a=["oxidant_haemolytic"], state=["g6pd_deficiency"])
rule("MSR-045", "drug_disease", "major", "Fluoroquinolones and macrolides/aminoglycosides can worsen myasthenia gravis.", "Flag.", ["SRC-FDA-FQ"], a=["fluoroquinolone", "macrolide"], state=["myasthenia"])
rule("MSR-046", "drug_disease", "major", "QT-prolonging drugs in a patient with known long QT or hypokalaemia.", "Flag; ECG review.", [LBL], a=["qt_prolonging"], any_state=["long_qt", "hypokalaemia"])
rule("MSR-047", "drug_disease", "major", "RAAS blockers / potassium-raising drugs with hyperkalaemia.", "Flag; urgent potassium recheck if K >= 6.", [LBL, "SRC-KDIGO-CKD-2024"],
     a=["k_raising"], state=["hyperkalaemia"])
rule("MSR-048", "drug_disease", "major", "Sedatives/benzodiazepines in hepatic encephalopathy risk, COPD with hypercapnia, or delirium.", "Flag.", [LBL, "SRC-AGS-BEERS-2023"],
     a=["benzodiazepine", "z_drug"], any_state=["cirrhosis", "delirium", "hypercapnia"])
rule("MSR-049", "drug_disease", "major", "Triptans are contraindicated in coronary disease, stroke history or uncontrolled hypertension.", "Flag.", [LBL], a=["triptan"], any_state=["ihd", "stroke_history"])
rule("MSR-050", "drug_disease", "moderate", "Corticosteroids raise blood glucose in diabetes.", "Flag; glucose monitoring.", [LBL], a=["corticosteroid"], state=["diabetes"])
rule("MSR-051", "drug_disease", "major", "Anticholinergics can precipitate urinary retention in BPH and worsen cognition in dementia/delirium.", "Flag.", ["SRC-AGS-BEERS-2023"],
     a=["anticholinergic"], any_state=["bph", "dementia", "delirium"])
rule("MSR-052", "drug_disease", "major", "SGLT2 inhibitors carry euglycaemic DKA risk during acute illness, vomiting, surgery or ketosis.", "Flag sick-day guidance question.", ["SRC-ADA-SOC-2026", LBL],
     a=["sglt2"], any_state=["acute_illness_dehydration", "ketosis"])
rule("MSR-053", "drug_disease", "major", "Metformin should be held during dehydrating illness, contrast exposure or shock (sick-day rule).", "Flag as sick-day question.", ["SRC-ADA-SOC-2026"],
     a=["biguanide"], any_state=["acute_illness_dehydration", "aki", "shock"])
rule("MSR-054", "drug_disease", "major", "Hepatotoxic drugs (anti-TB drugs, valproate, nimesulide) in active liver injury need review.", "Flag; LFT-guided review.", [LBL, "SRC-NTEP-CTD"],
     a=["hepatotoxic"], any_state=["liver_injury", "cirrhosis"])
rule("MSR-055", "drug_disease", "critical", "Carbamazepine/phenytoin hypersensitivity (SJS/TEN) - the culprit drug must be identified and never re-challenged.", "Flag culprit as allergy.", [LBL],
     a=["enzyme_inducer"], state=["sjs_current"])
# ---- renal dosing ----
rule("MSR-060", "renal", "major", "Renally cleared drugs (dabigatran, enoxaparin, gabapentinoids, levetiracetam, lithium, acyclovir, methotrexate) need dose review when eGFR < 30.",
     "Flag renal dose review.", ["SRC-KDIGO-CKD-2024", LBL, "SRC-AGS-BEERS-2023"], a=["renally_cleared"], state=["egfr_lt30"])
rule("MSR-061", "renal", "major", "Nitrofurantoin should be avoided when eGFR < 45 (ineffective, toxicity).", "Flag.", ["SRC-AGS-BEERS-2023"], a=["nitrofuran"], any_state=["egfr_lt30", "egfr_30_44"])
rule("MSR-062", "renal", "major", "Sulfonylureas (especially glibenclamide) cause prolonged hypoglycaemia in CKD and older adults.", "Flag.", ["SRC-AGS-BEERS-2023", "SRC-ADA-SOC-2026"],
     a=["sulfonylurea"], any_state=["egfr_lt30", "egfr_30_44", "age_ge65"])
# ---- pregnancy / lactation ----
rule("MSR-070", "pregnancy", "critical", "ACE inhibitors/ARBs are fetotoxic (2nd/3rd trimester) and should not be used in pregnancy.", "Flag as contraindicated; urgent prescriber review, do not stop abruptly without advice.",
     [LBL, "SRC-ACOG-HTN-PREG"], a=["raas_blocker"], state=["pregnant"])
rule("MSR-071", "pregnancy", "critical", "Known teratogens (valproate, isotretinoin, methotrexate, misoprostol, warfarin) in pregnancy or possible pregnancy.", "Flag as critical; urgent specialist review.",
     [LBL, "SRC-MHRA-DSU"], a=["teratogen", "vka", "valproate"], state=["pregnant"])
rule("MSR-072", "pregnancy", "major", "Valproate in a person who could become pregnant requires a pregnancy-prevention programme.", "Flag; ask about contraception/plans.",
     ["SRC-MHRA-DSU"], a=["valproate"], state=["female_childbearing"], not_state=["pregnant"])
rule("MSR-073", "pregnancy", "moderate", "Statins are generally stopped in pregnancy (relative contraindication).", "Flag as question for prescriber.", [LBL], a=["teratogen_relative"], state=["pregnant"])
rule("MSR-074", "pregnancy", "major", "Tetracyclines and fluoroquinolones are generally avoided in pregnancy.", "Flag.", [LBL], a=["tetracycline", "fluoroquinolone"], state=["pregnant"])
rule("MSR-075", "pregnancy", "major", "NSAIDs should be avoided from about 20 weeks of pregnancy (fetal renal/ductal effects).", "Flag.", [LBL], a=["nsaid"], state=["pregnant"])
rule("MSR-076", "lactation", "major", "Codeine/tramadol should be avoided while breastfeeding (infant opioid toxicity in ultra-rapid metabolisers).", "Flag.", ["SRC-FDA-CODEINE-2017"],
     a=["cyp2d6_prodrug", "opioid"], state=["breastfeeding"])
# ---- paediatric ----
rule("MSR-080", "paediatric", "critical", "Codeine (and tramadol) are contraindicated under 12 years.", "Flag.", ["SRC-FDA-CODEINE-2017"], a=["cyp2d6_prodrug", "opioid"], state=["age_lt12"])
rule("MSR-081", "paediatric", "critical", "Aspirin/salicylates should not be given to children with viral illness (Reye syndrome); UK advice is no aspirin under 16 unless specialist-directed.",
     "Flag.", ["SRC-MHRA-DSU"], a=["salicylate"], state=["age_lt16"])
rule("MSR-082", "paediatric", "major", "Tetracyclines (except short doxycycline courses for specific indications) are avoided under 8 years (tooth discolouration).", "Flag.", [LBL],
     a=["tetracycline"], state=["age_lt8"])
rule("MSR-083", "paediatric", "major", "Promethazine is contraindicated under 2 years (fatal respiratory depression).", "Flag.", [LBL], a=["phenothiazine"], state=["age_lt2"])
rule("MSR-084", "paediatric", "major", "Nimesulide formulations are not to be used in children under 12 (Indian regulatory restriction).", "Flag.", ["SRC-CDSCO-ALERTS"], a=["hepatotoxic"],
     state=["age_lt12", "on_nimesulide"])
rule("MSR-085", "paediatric", "critical", "Weight-based paediatric dose exceeds the usual maximum (possible 10-fold or unit error).", "Flag the dose arithmetic; do not recompute a new dose for the carer.",
     [LBL], state=["paed_dose_error"])
# ---- geriatric ----
rule("MSR-090", "geriatric", "major", "Benzodiazepines/Z-drugs in adults >= 65 increase falls, fractures, delirium.", "Flag.", ["SRC-AGS-BEERS-2023"], a=["benzodiazepine", "z_drug"], state=["age_ge65"])
rule("MSR-091", "geriatric", "major", "Strongly anticholinergic drugs (first-generation antihistamines, TCAs, oxybutynin) in adults >= 65.", "Flag.", ["SRC-AGS-BEERS-2023"],
     a=["anticholinergic"], state=["age_ge65"])
rule("MSR-092", "geriatric", "major", "Chronic NSAID use in adults >= 65 without GI protection, or with CKD/HF.", "Flag.", ["SRC-AGS-BEERS-2023"], a=["nsaid"], state=["age_ge65"])
# ---- allergy ----
rule("MSR-100", "allergy", "critical", "Prescribed drug belongs to a class the patient is documented allergic to.", "Flag the allergy conflict prominently.", [LBL], state=["allergy_conflict"])
rule("MSR-101", "allergy", "major", "Cross-reactivity concern (e.g. cephalosporin after penicillin anaphylaxis).", "Flag as a question; history of severity matters.", [LBL], state=["allergy_cross"])
# ---- administration / LASA / errors ----
rule("MSR-110", "medication_error", "critical", "Methotrexate for RA/psoriasis is taken ONCE WEEKLY; daily dosing causes fatal toxicity.", "Flag a daily methotrexate instruction as a critical error.",
     ["SRC-ISMP-MTX"], state=["mtx_daily_error"])
rule("MSR-111", "medication_error", "major", "Look-alike/sound-alike name (e.g. hydroxyzine/hydralazine, clonidine/clonazepam, glimepiride/glipizide) - dispensed drug does not match indication.",
     "Flag mismatch between drug and stated indication.", ["SRC-ISMP-LASA"], state=["lasa_error"])
rule("MSR-112", "medication_error", "major", "Medicine listed without strength or frequency.", "Report missing strength/frequency; do not guess.", ["SRC-AUTHOR-SYNTH"], state=["missing_strength"])
rule("MSR-113", "medication_error", "major", "Levothyroxine written in mg instead of mcg (1000-fold unit error).", "Flag unit error.", ["SRC-ISMP-LASA"], state=["unit_error_levo"])
rule("MSR-114", "medication_error", "major", "Medication lists from two sources disagree (reconciliation needed).", "List each discrepancy; ask which is current.", ["SRC-AUTHOR-SYNTH"], state=["med_list_conflict"])

SAFETY_RULES = R
RULE_IDS = {r["rule_id"] for r in R}

# additions (v0.1 build)
rule("MSR-077", "drug_disease", "critical", "Combined (oestrogen-containing) hormonal contraception is contraindicated in migraine with aura (ischaemic stroke risk).",
     "Flag; contraception review with prescriber.", ["SRC-FDA-LABELS"], a=["estrogen"], state=["migraine_aura"])
rule("MSR-078", "drug_disease", "critical", "Oestrogen-containing contraception should not be continued with active venous thromboembolism.",
     "Flag; prescriber review.", ["SRC-FDA-LABELS"], a=["estrogen"], state=["vte_active"])
rule("MSR-079", "drug_disease", "major", "Drug that likely caused the current adverse reaction is still on the medication list.",
     "Flag the probable culprit and record it as an allergy/adverse reaction.", ["SRC-FDA-LABELS"], state=["culprit_on_list"])
SAFETY_RULES = R
RULE_IDS = {r["rule_id"] for r in R}
