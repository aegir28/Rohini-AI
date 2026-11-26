# Competitor research: Indian cardiac and monitoring health-AI (Tricog Health, Dozee, AiSteth)

Research date: 2026-11-24. Read with `company/playbooks/positioning.md` and `company/strategy/research-landscape.md`.

## Method and labels (read first)

- Public information only. No logins, private systems or non-public material were accessed.
- **Page fetch was blocked** in this session (hosts such as tricog.com, dozee.io, yourstory.com and accessdata.fda.gov did not resolve). Everything below rests on **web search result summaries** that quoted or paraphrased the pages. Treat every figure as "as reported by a search summary of that page" until the primary page is opened.
- Labels: **[company]** = company's own claim or company-run site/press release; **[press]** = media; **[govt]** = government or regulator record; **[peer-reviewed]** = journal paper; **[aggregator]** = CB Insights, Inc42 auto-pages, Dealroom etc.; **[inferred]** = my inference, not in a source; **unverified** = could not confirm.
- Dates: where the search summary showed no publication date it says "date not shown". Today is 2026-11-24.
- Writing rule for Rohini AI: nothing here may be used in outreach or decks as a fact until the primary page is opened.

---

## 1. Tricog Health (InstaECG, InstaEcho, VCardia)

### 1.1 Business model, who pays, scale, funding
- **Model:** B2B pay-per-use remote ECG interpretation (AI first read plus cardiologist verification), sold to hospitals, clinics, diagnostic centres, and to state governments for STEMI programmes. Pay-per-use is stated by Inc42 profile [press/aggregator, date not shown, https://inc42.com/startups/tricog-growth-story]. Dealroom lists it as SaaS, B2B [aggregator, https://dealroom.co/companies/tricog-health/]. Also sells connected-ECG hardware (VCardia, the "Tricog Communicator" that links existing machines) [company, https://tricog.com/vcardia/, date not shown] and a retail ECG shop [company, https://shop.tricog.com/, date not shown].
- **Public price:** none found. No per-ECG rupee rate for Maharashtra or Karnataka contracts found (tender documents would hold it): unverified.
- **Government programmes (the key revenue channel):**
  - Maharashtra STEMI programme, started January 2020 in 12 districts with Tricog [press, Analytics India Magazine, https://analyticsindiamag.com/ai-helps-save-6000-at-ri%73k-heart-patients-in-maharashtra, date not shown]. Reported cumulative: 57.91 lakh ECGs over six years, 2,415 spoke facilities, 99 hubs, 34 districts, 34,032 STEMI cases identified [govt figures via press, Free Press Journal, https://www.freepressjournal.in/mumbai/maharashtras-stemi-network-detects-179-lakh-critical-cardiac-findings-in-579-lakh-ecgs, date not shown; the "six years" implies about 2026].
  - Karnataka Puneeth Rajkumar Hrudaya Jyothi: 11.77 lakh patients screened, Mar 2023 to Feb 2026, 96 facilities (10 PCI hubs, 86 spokes); claimed STEMI mortality 20.2% to 16.1% and 8,581 lives saved [NITI Frontier Tech advocacy story, https://frontiertech.niti.gov.in/story/how-karnataka-built-an-ai-powered-cardiac-lifeline-that-helped-save-thousands-of-lives, 2026]. NITI's own disclaimer says its repository metrics are not endorsed by NITI (https://frontiertech.niti.gov.in/disclaimer/). **No independent evaluation found.** Phase 2 added tenecteplase at spokes; government procurement Rs 32 crore for the drug [press, Deccan Herald, https://www.deccanherald.com/india/karnataka/phase-2-of-puneeth-rajkumar-hrudaya-jyothi-scheme-to-be-launched-today-2937383, date not shown].
- **Scale (company claims):** "over 2,500 cath labs, hospitals, clinics, diagnostic centres" (2020 Series B coverage, https://www.businessinsider.in/business/startups/news/this-indian-healthtech-firm-is-using-ai-to-help-patients-suffering-from-heart-diseases/articleshow/74456797.cms, 2020-03); a later profile says "over 5,000 locations across 16 countries" [company-aligned, https://www.globalprivatecapital.org/newsroom/spotlight-on-better-tech-tricog-health/, date not shown]. The two numbers differ by date; unverified.
- **Funding:** Series B US$10.5M, Mar 2020 [press, Business Standard, https://business-standard.com/article/companies/health-tech-start-up-tricog-raises-10-5-mn-from-japanese-us-investors-120030301463_1.html, 2020-03-03]; Series B2 US$8.5M, Apr 2023, Omron Healthcare and Sony Innovation Fund with UTEC, Inventus, SG Innovate, press says about US$30M total [press, Entrepreneur India, https://www.entrepreneur.com/en-in/news-and-trends/tricog-raises-85-million-in-series-b2-funding/450115, 2023]. A "Corporate Minority - II" round dated 2025-11-12 with Omron appears only in CB Insights (https://www.cbinsights.com/company/tricog-health-services/financials): **unverified**. Totals conflict: Inc42 US$23.0M, CB Insights US$32.51M, press about US$30M.
- **Revenue:** Inc42's auto-page shows FY25 revenue Rs 77.7 crore (up 764%) and net loss Rs 1.3 crore, FY24 Rs 9.0 crore [aggregator, https://inc42.com/company/tricog-health/financials/, date not shown]. The page's own year labelling looks inconsistent, so **unverified; do not quote**.

### 1.2 Product and usability
- **Hub-and-spoke workflow (company):** A nurse or technician at a spoke takes a 12-lead ECG on a connected machine; data goes by GSM/Wi-Fi to the Tricog cloud; AI makes a preliminary read; cardiologists at Tricog's 24x7 hub verify; the report returns by mobile app, email (text message mentioned in one page) in minutes. A STEMI triggers automatic alerts to both the spoke and the central hub so local staff can start thrombolysis and refer to a PCI hub [company, https://tricog.com/tricogs-hub-and-spoke-model/ and https://tricog.com/instaecg/, dates not shown].
- **Turnaround claims (company, inconsistent):** under 20 minutes standard and within 10 minutes critical (https://tricog.com/instaecg/); "within 10 mins" (Digital Health Hub award listing, https://www.digitalhealthhub.org/award-finalists/NJYZvxew); about 3 minutes ECG-to-diagnosis in the Maharashtra programme (Tricog news, https://tricog.com/news/stemi-programme-in-pune-solapur/). No independent verification of any: unverified.
- **Hardware:** Tricog Communicator is an IoT box that connects existing 12-lead machines (said compatible with 12+ brands) [company, https://tricog.com/?p=421]; VCardia is a cloud-connected ECG machine and phone app [company, https://tricog.com/vcardia/]. A GE ECG device is named in one profile [company-aligned, globalprivatecapital link above].
- **Who sees what:** clinician/nurse sees the verified report in the app or portal; remote expert is a Tricog-employed cardiologist team; the patient is not the primary user [inferred from the above].
- **Languages:** not found in any source: unverified.

### 1.3 AI and tech as publicly described
- **Models:** Tricog says its core IP is in the cloud algorithms ("proprietary algorithms"; AI-aided interpretation) [company, https://tricog.com/instaecg/]. No architecture paper by Tricog found: model types unverified.
- **Validation, named:** Tricog does not appear to publish its core arrhythmia/STEMI algorithm accuracy; I found no peer-reviewed Tricog-authored accuracy paper (search summaries, 2026-11). The strongest named study is the Kenya AI-ECG paper for left ventricular systolic dysfunction (LVEF below 40%): sensitivity 95.6%, specificity 79.4%, NPV 99.1%, against echo; cross-sectional, eight outpatient facilities in Kenya, June to December 2024; only 1,444 participants had paired echo, LVSD confirmed in 14.1%; the ESC release quotes a 5,992-person cohort; funded by AstraZeneca; Tricog gave in-kind ECG and echo acquisition; the algorithm was supplied by "Medical AI"; several authors disclose Tricog ties [peer-reviewed JAMA Cardiology via press: https://www.escardio.org/The-ESC/Press-Office/Press-releases/AI-enabled-ECG-algorithm-performs-well-in-the-early-detection-of-heart-failure-in-Kenya (2025-05); https://www.newswise.com/articles/ai-powered-electrocardiogram-detects-early-signs-of-heart-failure; Tricog copy https://tricog.com/wp-content/uploads/2026/05/artificial-intelligence-electrocardiogram-and-lvsd-in-kenya.pdf]. Caveat: the 5,992 versus 1,444 figures need checking in the full paper. The model is likely not Tricog's own (algorithm credited to another company): inferred.
- Tricog's own low-LVEF model page cites an earlier Korean model (Kwon et al., 2019, 89.8% sensitivity, 94.0% specificity) and an unpublished retrospective single-Indian-clinic result (84% / 95.25%) [company, https://tricog.com/digital-health/, date not shown]. Unpublished = unverified.
- **Regulatory:** Tricog's pages list ISO 13485, ISO/IEC 27001 (BSI), CE and CDSCO logos [company, https://tricog.com/regulatory-compliance, https://tricog.com/2024/08/28]. What each covers (device class, intended use) was not shown. **No FDA clearance found.** HIPAA compliance is claimed on a company page; no attestation seen: unverified.
- **Critiques and failure modes:** none found specific to Tricog. General: ECG AI trained mainly on other populations may underperform in new ones [inferred]; the programme-level mortality claim for Karnataka has no independent evaluation.

### 1.4 Backend, frontend, infra clues
- Cloud-connected ECG over GSM/Wi-Fi (company, vcardia and instaecg links above). A manual says ECGs are captured without internet and uploaded later; keep 15% battery for delayed upload [company, https://vcardiamanual.tricog.com/faqs, date not shown], which is an offline-first pattern.
- A third-party agency blog lists Python, PyTorch, AWS EC2/S3, WebSocket, React, Spark for Tricog-type work [secondary, https://ybmlabs.com/blog/how-ai-is-transforming-healthcare-in-india-a-case-study, date not shown]: **unverified, may not be Tricog's own stack**. Cloud provider is not confirmed by Tricog or AWS (no AI First or AWS case study found).
- A Canadian patent record (CIPO 3104720) surfaced in a search and may relate; not read: unverified.

### 1.5 Human-in-the-loop design
- AI makes the preliminary read; a cardiologist at the hub verifies every report before it goes to the clinic (company, https://tricog.com/instaecg/). STEMI is auto-alerted to both ends, then the local clinician acts. So the AI never reaches the clinician unsupervised in the core service [company claim].
- Rohini relevance: the human gate sits between AI and the person who acts; turnaround is the trade-off. Rohini's equivalent is "the doctor decides"; optional paid human review is a possible later tier [inferred].

### 1.6 Go-to-market and moats
- Government programme wins (Maharashtra, Karnataka) plus hospital pay-per-use; equipment OEM tie-ups (OEM panel, https://tricog.com/regulatory-compliance); investors strategic (Omron, Sony). Moats: embedded state workflows, a 24x7 cardiologist hub, device-agnostic Communicator, years of ECG data [inferred].

### 1.7 Weaknesses and risks
- Core accuracy not publicly published; key outcome claims are government or company; cost of 24x7 human hub limits margin [inferred]; dependence on a few state contracts [inferred]; revenue unverified.

### 1.8 What Rohini could ethically borrow, and must not copy
- Borrow: human verification before output reaches a decision maker; offline capture then upload; one clear alert for the one urgent thing; publish where the evidence is thin.
- Do not copy: pay-per-read pricing that rewards volume (conflicts with Rohini's flat subscription); programme mortality claims without independent evaluation; any "lives saved" language; urgency/STEMI-style triage claims (Rohini is not diagnostic).

---

## 2. Dozee (Turtle Shell Technologies)

### 2.1 Business model, who pays, scale, funding
- **Model:** hospital-side B2B: an under-mattress sensor sheet plus cloud software, sold to hospitals (private and public) as "any bed becomes a step-down ICU" with a central monitoring cell for staff. Enterprise pricing is custom and not public [aggregator listing, https://us.fitgap.com/products/034460/dozee, date not shown]. Older reported device prices: Rs 11,999 purchase or Rs 3,990 per month rent [press, Digital Health News, https://www.digitalhealthnews.com/yashoda-super-speciality-hospital-integrates-dozee-s-rpm-ews-systems, date not shown]; home plans about US$25 to 50 per month [aggregator, fitgap]: all unverified for today.
- **Government/DFI-backed public programme:** MillionICU with British International Investment (BII): upgrade about 6,000 beds in about 140 public hospitals; BII investment US$2.5M from Sept 2022; later target about 11,000 beds by 2029 [BII, https://www.bii.co.uk/en/news-insight/news/dozee-partners-with-british-international-investment-to-transform-public-healthcare-in-india/ (2023-01) and https://www.bii.co.uk/en/our-impact/investment/turtle-shell-technologies-pvt-ltd-investment-01/]. Who pays in those hospitals (state, hospital, programme): not clear: unverified.
- **Scale (company/press):** 7,000+ beds in 378 hospitals as of June 2022 [IIMA case, https://cases.iima.ac.in/index.php/contactless-patient-monitoring-har-bed-dozee-bed.html]; a later press line: about 300 hospitals in the US and India, 17,000 beds [Entrepreneur India, https://india.entrepreneur.com/growth-strategies/healthtech-startup-dozee-eyes-expansion-in-the-us-india/481454, date not shown]. Numbers are inconsistent: unverified.
- **Funding:** Series A about US$6M (2021); Rs 71 crore round Jan 2022 led by Gokul Rajaram [press, https://india.entrepreneur.com/finance/dozee-raises-inr-71-crore/413637]; US$6M Series A2 Apr 2023 [https://yourstory.com/2023/04/dozee-raises-6-million-in-series-a2-funding-round]; a further about US$8M (Rs 71.5 crore, equity plus debt) reported for Mar 2025 and a US$10M convertible-debenture raise (Stockhausen) reported Aug 2025 [press/aggregator: https://inc42.com/?p=506770, https://entrackr.com/exclusive/exclusive-healthtech-startup-dozee-to-raise-10-mn-in-debt-9656670]. The two "Rs 71 crore" reports may be confused across years: unverified. Totals US$31 to 42M depending on tracker. No Series C found.
- **Revenue:** FY24 operating revenue Rs 5.2 crore (up 148% from Rs 2.1 crore) [press, Entrackr via search; date not shown]. FY25 not found. This is small relative to funding.

### 2.2 Product and usability
- Piezoelectric sheet under the mattress picks up micro-vibrations (ballistocardiography, BCG) from heartbeat, breathing, movement; a pod sends to the cloud; vitals and an early-warning score appear on a bedside/central dashboard and app [peer-reviewed/company, https://pubmed.ncbi.nlm.nih.gov/39328308 and https://www.researchgate.net/publication/363409576]. Doctors and caregivers can access data remotely via app [company, UK parliament written evidence, 2023-02, https://committees.parliament.uk/writtenevidence/117549/html/].
- Parameters: heart rate and respiratory rate cleared in US; CE (July 2025) claims BP, temperature, SpO2 and movement too (see 2.3).
- Alerts: trend-based early warning to ward staff; central monitoring cell. Nurse-facing alert wording and languages: not found.
- Connected-bed partnership with Midmark India [press, https://mobihealthnews.com/node/152182]. Patient sees nothing in the ward; home product exists.

### 2.3 AI and tech as publicly described
- **Sensing algorithms:** CNN-based heart-rate algorithm on BCG: 70,211 data points, 205 participants, ICU patients included, 5 independent studies; MAE under 3 bpm, detection rate over 80%, Bland-Altman bias 0.25 bpm, limits of agreement within 8.59 bpm; authors are Dozee employees, followed FDA Good Machine Learning Practice with a mutually exclusive test set [peer-reviewed, JMIR Cardio 2026;10:e71224, https://cardio.jmir.org/2026/1/e71224]. Earlier conference paper: MAE 1.72 bpm for HR versus ECG, about 789 hours (HR) and 112 hours (RR) of data [IEEE EMBC 2022, https://doi.org/10.1109/embc48229.2022.9871007]. Respiratory rate: retrospective analysis of 11 clinical studies, capnography reference in many [peer-reviewed, Scientific Reports, Jan 2026, https://www.nature.com/articles/s41598-025-33325-8]; MAE and total N not captured: unverified.
- **Early warning (EWS):** prospective single-centre cohort, tertiary hospital in India, 706 patients, 84,448 monitoring hours, 33 (5%) deteriorated; EWS sensitivity ranged 67% to 94% depending on the time window; no clinical intervention was driven by the EWS; authors warn about alarm fatigue with shorter intervals; HCPs spend about 10% of time on vitals checks [peer-reviewed, Frontiers in Medical Technology 2024, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11425790/]. Company press translates this as "predicts deterioration up to 16 hours in advance" [press, Business Standard 2024-10-25, https://business-standard.com/health/ai-powered-system-predicts-patient-deterioration-up-to-16-hrs-in-advance-124102500448_1.html]: the headline outruns the study. A related paper used logistic regression to predict events within 24 hours [from search summary; exact paper not identified: unverified].
- **Bed-exit/movement:** 94.5% movement and 88.5% bed-exit detection versus EarlySense 98% and 96.5%, company conference paper [https://unpaywall.org/10.1109%2FCOMSNETS56262.2023.10041343].
- **Regulatory:** US FDA 510(k), Dec 2022, covers contactless heart rate and respiration rate [company/press, https://businesswireindia.com/dozees-contactless-vital-signs-measurement-system-receives-us-fda-510k-clearance-82325.html, 2022-12-21]; K number not captured. CE under EU MDR Class IIb from TUV SUD, 2025-07-02, listing HR, RR, NIBP, temperature, SpO2, movement [company press release, https://www.tribuneindia.com/news/business/dozee-secures-ce-mark-cementing-its-global-presence-in-remote-patient-monitoring-rpm-and-early-warning-systems-ews-market]. The release does not show that contactless BP and SpO2 have the same evidence as HR/RR: inferred caution. CDSCO status: not found: unverified. ISO 13485 and ISO 27001 claimed [company, UK parliament evidence above].
- **Independent evidence:** Sattva July 2022 retrospective assessment (14 doctors, 60 nurses, 5 administrators, six public hospitals): up to 80% less nursing time on manual vitals checks; projections of about 144 lives saved per 100 beds [https://www.sattva.co.in/wp-content/uploads/2022/07/Sattva_Dozee_Impact-Assessment-Report_July-2022.pdf; secondary: https://www.healthcareitnews.com/news/asia/connected-beds-can-save-indias-public-hospitals-over-250m-year-study]. Sattva was commissioned in the MillionICU context, so treat as company-adjacent. A 2026 JCDR comparison versus a Philips monitor exists; results not read: unverified.
- Failure modes: signal noise and motion (a 2026 paper says it addresses limits of earlier BCG methods); two-person bed and false-alarm rates not found.

### 2.4 Backend, frontend, infra clues
- Sheet to pod to cloud processing; cloud-enabled central and remote monitoring [company/press, IndiaAI, https://indiaai.gov.in/article/how-dozee-harnesses-the-power-of-ai-for-continuous-patient-monitoring-and-early-warning-system]. ISO 27001 claimed. Pod likely buffers when offline: inferred, unverified. NITI notes India lacks a dedicated AI medical-device pathway and flags data privacy [https://frontiertech.niti.gov.in/story/a-slim-ai-mattress-sheet-that-detects-silent-health-risks-before-they-strike/]. No engineering blog, GitHub or API documentation found.

### 2.5 Human-in-the-loop design
- The AI computes vitals and a trend score; ward nurses and doctors respond; the product is explicit that it flags, staff decide. The Frontiers EWS study ran with no clinical intervention, so outcome effect is unproven. The central monitoring cell implies a human triage layer in the hospital; whether Dozee staff review alerts: not found.
- Rohini relevance: use "flag, do not decide"; calibrate sensitivity against alert fatigue (here, report noise).

### 2.6 Go-to-market and moats
- DFI-backed public-hospital rollout (BII), private chains (e.g. a Yashoda hospital integration), OEM bed partner (Midmark), CE for Europe, home product. Moats: BCG signal-processing IP and clinical datasets (11 studies, 5 studies), regulatory clearances, installed base [inferred].

### 2.7 Weaknesses and risks
- Small revenue versus funding (Rs 5.2 crore FY24); evidence base mostly company-authored; EWS sensitivity range is wide and outcome benefit unproven; per-bed hardware logistics; funding via debt in 2025 suggests capital pressure [inferred].

### 2.8 What Rohini could borrow, and must not copy
- Borrow: report accuracy by setting and publish ranges with caveats (including sensitivity bands); validate on a held-out dataset following Good Machine Learning Practice; independent impact assessment with named sample; alert-fatigue thinking; DFI/impact partners for public reach.
- Do not copy: "predicts X hours ahead" press framing; projected lives-saved arithmetic; unverified claims about secondary parameters; hardware-bundled lock-in.

---

## 3. AiSteth (Ai Health Highway India Pvt Ltd)

### 3.1 Business model, who pays, scale, funding
- **Model:** hardware plus app, B2B and government: smart stethoscope sold to clinics, hospitals and public programmes. Reported price Rs 24,999 one-time plus Rs 2,500 per year for app access [press, search summary of a feature, date not shown; an earlier summary said Rs 24,999 hardware only; https://yourstory.com/2025/05/aisteth-ai-stethoscope-heart-diagnosis-india (2025-05)]: unverified. No per-screening fee found.
- **Government use:** about 18 to 19 Maharashtra primary health centres under a Smart PHC initiative, 350+ doctors, 52,000+ patients screened (company claim) [https://yourstory.com/2025/05/aisteth-ai-stethoscope-heart-diagnosis-india]; NITI Frontier Tech story cites 53,000+ patients and 75 institutions in Karnataka and Maharashtra [https://frontiertech.niti.gov.in/story/ai-powered-stethoscope-revolutionizes-rural-healthcare-in-india, date not shown]; a 2026 report cites 140,000 screened across 20+ states (conflict) [https://www.openaccessgovernment.org/wp-content/uploads/2026/10/openaccessgovernment.org-Indias-first-AI-enabled-smart-stethoscope-for-cardio-respiratory-screening.pdf, 2026-10]; Nashik RBSK child heart screening, 70 stethoscopes [press, Free Press Journal, https://www.freepressjournal.in/pune/nashik-launches-ai-powered-heart-screening-campaign-for-early-detection-of-heart-disease-in-children, date not shown]. All company or programme claims; no independent count.
- **Users:** MBBS doctors, nurses and ASHA workers at PHCs, camps and door-to-door [company/press, yourstory link].
- **Funding:** US$1M pre-Series A led by Turbostart as part of about US$1.5M, with Rainmatter (Zerodha) and Chennai Angels [press, Entrackr, https://entrackr.com/2024/10/ai-health-highway-bags-1-mn-led-by-turbostart, 2024-10]. A CB Insights entry lists a Google for Startups Accelerator: AI First entry dated 2025-09-20 [aggregator, https://www.cbinsights.com/company/ai-health-highway]: **unverified; no Google case study found**. IISc incubatee (https://sid.iisc.ac.in/ai-health-highway-pvt-ltd). Founder: Satish Jeevannavar, ex-army physician [press]. Revenue: not found.

### 3.2 Product and usability
- Stethoscope records 30 to 60 seconds of heart and lung sound, streams by Bluetooth to a phone app, which shows waveforms, flags anomalies and makes an instant report; specialist-readable output similar to an ECG report [press, https://thebetterindia.com/299882/medtech-startup-launches-digital-ai-stethoscope-for-affordable-rural-healthcare-aisteth, date not shown; app listing https://apps.apple.com/in/app/aisteth/id1612015765].
- Workflow claim: a PHC doctor or nurse can filter out 10 to 20% of patients needing a cardiologist, who is reached by tele-consult for follow-up or second opinion [company founder claim via press, yourstory link]. Whether a human cardiologist reviews inside the product: not confirmed.
- Hardware per third-party FDA summary: dual-mode, Bluetooth Classic, 580 mAh battery, 20 Hz to 8 kHz response, denoising during playback [https://fda.innolitics.com/device/K252915, date not shown]. Languages: not found.

### 3.3 AI and tech as publicly described
- **Model:** AiSteth Murmur Analysis Platform (AsMAP) for murmur detection; architecture not published: unverified.
- **Validation (named):** observational cohort, 869 people aged 12 to 85, Sri Jayadeva Institute of Cardiovascular Sciences and Research, Bengaluru: 98.34% true-positive rate for murmur detection and 99.73% specificity against echo-confirmed diagnoses; 99.49% for normal heart sounds. This is described as an AiSteth internal/company manuscript; authors flag no external control group and no independent validation [https://www.openaccessgovernment.org/?p=215243, 2026]. Press quotes "93% accuracy" with no population given. These are far higher than independent AI-stethoscope studies (below): treat as unverified.
- **Independent context (different device):** European Heart Journal Digital Health 2026, 357 patients aged 50+ in primary care: sensitivity 92.3% versus 46.2% standard auscultation, specificity 86.9% versus 95.6%, 45 false positives versus 15 [https://www.escardio.org/news/press/press-releases/ai-stethoscope/; https://www.medicalnewstoday.com/articles/ai-enhanced-stethoscopes-help-spot-silent-heart-valve-disease, 2026-02]. JACC Advances 2025 (Sun Yat-sen): sensitivity 70.0%, specificity 73.7%, AUC 0.755 for left-sided VHD [https://www.jacc.org/doi/10.1016/j.jacadv.2025.101993]. Both show the sensitivity versus false-positive trade-off.
- **Regulatory:** US FDA 510(k) K252915, "AiSteth Platform (device plus Android and iOS apps)", product code DQD electronic stethoscope, 21 CFR 870.1875, Class II, SESE, decision 2026-05-22 (received 2025-09-12); intended for use in a clinician's physical assessment "for diagnostic decision support", pediatric and adult; functions are capture, store, boost, filter, share body sounds [https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID=K252915 and https://fda.innolitics.com/device/K252915 via search summary; my page fetch was blocked]. Important: the clearance as summarised is for an electronic stethoscope, **not** for autonomous AI murmur diagnosis; whether the AI murmur analysis is within the cleared claims was not visible: unverified. India: sources conflict on CDSCO status (a manufacturing licence, "Class A/B"): unverified.

### 3.4 Backend, frontend, infra clues
- Bluetooth Classic to Android and iOS app [FDA summary above]. Whether AI runs on the phone (offline) or the cloud: not found; rural PHC positioning suggests offline need [inferred]. IISc incubation and a Turbostart round suggest a small engineering team [inferred]. No engineering blog, GitHub or API docs found.

### 3.5 Human-in-the-loop design
- Device is positioned as screening and triage for non-specialists, with referral to a cardiologist by tele-consult [company]. The FDA indication frames output as decision support to a clinician. So AI flags, a clinician decides.
- Rohini relevance: the closest analogue to a "pre-specialist filter"; the clinician is explicit in the regulatory wording.

### 3.6 Go-to-market and moats
- Government programmes (Smart PHC, RBSK), low-cost hardware, accelerator and angel network (Turbostart, Rainmatter, IISc). Moat: FDA clearance as an electronic stethoscope, auscultation dataset from Indian clinics [inferred], field deployment.

### 3.7 Weaknesses and risks
- Headline accuracy from an internal manuscript with no independent replication; independent studies of other AI stethoscopes show lower specificity; counts conflict (53,000 versus 140,000); small funding; the cleared claim is narrower than the marketing [inferred]; competition from Eko and others (Eko seen in search results; not researched here).

### 3.8 What Rohini could borrow, and must not copy
- Borrow: low-skill front-line users plus referral up; plain output readable by a specialist; get a regulatory record that matches the true claim; field pilots in public programmes.
- Do not copy: quoting 98% or 99% from an internal manuscript; "accuracy" without population; conflicting scale numbers across channels.

---

## 4. Comparison table

| Dimension | Tricog Health | Dozee | AiSteth |
|---|---|---|---|
| What it is | Remote 12-lead ECG reading service | Contactless bed-sensor vitals and early warning | AI smart stethoscope plus app |
| Who pays | Hospitals pay-per-use; state governments | Hospitals; BII-backed public rollout; home | Clinics, PHCs, government camps |
| Price public? | No | Old device prices only; enterprise custom | Rs 24,999 hardware (reported) |
| Scale claim | 2,500 to 5,000 sites; 57.9 lakh ECGs in Maharashtra | 7,000+ to 17,000 beds | 52,000 to 140,000 screened |
| Funding (reported) | about US$23 to 32M | about US$31 to 42M | about US$1.5M |
| Peer-reviewed evidence | Kenya LVSD study (partner-run); core not published | HR, RR, EWS papers (company-authored) | None independent; internal manuscript |
| Regulatory | CE, CDSCO logos, ISO; no FDA found | FDA 510(k) HR/RR 2022; CE MDR IIb 2025 | FDA 510(k) electronic stethoscope 2026 |
| Human in loop | Cardiologist verifies every read | Nurse/doctor acts on alerts | Clinician plus tele-cardiologist referral |
| Patient-facing? | No | No (home product) | No |
| Main weakness | Core accuracy unpublished | Small revenue; EWS 67-94% | Unverified accuracy |

## 5. Five most transferable lessons for Rohini AI

1. **Put a human between AI and action, and say so in the product.** Tricog verifies every read; AiSteth is cleared as decision support. Rohini: "the doctor decides" plus the shareable doctor brief is the same pattern (borrow the pattern, not a claim of clinical review we do not have).
2. **Publish ranges and populations, never one headline number.** Dozee's EWS 67 to 94% and the independent stethoscope study (sensitivity up, specificity down) show honest reporting builds trust. Rohini: measure and publish extraction and conflict-finding accuracy before any claim.
3. **Match the regulatory record to the real claim.** AiSteth's clearance is an electronic stethoscope; marketing reads wider. Rohini: keep "preparation, not diagnosis" in product, copy and counsel-approved wording.
4. **Distribution comes through institutions with a workflow.** State STEMI programmes and PHC schemes gave all three scale. Rohini: clinic QR, share link and partner code are the equivalent; pilot with real clinics first.
5. **Design for weak connectivity and low-skill users.** Capture offline and upload later (Tricog), one-tap use by nurses and ASHAs (AiSteth), and alert-fatigue discipline (Dozee). Rohini: photo upload that survives poor networks, short report, no clutter.

## 6. Sources I could not open or confirm
- Page fetch was blocked for tricog.com, dozee.io, yourstory.com and accessdata.fda.gov (host not allowed in this session's network). All page content came from search summaries. Allow those hosts and re-run to verify.
- Not seen directly: the full FDA K252915 PDF and 510(k) summary (algorithm and indications beyond the summary); the Sattva PDF body; the full JMIR Cardio, Scientific Reports and Frontiers papers (only abstracts/summaries); the AiSteth manuscript; the Kenya JAMA Cardiology paper.
- Not found: any public Tricog, Dozee or AiSteth per-contract price; Tricog and AiSteth languages; engineering blogs, GitHub or API docs for any of the three; Google AI First case studies; independent evaluations of the Maharashtra and Karnataka programme claims; Dozee CDSCO status; Dozee FY25 and AiSteth revenue; Tricog's Nov 2025 round; whether Dozee staff review alerts; AiSteth cloud versus on-device AI. Tricog's Canadian patent CIPO 3104720 not read.
- Conflicts: Tricog totals (US$23 to 32.5M) and site counts; Dozee beds, hospitals and "Rs 71 crore" round dates; AiSteth patient counts (53,000 versus 140,000) and CDSCO class.

