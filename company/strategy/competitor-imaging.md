# Competitor deep-dive: Indian imaging and diagnostics AI (Qure.ai, Niramai, SigTuple, DeepTek)

Research date: 2026-11-24. Read with `company/playbooks/positioning.md` (Rohini AI = AI second-opinion PREPARATION for patients; not diagnostic; short and simple UX; doctor decides) and `company/strategy/research-landscape.md`.

## Method and labels (read first)

- Public information only. No logins, private systems or non-public material were accessed.
- **Page-level fetch was blocked** in this session (hosts such as qure.ai, niramai.com, pmc.ncbi.nlm.nih.gov, thelancet.com, radiologybusiness.com did not resolve). Everything below rests on **web-search result summaries**, so each figure is "as reported by the search summary". Open the primary source before any external use. Papers and FDA documents were NOT read in full.
- Labels: **[company]** = company's own claim or company-sponsored study; **[independent]** = third party with no stated company authorship or funding; **[press]** = media; **[aggregator]** = CB Insights, Inc42 profile, Lapaas, Dealroom etc.; **unverified** = could not confirm; **inferred** = my reasoning, not a source finding.
- Dates: the date shown in the URL or snippet; "date not shown" when none.
- The Qure.ai, Niramai, SigTuple and DeepTek companies are all B2B or institution-facing. None sells to patients directly, so none is a head-on competitor; they are pattern sources.

---

## 1. Qure.ai (Mumbai; chest X-ray and head CT AI)

### 1.1 Business model, who pays, scale, funding
- **Model:** B2B. Hospitals, imaging centres, teleradiology groups, governments, NGOs and pharma (pharma funds screening programmes). Directory sites call it SaaS plus API usage [aggregator, https://voice.lapaas.com/startup/qure-ai/business-model/, date not shown].
- **Pricing:** no public price list; G2 says none provided (https://www.g2.com/products/qure-ai-2022-07-05/pricing, 2022-07-05 in URL). An Inc42 article says pay-per-use at about "$1-$5 per scan depending on modality" [press, undated secondary report, https://inc42.com/startups/qure-ai-in-healthcare], so treat as rough and possibly stale.
- **Revenue:** FY24 Rs 141 crore, up 83% from Rs 77 crore [press, Entrackr, https://entrackr.com/2024/10/qure-ai-revenue-soars-83-to-rs-141-cr-in-fy24-slashes-losses, Oct 2024]. FY25 about Rs 175.5 crore (+24.5%), loss Rs 90 crore (up 87.5%), EBITDA margin -45.3%; **overseas about Rs 174 crore (over 99%), India revenue down 80% to Rs 1.3 crore** [press, Entrackr, https://entrackr.com/fintrackr/qureais-losses-widen-87-to-rs-90-cr-in-fy25-10589535, date not shown, FY25]. Inference: the business is effectively export-led; India is mostly programmes and grants.
- **Funding:** $65M Series D Sept 2024, Lightspeed and 360 ONE [press, https://www.entrepreneur.com/en-in/news-and-trends/lightspeed-and-360-one-asset-lead-usd-65-mn-series-d/480452]. Total about $122-129M, aggregators conflict (CB Insights lists $125.83M, https://www.cbinsights.com/company/qureai) [aggregator]. Gates Foundation grant for AI point-of-care ultrasound (HLTH, 2026-01-23, https://hlth.com/insights/news/qure-ai-secures-gates-foundation-grant-to-advance-ai-powered-point-of-care-ultrasound-2026-01-23).
- **Scale [company claims]:** "107 countries" in a 2026 release (via search summary of newkerala/qure.ai newsroom, https://qure.ai/newsroom); "40 million people across 100 countries" (Asianet Newsable, date not shown, https://newsable.asianetnews.com/amp/business/qureais-imaging-ai-impacts-40-million-people-across-100-countries-articleshow-3o2mr0x); AstraZeneca partnership reached 5 million AI chest X-rays for lung-cancer risk across 20+ countries (May 2025, https://www.canhealth.com/2025/05/07/ai-chest-x-rays-reach-5-million-people/). None independently audited.

### 1.2 Product and usability
- **Clinician sees:** qXR (chest X-ray: triage normal vs abnormal, heatmaps, lung nodules, TB), qER (head CT: bleed, fracture, midline shift, mass effect), qCT and Aira (clinical decision support). Output is visual (heatmap/overlay) plus free text pushed **back into the PACS for the reporting radiologist; can also send HL7 messages to the RIS** [vendor listing, https://www.medicalexpo.com/prod/qure-ai/product-301283-1105990.html, date not shown]. At University Hospitals of Leicester qXR runs inside the Magentus RIS to prioritise abnormal films (https://digitalhealth.net/?p=169797; https://qure.ai/news_press_coverages/chest-x-ray-ai-live-at-university-hospitals-of-leicester-nhs-trust) [company/press]. Integrations named with Sectra, GE, Philips PACS (RCR AI registry, https://www.rcr.ac.uk/our-services/artificial-intelligence-ai/ai-registry/qxr/) and Fujifilm REiLI platform (2023-01-31, https://www.qure.ai/news_press_coverages/qure-ai-validated-on-fujifilms-ai-enabled-platform-reili).
- **Patient sees:** nothing found. No patient-facing report or app located (searches for patient app, WhatsApp, patient report returned nothing: **unverified/absent**). The product is invisible to the patient.
- **Onboarding/languages:** integration-led, not self-serve (inferred from the PACS/RIS pattern). Language support not applicable (clinician UI); not found.
- **Edge cases:** mobile TB vans in Chennai use qXR; a portable X-ray tie-up with Mylab was reported [press, AuntMinnie, https://www.auntminnie.com/imaging-informatics/artificial-intelligence/article/15629136/ai-could-help-diagnose-tb-in-developing-countries, date not shown].

### 1.3 AI and tech as publicly described
- **Training data:** chest X-ray algorithm described as trained on 1.2 million X-rays (company page title) while the arXiv text in one search summary says 2.3 million; versions conflict, **unverified which** (https://arxiv.org/abs/1807.07455; https://qure.ai/evidence/can-artificial-intelligence-reliably-report-chest-x-rays-radiologist-validation-of-an-algorithm-trained-on-1-2-million-x-rays). Source hospitals used 22 X-ray machine models from 6 vendors (search summary of the same work).
- **Head CT, Lancet 2018** (Chilamkurthy et al., Qure.ai-funded [company], vol 392 pp 2388-96, https://arxiv.org/abs/1803.05854): trained on a large retrospective set; validated on Qure25k and **CQ500 (491 scans, 193,317 slices, from CARING, New Delhi; open dataset, CC licence)** [company dataset, https://www.v7labs.com/open-datasets/cq500]. Intracranial haemorrhage AUC 0.94 (0.92-0.97) on CQ500, 0.92 on Qure25k; at a high-sensitivity operating point sensitivity about 0.94-0.95 and specificity 0.71 [company study, meta-analysis restating, https://arxiv.org/pdf/2405.05658]. A 2023 re-evaluation of the same CQ500 set at a different operating point gave sensitivity 0.88, specificity 0.94, so **operating point matters**. Training set size (313,318 scans, from my memory) was NOT confirmed: **unverified**.
- **TB, India (Scientific Reports 2020, Kasturba Hospital):** microbiologically confirmed TB reference; sensitivity 71% (66-76), specificity 80% (77-83), AUC 0.81 (0.78-0.84) at the Youden threshold; authors called performance moderate (https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6959311/) [study authorship not confirmed as independent].
- **TB, Lima Peru (PLOS Global Public Health, 2024):** hospital triage cohort, culture reference, v4 sensitivity 0.91, specificity 0.32 (medRxiv preprint 0.95 / 0.36) [authorship not confirmed as independent] (https://doaj.org/article/ff493b7d60084111a08a3be5b40f1b18; https://medrxiv.org/content/10.1101/2023.05.17.23290110v2.full). Pattern: high sensitivity, low specificity, and results vary by setting, threshold and reference standard. A Vietnam independent evaluation AUC about 0.82 is cited by a Qure-affiliated paper (**second-hand, unverified**).
- **WHO:** 2021 TB screening guidance supports CAD in place of human readers for digital CXR, age 15+, frontal views only, with local calibration; qXR v2 was one of three products evaluated (https://tbksp.who.int/en/node/1318; https://tbksp.who.int/en/node/1408).
- **Regulatory:** FDA 510(k): first was qER (head CT); **26 FDA-cleared indications across 9 products** per company after the Feb 2026 qXR-Detect clearance (AuntMinnie, Feb 2026, https://www.auntminnie.com/clinical-news/digital-x-ray/news/15818411/qureai-secures-fda-clearance-for-chest-xray-cad-software); company says only chest X-ray CADe cleared with a **predetermined change control plan** (https://www.businesswire.com/news/home/20260226643266/en); **65+ CE-certified indications** [company, https://www.qure.ai/news-press-coverages/qure.ai-continues-its-pace%20of-us-growth-with-19th-fda-clearance]; **Aira clinical decision support Class IIb CE under EU MDR** (2026-09-17, https://fortune.com/press-releases/qure-ai-aira-clinical-decision-support-class-iib-ce-certification-2026-09-17/). **CDSCO status: not found, unverified.** Clearances cover specific detect/triage/quantify indications for clinician use, not autonomous diagnosis.
- **Independent critique:** NICE early value assessment HTE12 (AI chest X-ray for suspected lung cancer in primary care): evidence was mostly retrospective with methodological limits and unclear UK generalisability; manufacturers were involved in about half the studies; risks of false positives (unneeded CT) and misses need research; use only in research or via non-core funding (https://www.nice.org.uk/guidance/hte12; 2025 update). qXR is among products assessed; the precise recommendation for qXR was not confirmed in the snippet: **unverified**.

### 1.4 Backend, frontend, infra clues
- Engineering blog (2018) argues for **Kubernetes on-premise** because hospitals prefer on-prem; keep components on one host to avoid bandwidth bottlenecks (https://qure.ai/blog/what-we-learned-deploying-deep-learning-at-scale-for-radiology-images). The engineering blog also lists "edge deployments in hospitals" as a topic (https://engineering.qure.ai/about/).
- 2021 post with vRad on national-scale US deployment: DICOM/PACS integration, an "Inference Engine", study description and modality mapping, notes DICOM is messy; vRad PACS ingests millions of studies a year (https://qure.ai/blog/engineering-radiology-ai-for-national-scale-in-the-us).
- Job postings (aggregators, dates not shown): Python/Django, Redis, PostgreSQL, Docker, REST; Go "introduced into Qure's serverless platform on AWS" for APIs, event pipelines, hospital integrations (PACS/DICOM/HL7); AWS primary cloud; Kubernetes in DevOps roles; HL7 and FHIR in an AI product role (https://www.foundit.in/job/senior-software-engineer-go-qure-ai-bengaluru-bangalore-52552615; https://www.hirist.tech/j/qure-ai-senior-backend-engineer-pythondjango-1527754). PyTorch/Orthanc not found.
- **Inferred:** hybrid cloud plus on-prem/edge inference, DICOM in, annotated DICOM/HL7 out; model versioning needed because of change-control plans.
- Frontend for clinicians is the host PACS/RIS viewer plus Qure widgets (inferred). GitHub: no official repo confirmed; CQ500 dataset is public.

### 1.5 Go-to-market and moats
- Partnerships: AstraZeneca (since 2020 A.Catalyst; with PATH from 2022, https://www.path.org/media-center/path-partners-astrazeneca-and-qureai-increase-lung-cancer-detection-low-and-middle-income-countries/), NHS trusts (Leicester, Frimley, Greater Manchester, North East London), Government of Goa lung-cancer screening, Fujifilm/PACS vendors, channel partners (https://www.qure.ai/channel-partners). US via vRad and sales build-out (Fortune press release, 2026-07-10).
- Moats: regulatory count (FDA/CE), WHO-referenced TB evidence, breadth of publications, integrations, scale of real-world cases, and a pharma-funded screening channel. These are real but they are moats for radiology workflow, not for patient explanation.

### 1.6 Weaknesses and risks
- Loss-making (FY25 loss Rs 90 crore) and over 99% overseas revenue [press, Entrackr]; NICE-type evidence gaps; specificity weak in some TB settings; pricing opaque; payers decide reimbursement (US) and trusts decide budget (UK). Revenue concentrated in B2B institutional sales cycles.

### 1.7 What Rohini AI could ethically learn, and must not copy
- **Learn:** (a) publish validation with named populations and operating points, and say what a threshold trades off; (b) ship change-control discipline (versioned prompts/models, re-validation); (c) integrate where the user already is (PACS pattern, for us the share link and clinic inbox); (d) partner-funded access (free first report via partner code, mirroring the AstraZeneca-sponsored screening pattern); (e) set-up-specific calibration (WHO "calibrate per setting") applied to our Hindi/Indian lab format tests.
- **Must not copy:** triage/detect/"normal vs abnormal" outputs on images or labs, risk scores, heatmaps pointing at "abnormal" regions, any claim framed as sensitivity/specificity for disease, per-scan pricing tied to findings. Our boundary: explain and prepare questions; never classify the person as sick or well.

---

## 2. Niramai Health Analytix (Bengaluru; Thermalytix breast screening)

### 2.1 Business model, who pays, scale, funding
- **Model:** B2B and B2B2C: hospitals and diagnostic chains, corporate workplace camps, CSR/NGO and government programmes. Niramai says the product is "designed for public health budgets, CSR initiatives, and grants" (https://niramai.com/community-page/) [company]. Early outreach model began after low hospital walk-in uptake (MobiHealthNews Q&A, date not shown, https://www.mobihealthnews.com/news/qa-using-ai-expand-access-breast-cancer-screening).
- **Pricing:** one public figure: a 2022 "starter kit" for partners, unlimited monthly screenings for Rs 1,000 per day [company/press, 2022, via search summary of niramai.com blog; limited-period]. No current price: **unverified**.
- **Customers [company]:** Apollo Clinics, HCG, Medall, Rainbow, Medanta (2022 release); a blog claims 200+ hospitals (**unverified**); Bengaluru municipal (BBMP) free screening for underprivileged women (Deccan Herald, https://www.deccanherald.com/city/cancer-screening-for-underprivileged-745367.html, date not shown); Punjab state PPP (see 2.3); over 5,000 screenings in rural Telangana (Telangana Today, date not shown, https://telanganatoday.com/niramai-aims-to-disrupt-diagnostics-industry).
- **Funding:** $6M Series A Feb 2019 led by Dream Incubator, with BEENEXT, pi Ventures, Ankur Capital, Axilor, Binny Bansal (Business Standard, 2019-02-25, https://business-standard.com/article/companies/breast-cancer-startup-niramai-gets-6-mn-from-dream-incubator-binny-bansal-119022500409_1.html). No later round found. Totals conflict ($6M Inc42 vs $7M CB Insights; Preqin lists a 2021 Rs 43 crore round: **conflict**) [aggregator]. Revenue about Rs 10.1 crore FY25 vs Rs 9.8 crore FY24 [aggregator, Inc42, https://inc42.com/company/niramai-health-analytix/financials/]. Flat for years; inferred slow growth.

### 2.2 Product and usability
- **Operator sees:** a thermal camera about 3 feet from a clothed patient, 5 images, a quantitative report in about 15 minutes (company) or under 5 minutes (Inc42); radiation-free, touchless (https://niramai.com/?p=108; https://inc42.com/startups/how-niramai-is-helping-india-women-battle-deadly-breast-cancer-with-ai-driven-early-detection/) [company/press].
- **Patient sees:** a report with a risk result; positives are referred to mammography, ultrasound or MRI by a radiologist. Punjab programme used **patient navigators** and a digital referral pathway to the cancer registry (npj Digital Medicine 2025, DOI 10.1038/s41746-024-01368-2).
- **Technicians, not doctors, run it** in camps and primary health centres. Languages: not found.
- EMR/PACS: not applicable (thermal, not DICOM radiology); integration not found.

### 2.3 AI and tech as publicly described
- **Method:** converts thermal images to temperature maps, extracts blood-vessel structures, classifies using models trained on thermal images paired with mammography, ultrasound and histopathology reports (https://niramai.com/test/) [company]. No arXiv/engineering paper found.
- **BMJ Open 2021, 258 symptomatic women, prospective multicentre, non-inferiority design:** sensitivity 82.5% (95% CI 73.2-91.9), specificity 80.5% (75.0-86.1); diagnostic mammography sensitivity 92% in same cohort [company-affiliated authors; early algorithm version per Niramai's own page] (https://doaj.org/article/6c4abaa35c8f4f49b6f6198e8db74487).
- **470 women, two centres (PMC7605380):** sensitivity 91.02%, specificity 82.39%; symptomatic 89.85/69.04; asymptomatic 100/92.41. In 242 with both tests, Thermalytix sensitivity 91.23% vs mammography 85.96% but specificity 68.65% vs 94.05% (MDedge coverage, https://mdedge.com/breast-cancer-icymi/article/230648/breast-cancer/thermography-plus-software-shows-efficacy-breast; the asymptomatic subgroup had only 4 cancers) [company-affiliated; small cell counts].
- **Frontiers in AI 2022/23, 459 women, Max Hospital Delhi, blinded prospective:** sensitivity 95.24% (76.18-99.88; only 21 cancers), specificity 88.58% (85.23-91.41), mammography as reference; dense-breast subgroup n=168 specificity 81.65% (https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2022.1050803/pdf) [Niramai-funded, company]. Wide CI because of few positives.
- **Punjab real-world, npj Digital Medicine 2025:** 15,069 women, 183 locations, 18 months; 460 positive (3.1% recall); 268 had follow-up imaging; 27 confirmed cancers (0.18% detection) (https://api.crossref.org/works/10.1038%2FS41746-024-01368-2; abstract only read). Company claims 3x or more cancers than clinical breast exam. Authorship independence **unverified** (the Niramai page calls it independent). Only 268 of 460 recalled had follow-up recorded; loss to follow-up is a limit.
- **Regulatory:** US FDA 510(k) for **SMILE-100 System** (March 2022): "adjunctive diagnostic imaging for thermally significant indications in the breast region", used as adjunct to mammography, not standalone (https://yourstory.com/herstory/2022/03/niramai-received-us-fda-clearance-medical-device-smile-system). Niramai's own page says FDA covers SMILE-100 with a subset of Thermalytix features, not Thermalytix itself (https://niramai.com/faqs). CE for Thermalytix (company, date not shown). CDSCO "full clearance" per Niramai's site [company, unverified independently]. K-number not retrieved.
- **Critiques:** a 2013 systematic review found high false positives (median 31% screening) and no support for thermography indications; a 2025 review "Why Do Radiologists Disown Breast Thermography?" (https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12249184/); Health Technology Wales declined to progress to appraisal (https://healthtechnology.wales/?p=13565); FDA has warned against thermography as a mammography alternative (secondary mention only, FDA text not retrieved: **unverified**).

### 2.3b Backend, frontend, infra clues
- Little public. Hardware: a thermal camera (third-party model unknown). Software: image analysis pipeline plus report generation; reports delivered per screening instance (company). **Inferred:** captured images upload to a cloud service for scoring (reports are produced after capture), with an operator app. No DICOM/HL7/FHIR, GitHub, or job-board clue found: **unverified**. Punjab programme links to the state cancer registry (digital referral).

### 2.4 Go-to-market and moats
- Outreach-first distribution (corporate and rural camps), CSR funding, state PPPs (Punjab, BBMP), hospital chain tie-ups; FDA-cleared hardware (adjunct). Moat is a labelled thermal-image dataset and real-world programme data; weak because the underlying modality is contested.

### 2.5 Weaknesses and risks
- Evidence base mostly company-affiliated with small positive counts; thermography has a long record of radiologist scepticism; the FDA clearance covers a narrow adjunct claim and not Thermalytix itself; flat revenue; the Punjab result rests on partial follow-up; one funding round since 2019.

### 2.6 Learn / do not copy
- **Learn:** (a) **patient navigators and a referral pathway**: a result that goes nowhere is useless, so Rohini's value ends at "questions for the doctor + send brief"; (b) corporate and CSR/camp distribution for Indian health literacy tools; (c) report a recall rate and loss to follow-up honestly; (d) say plainly what regulatory clearance does and does not cover (SMILE-100 vs Thermalytix is a lesson in claim hygiene); (e) workplace programme with aggregate-only reporting to the employer.
- **Must not copy:** a risk/"positive-negative" screening verdict, sensitivity/specificity marketing for a disease, or any quantitative score a patient might read as a diagnosis. No promise to replace a clinical test.

---

## 3. SigTuple (Bengaluru; AI100, AS76, Shonit, Shrava)

### 3.1 Business model, who pays, scale, funding
- **Model:** B2B lab devices. Revenue described as hardware sales, recurring software subscriptions, cloud analytics and per-report fees [aggregator, https://www.ai-market-watch.com/company/sigtuple-technologies, date not shown]. The earlier Manthana cloud model was pay-per-use per report (2017 coverage via search summary). No public price: **unverified**.
- **Customers:** HealthCare Global (first hospital chain to equip hematopathology labs, BioSpectrum, https://www.biospectrumindia.com/article/pdf/21738); NITI Aayog Frontier Tech page names HCG, Manipal, SRL (https://frontiertech.niti.gov.in/story/ai-enabled-diagnostics-sigtuples-breakthrough-in-indian-pathology) [government-hosted but company-sourced]; 11 AI100 devices in a Ghaziabad public-health initiative with IOCL CSR, district administration and UP Health Dept [company LinkedIn post, https://linkedin.com/company/sigtuple]. Test volumes not found.
- **Funding:** about $5.8M seed (YourStory, 2017-02, https://yourstory.com/2017/02/sigtuple-healthcare); $19M Series B Accel and IDG (Inc42, https://inc42.com/buzz/sigtuple-raises-19-mn-in-series-b-funding-led-by-accel-and-idg-ventures/, date not shown); about Rs 33 crore (about $4M) led by SIDBI Venture Capital in 2024 (https://www.entrepreneur.com/en-in/news-and-trends/medtech-startup-sigtuple-raises-usd-4-mn-led-by-sidbi/478140). Totals $41-49M [aggregator, conflicting]. Revenue about Rs 9.5 crore+ FY25 (Inc42 cap-table page, flagged internally inconsistent), about Rs 10 crore FY23 (Lapaas) [aggregator, low confidence].

### 3.2 Product and usability
- **Lab technician/pathologist sees:** AI100 robotic slide scanner (blood, urine, semen) with Shonit (blood smear: WBC differential, RBC and platelet morphology, 30+ cell types) and Shrava (urine sediment) (https://www.biospectrumindia.com/news/91/23658/sigtuples-ai100-with-shonit-receives-us-fda-510k-clearance.html). AS76 launched Feb 2026: loads up to six smears, full scan, AI-assisted report for **expert review**, runs on-device on NVIDIA RTX; future upgrades planned for tissue, fluid, bone marrow, microbiology (https://aispectrumindia.com/news/9/670/sigtuple-launches-as76-edge-ai-digital-morphology-analyser-for-peripheral-blood-smear-review-powered-by-nvidia.html, 2026-02-24).
- **Patient sees:** nothing; the output is a lab report. LIS integration, languages, onboarding: not found.

### 3.3 AI and tech as publicly described
- **Early pilot 2018:** 100 normal smears with no analyser flags; authors said it showed promise and abnormal samples were the next step (https://pmc.ncbi.nlm.nih.gov/articles/PMC5786628) [authorship/affiliation not confirmed].
- **FDA K221309 (AI100 with Shonit), decision 2023-09-19, 502-day review:** cell-locating device for WBC differential and RBC/platelet morphology; predicate K200595 (CellaVision DC-1); method-comparison study vs manual microscopy, **882 samples (298 normal, 584 abnormal), 4 sites** (https://510k.innolitics.com/device/K221309; https://www.accessdata.fda.gov/cdrh_docs/reviews/K221309.pdf). Performance tables not read: **sensitivity/agreement figures unverified**. No peer-reviewed or arXiv deep-learning paper on Shonit found.
- **AS76:** CE-IVDR per company announcements (not independently verified); CDSCO status not found. A "cell locating device" predicate means the AI pre-classifies cells and a human confirms: **assistive, reviewed by a trained user** (inferred from the cleared device type).
- **Failure modes/critique:** none found publicly; the 2018 pilot excluded abnormal smears (limitation).

### 3.4 Backend, frontend, infra clues
- AI100: images "finally processed on the cloud" per older coverage; AS76: on-device edge with "zero cloud dependency" per 2026 coverage (conflicting; likely a deliberate shift) (https://www.digitalhealthnews.com/sigtuple-launches-as76-ai-digital-morphology-analyzer-for-labs). Original Manthana platform: ingest visual data from different devices, build a longitudinal memory, covering blood, urine, semen, fundus/OCT and chest X-ray (https://yourstory.com/2017/02/sigtuple-healthcare). An API-discovery directory lists SigTuple APIs (https://providers.apievangelist.com/providers/sigtuple/, date not shown, unverified). DICOM/HL7: not found. **Inferred:** hardware-first, data-localisation selling point for labs, CE-IVDR.

### 3.5 Go-to-market and moats
- Lab chains and public-health CSR rollouts; FDA 510(k) (rare for an Indian pathology AI); hardware lock-in (scanner plus software); NITI Aayog and ICMR-style visibility. Moat: regulatory clearance and a device installed base, not data network effects.

### 3.6 Weaknesses and risks
- Pivot from a multi-modality AI platform (Manthana) to hardware; a 502-day FDA review shows slow regulatory cycles; small revenue; opaque pricing; capital-intensive device sales; competition from CellaVision and Sysmex; funding in 2024 was small.

### 3.7 Learn / do not copy
- **Learn:** (a) **edge/on-device processing as a privacy promise** (relevant to our "delete your data" story; on-device OCR or redaction before upload is a pattern worth testing); (b) "AI-assisted, expert reviews" framing: human-in-the-loop as the cleared design; (c) pay-per-report as a fair meter; (d) pivoting focus from broad platform to one validated job.
- **Must not copy:** cell/finding classification and counts presented as results; any claim implying we replace a pathologist; device-style regulatory path (we avoid becoming a device).

---

## 4. DeepTek (Augmento; Pune)

### 4.1 Business model, who pays, scale, funding
- **Two revenue streams:** (1) software/platform licences and service contracts (Augmento Enterprise, Augmento X-Ray, Genki lung screening); (2) **human teleradiology reporting, pay per report** ("only pay for the reports made", https://www.deeptek.ai/teleradiology) [company]. IndiaAI lists B2B (https://indiaai.gov.in/startup/deeptek).
- **Pricing:** not public: unverified.
- **Scale [company claims, conflicting]:** 3,000 scans reported daily and 140+ experts (https://deeptek.ai/agentic-AI); 100,000+ multimodality scans a month on Augmento Enterprise; adopted by **Synapxe in Singapore** (https://www.deeptek.ai/augmento-xray; ITN, Feb 2024); "1,800+ hospitals and imaging centres across 21+ states" (company blog, https://deeptek.ai/blog/the-role-of-ai-in-modern-teleradiology-outsourcing); 300-400 teleradiology customers (Analytics India Magazine, date not shown, https://analyticsindiamag.com/deep-tech/how-this-pune-based-ai-startup-is-revolutionising-radiology-workflow); 150+ hospitals in India, Japan, APAC (2022 report). Numbers conflict by 5x or more: treat as unverified.
- **Funding:** about $10M led by Tata Capital Healthcare Fund II, with Pentathlon and GHV, March 2021 (https://inc42.com/buzz/tata-capital-healthcare-fund-ii-marks-its-first-investment-in-healthcare-with-10-mn-infusion-in-healthtech-deeptek); PitchBook about $11.5M total [aggregator]; earlier NTT Data seed per YourStory (https://yourstory.com/2020/02/healthcare-startup-deeptek-1m-revenue-radiology-image-analysis; the NTT Data link is from a snippet, **unverified**). First-year revenue over $1M (YourStory, 2020-02) [company]. No later round found. **IndiaAI-NCG CATCH Grant 2026** (National Scale Data Curation Platform category), Augmento to be deployed at Tata Memorial (vendor press release, 2026-03-28, https://www.lokmattimes.com/business/deeptekai-wins-indiaai-ncg-catch-grant-2026-augmento-to-be-deployed-at-tata-memorial-hospital) [press release, not independently confirmed]. Name note: "Augmento Labs" not found; Augmento is the platform, DeepTek the company.

### 4.2 Product and usability
- **Radiologist sees:** web-based, cloud PACS and workflow viewer (CT, MR, PET-CT), AI-segregated chest X-ray worklist with structured report drafts; every teleradiology report passes expert validation, turnaround about 30 minutes (https://www.deeptek.ai/teleradiology) [company]. Gateway app sends DICOM from modalities/PACS to the cloud; works with HIS/RIS/PACS; reports by email or SMS (https://platform.softwareone.com/product/deeptek-gateway/PCP-9457-1518) [vendor listing].
- **Patient sees:** reports by email or SMS via the hosting centre; an Augmento mobile app exists on a reseller listing (https://platform.softwareone.com/product/deeptek-augmento-mobile-app/PCP-4722-3817); patient UX not described: **unverified**.
- Integration deal: DeepTek + deepc (Germany) combined AI operating environment, Apr 2026 (https://www.itnonline.com/content/deeptek-deepc-partner-integrated-radiology-ai).

### 4.3 AI and tech as publicly described
- **Augmento regulatory (K222781, 2023-03-10):** FDA treats Augmento as a **web-based PACS and radiology workflow management** product, regulation 21 CFR 892.2050; the summary did not detail a standalone diagnostic performance study (https://www.accessdata.fda.gov/cdrh_docs/pdf22/K222781.pdf; https://510k.innolitics.com/device/K222781). So "FDA-cleared Augmento" does **not** mean its AI is cleared for diagnosis. **CXR Analyzer** 510(k) clearance Oct 2023 is on the company's own page only (https://deeptek.ai/regulatory); K-number not retrieved: **unverified**. CE MDR Class IIb for chest X-ray AI and a WHO TB mention appear in a directory listing only: **unverified** (https://www.g2.com/sellers/deeptek).
- **Published validation:** Diagnostics (MDPI) 2023, "Validation of a Deep Learning Model for Detecting Chest Pathologies from Digital Chest Radiographs": **4,476 de-identified radiographs from two tertiary hospitals**, MRMC reader study; aided readers AUROC 87.9% and sensitivity 85.1% vs unaided 84.2% and 74.5%; **reading time down 21%** (https://www.mdpi.com/2075-4418/13/3/557/html) [DeepTek-affiliated, company]. Standalone specificity not seen. Training data: its own teleradiology flow (300-400 customers, AIM). Failure modes not stated publicly.

### 4.4 Backend, frontend, infra clues
- Cloud-based AI PACS ("cloud-based" in the Diagnostics paper); DICOM-compliant sources (FDA summary); Gateway edge forwarder; VPN or HL7/FHIR tunnels per third-party summary (https://www.sourceforge.net/software/product/Augmento) [vendor aggregator, unverified]; reseller listings on SoftwareOne marketplace suggest enterprise procurement channel. Cloud vendor, data residency and job-post stack: not found.
- **Inferred:** a hub-and-spoke architecture, where the centre-hosted radiologist pool and cloud viewer are the core and AI is a worklist/triage layer on top.

### 4.5 Go-to-market and moats
- **Teleradiology as the data and cash engine**: the service reads the images that train and validate the AI, and the radiologist network is the distribution. Government/institution wins (Singapore Synapxe, IndiaAI grant, Tata Memorial). Partnership with deepc for European reach. Moat: the combined service plus platform, and a radiologist workforce; FDA clearance of the PACS (limited meaning).

### 4.6 Weaknesses and risks
- Teleradiology is a low-margin, labour-heavy business that carries the AI story; inconsistent public scale claims; AI clearance claims easy to over-read; funding last seen 2021; much evidence is company-authored.

### 4.7 Learn / do not copy
- **Learn:** (a) **human-in-the-loop on every output** as an explicit selling point, and reading-time reduction as a measurable benefit (a patient-prep analogue: "time the doctor saves at the visit", to be measured, not claimed now); (b) a service wrapper (our free first report via partner code); (c) a gateway/forwarder pattern so the share link needs no login on the doctor side; (d) multi-site government pilots as credibility.
- **Must not copy:** AI-first reads that auto-segregate "abnormal"; teleradiology-style paid reporting by remote doctors under our brand (would raise NMC and device questions); per-report medical read pricing.

---

## 5. Cross-company comparison

| Dimension | Qure.ai | Niramai | SigTuple | DeepTek |
|---|---|---|---|---|
| Modality | Chest X-ray, head CT, CDS | Breast thermal imaging | Blood/urine/semen microscopy | Chest X-ray, CT/MR PACS, teleradiology |
| Payer | Hospitals, governments, pharma/NGO | Hospitals, corporates, CSR, state PPP | Labs, hospital chains, CSR | Hospitals, imaging centres, governments |
| Model | SaaS/API, pay-per-use (reported $1-5/scan, undated) | Per camp/starter kit Rs 1,000/day (2022) | Device plus subscription plus per-report (aggregator) | Platform licence plus per-report human reads |
| Last funding | $65M Series D, Sept 2024 | $6M Series A, Feb 2019 | about $4M, 2024 | about $10M, Mar 2021 |
| Revenue | Rs 175.5 cr FY25; over 99% overseas | about Rs 10 cr FY25 [agg] | about Rs 9.5 cr+ FY25 [agg] | not found |
| Patient sees | Nothing found | A report with a risk result | Nothing | Report via email/SMS |
| Integration | PACS/RIS/HL7, edge/on-prem + AWS | Thermal camera plus cloud (inferred) | AI100 cloud; AS76 on-device | Cloud PACS, Gateway, HL7/FHIR (summary) |
| Strongest evidence | WHO-referenced TB, Lancet 2018 head CT (AUC 0.94, company) | Punjab 15,069 women (npj Digit Med 2025) | FDA K221309 882 samples, 4 sites | MRMC 4,476 CXRs (company) |
| Regulatory | FDA 26 indications, CE 65+, Aira IIb; CDSCO unverified | FDA 510(k) SMILE-100 adjunct; CE; CDSCO per company | FDA K221309; CE-IVDR AS76 | FDA K222781 PACS; CXR Analyzer per company |
| Independent critique found | NICE EVA: limited, false-positive risks | Thermography sceptic reviews | None found | None found |
| Key risk | Losses, export dependence | Contested modality, flat growth | Slow reg, hardware capex | Teleradiology margin, unclear claims |

## 6. Five most transferable lessons for a patient-side second-opinion preparation product

1. **Stay on the "assistive, human decides" side of the regulatory line.** Every cleared product here is clinician-facing and narrow (detect/triage/measure for a trained reader), and even then evidence critiques (NICE, thermography reviews) bite. Rohini's lane of explain, flag gaps, and suggest questions avoids device status; do not drift to risk scores or normal/abnormal.
2. **Publish measured performance with population and operating point, and be honest about trade-offs.** Qure's own numbers swing by setting (TB specificity 0.32 to 0.80) and by threshold; claims without population look weak. Before any claim, measure Rohini on Indian records (extraction accuracy, conflict-finding) and report ranges.
3. **A result that goes nowhere has no value: build the hand-off.** Niramai's navigators and referral pathway, Qure's return-to-PACS output, and DeepTek's Gateway show that distribution is the product. Our Doctor Share Link, clinic QR and brief are the equivalent; invest in that, and measure whether doctors open and find them useful.
4. **Distribute through sponsors and programmes, not only retail.** Pharma (AstraZeneca-Qure), CSR and state programmes (Niramai, SigTuple), employer camps. The partner free-first-report model matches this; keep aggregate-only reporting and no per-patient fees or commission.
5. **Process sensitive data close to the user, and say so.** SigTuple's AS76 moved to on-device inference with a "data stays in the lab" pitch; Qure uses on-prem/edge for hospitals. A patient-side tool can borrow the principle (minimise what leaves the phone, redact before upload, delete on request, clear region-of-processing statement) without claiming a regulated posture.

(Also noted: do not tie growth to one hard-to-prove modality or customer type, as Niramai's flat revenue and Qure's 99% overseas share show.)

## 7. Sources I could not open or verify

- **No page was fetched** (fetch blocked in this session): qure.ai, niramai.com, deeptek.ai, pmc.ncbi.nlm.nih.gov, thelancet.com, radiologybusiness.com, accessdata.fda.gov. All facts rest on search summaries.
- **Not read in full:** Qure.ai Lancet 2018 paper (preprint cited via summaries); Scientific Reports 2020 and PLOS GPH 2024 TB papers; NICE HTE12 documents; BMJ Open 2021, Frontiers 2022/23, PMC7605380 and npj Digital Medicine 2025 Niramai papers; FDA K221309 and K222781 PDFs; Diagnostics 2023 DeepTek paper.
- **Not found:** any CDSCO status for Qure.ai products, SigTuple AS76, DeepTek; FDA K-number for Niramai SMILE-100 and DeepTek CXR Analyzer; SigTuple Shonit sensitivity/agreement tables; any patient-facing product of any of the four; per-scan/per-report prices (all four) beyond undated or 2022 snippets; DeepTek revenue and cloud provider; Niramai backend details; official GitHub for Qure.ai (only CQ500 dataset page).
- **Conflicts:** Qure training size (1.2M vs 2.3M CXR); Qure total funding ($122-129M); DeepTek customer counts (150 to 1,800); SigTuple cloud vs edge; Niramai total funding and FDA scope; AS76 launch date; SigTuple and Niramai revenue (aggregators only).
- **Not independent:** nearly all performance data is company-authored or company-funded; only NICE (Qure) and general thermography reviews (Niramai) are third-party critiques found; none found for SigTuple or DeepTek.
