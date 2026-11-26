# Health-tech and health-AI landscape: where Rohini AI fits

Research date: 2026-11-24. Read with `company/playbooks/positioning.md` (Rohini AI = AI second-opinion PREPARATION for patients; never an AI doctor).

## How to read the sources and labels

- Method: web search result summaries, plus a few snippets. Individual pages were NOT opened in full (no page-level fetch). Every figure below is therefore "as reported by the search result", and the date given is the publication date shown in the URL or snippet. Where no date was visible, it says "date not shown".
- Labels: **[company]** = company's own claim; **[press]** = reported by media; **[aggregator]** = CB Insights, Sacra, Dealroom, Inc42 Datalabs, Multiples etc. (often inconsistent); **unverified** = could not confirm.
- Before any of this goes into a deck or outreach, open the primary source. Several numbers conflict between sources (flagged inline).

## 1. Landscape by category

### 1A. Ambient scribes and clinical documentation (doctor-side)

- **What they do:** listen to the consultation and write the clinical note; increasingly add coding/billing and order suggestions. **Who pays:** health systems and clinics (per-clinician subscription). 
- **Abridge:** $250M Series D Feb 2025 at $2.75B post-money [press: Fortune, 2025-02-17, https://fortune.com/2025/02/17/exclusive-abridge-raises-250-million-series-d-led-by-elad-gil-and-ivp/]; $300M Series E June 2025 at $5.3B, a16z-led, "more than 150 health systems" [press: Fierce Healthcare, https://www.fiercehealthcare.com/ai-and-machine-learning/ambient-ai-startup-abridge-scores-300m-series-e-backed-a16z-and-khosla; Becker's, https://www.beckershospitalreview.com/healthcare-information-technology/innovation/abridge-closes-300m-in-series-e-funding-hits-5-3b-valuation/, June 2025]. Revenue figures conflict: $117M (Multiples.vc, June 2025) vs $50M for 2024 (CB Insights) [aggregators]. A further $316M extension in April 2026 appears in one source only (Sacra, https://sacra.com/c/abridge/): **unverified**.
- **Nuance DAX / Microsoft Dragon Copilot:** "more than 100,000 clinicians" use Dragon Copilot [company claim via HIT Consultant, HIMSS 2026, 2026-03-05, https://hitconsultant.net/2026/03/05/microsoft-dragon-copilot-himss-2026-agentic-clinical-ai-nurses-radiologists/]. One market-share estimate (DAX 33%, Abridge 30%, Ambience 13%) has unknown date and method: **unverified**.
- **Epic built-in AI Charting:** Epic announced a native AI scribe (Aug 2025, https://www.digitalhealth.net/2025/08/epic-announces-the-launch-of-native-ai-charting-tool/) and it went live around Feb 2026 (STAT, 2026-02-04, https://www.statnews.com/2026/02/04/epic-ai-charting-ambient-scribe-abridge-microsoft/; Fierce Healthcare, https://www.fiercehealthcare.com/ai-and-machine-learning/epic-rolls-out-ai-charting-and-more-built-automation-clinicians-and). Epic holds roughly 42% of the US hospital market [press, date not shown]. Adoption of Epic's own tool: not found.
- **Heidi Health:** $65M Series B Oct 2025 at $465M valuation (MobiHealthNews, https://www.mobihealthnews.com/news/heidi-health-garnered-340m-reaches-900m-valuation); the same URL slug and Fierce Healthcare (https://www.fiercehealthcare.com/ai-and-machine-learning/heidi-lands-340m-build-ai-care-partner-clinicians) mention a $340M raise at about $900M: date not confirmed, **unverified**.
- **Nabla:** $70M Series C June 2025, HV Capital-led (STAT, 2025-06-17, https://www.statnews.com/2025/06/17/nabla-raises-70-million-ambient-market-heats-up/). **Suki:** a $70M raise is mentioned in the same STAT piece; date and details **unverified**.
- **Category size:** PitchBook says AI-scribe companies raised over $4.8B since 2019 and $1.6B in 2025 [aggregator, Q4 2025 note, https://files.pitchbook.com/website/files/pdf/Q4_2025_PitchBook_Analyst_Note_Healthtech_AI_Scribes_20233.pdf].
- **India:** Eka Care's EkaScribe (more than 1,000 private-practice doctors [company claim via Analytics India Mag / MediaBrief, dates not shown, https://analyticsindiamag.com/ai-news/nha-selects-ekacare-for-ai-voice-scribe-in-public-health-facilities]); the National Health Authority selected Eka Care as technology partner for a public-facility voice scribe (Outlook Business PR Wire, date not shown). Reported support for 15+ Indian languages is a vendor claim.
- **Weak spots:** crowded; the incumbent EHR (Epic) and Microsoft are now bundling the product; value is in the doctor's note, not the patient's understanding. They read the visit, not the messy external records a patient carries in. They are not patient-facing.

### 1B. AI triage and symptom checkers (patient-side, pre-care)

- **Doctronic:** $20M Series A Sept 2025 (Built In, 2025-09-16, https://builtin.com/articles/doctronic-raises-20m-series-a-20250916); $40M Series B Mar 2026, "total $65M" (HLTH, 2026-03-24, https://hlth.com/insights/news/ai-doctor-startup-doctronic-garners-40m-2026-03-24). Totals vary across sources (Sacra about $25M before the B; Dealroom a $50-100M range). Positions as an "AI doctor": the opposite of Rohini's "not a doctor" stance.
- **Ada Health:** $241.89M total over 12 rounds, last sizeable round Feb 2022 [aggregator, CB Insights, https://www.cbinsights.com/company/ada-digital-health/financials]. **Infermedica:** $43.95M total [aggregator, CB Insights, https://www.cbinsights.com/company/infermedica/financials]; sells triage/intake engines to payers and providers (that B2B focus is from my background knowledge, **unverified** in this research). **K Health:** a $50M round of unclear year; no 2025 round found: **unverified**.
- **Babylon (history):** collapsed 2023. A fixed per-patient NHS payment against per-visit doctor pay was cited as a core flaw; UK business sold to eMed Sept 2023 (Sifted, https://sifted.eu/articles/the-rise-and-fall-of-babylon; HLTH, 2023-08-11, https://hlth.com/insights/articles/babylon-on-the-brink-of-bankruptcy-following-deal-collapse-2023-08-11; The Week, https://theweek.com/health/babylon-health-the-failed-ai-wonder-app-that-dazzled-politicians). Lesson: AI-doctor claims plus risk bearing contracts are fragile.
- **Who pays:** payers/providers (B2B) or the consumer. **Weak spots:** they start from symptoms, not from the person's existing documents; accuracy and liability exposure; most are not built for Indian records or Hindi.

### 1C. General-purpose AI now reading patient records (the biggest new threat)

- **ChatGPT Health:** launched 2026-01-07; users can upload labs, visit summaries and clinical history, connect Apple Health and wellness apps; US record linking via b.well; not available in the EEA, Switzerland, UK at launch; OpenAI says it is not for diagnosis or treatment (OpenAI, https://openai.com/index/introducing-chatgpt-health/; Fierce Healthcare, https://fiercehealthcare.com/ai-and-machine-learning/openai-launches-chatgpt-health-connect-data-health-apps-medical-records; The Register critique, 2026-01-08, https://www.theregister.com/2026/01/08/chatgpt_health_access_medical_records/). India availability: not found, **unverified**.
- **Claude for Healthcare:** launched 2026-01-11; US Pro/Max users can connect health records via HealthEx (50,000+ systems claimed), plus Apple Health and Health Connect in beta (Fortune, 2026-01-11, https://fortune.com/2026/01/11/anthropic-unveils-claude-for-healthcare-and-expands-life-science-features-partners-with-healthex-to-let-users-connect-medical-records/; Anthropic, https://www.anthropic.com/news/healthcare-life-sciences). (The authoring tool of this repo is from the same vendor: disclose when relevant.)
- **Doctor-facing AI:** OpenEvidence raised $250M at $12B, Jan 2026, more than $700M total (Business Wire, 2026-01-21, https://www.businesswire.com/news/home/20260121029132/en; Rock Health, https://rockhealth.com/rock-weekly/ai-moves-pretty-fast/). Hippocratic AI: $126M Series C at $3.5B, Nov 2025 (Business Wire, 2025-11-03, https://www.businesswire.com/news/home/20251103432446/en/). Both are clinician/provider-side, not patient preparation.
- **Weak spots of general chatbots:** one answer from one model, no structured cross-record conflict list, no doctor hand-off, US-record-system plumbing (HealthEx, b.well) irrelevant to Indian paper and WhatsApp PDFs; privacy and accuracy warnings (KFF Health News, https://kffhealthnews.org/news/article/electronic-medical-records-patients-ai-chatbots-diagnosis-privacy-accuracy/; NPR, 2025-09-11, https://www.npr.org/sections/shots-health-news/2025/09/11/nx-s1-5537067/ai-medicine-privacy-test-results). These are gaps today, not permanent ones.

### 1D. Patient-facing AI second-opinion and record-explainer startups (direct competitors)

- Found in one search (small, mostly early; **no traction numbers found, all unverified**): **ClearDiagnosis** (AI plus a state-licensed physician review, PDF output; positioned against $2,000-8,000 traditional opinions, per press release, https://www.wboc.com/online_features/press_releases/cleardiagnosis-launches-ai-powered-medical-second-opinions-reviewed-by-licensed-physicians/article_0af9735e-e00c-5a56-bb37-23e0b56b75ee.html, date not shown); **SecondLook Health** and **My Doctor Friend** (iOS apps, App Store listings); **Curewise** (agents over records, tests, trial options; AJMC, https://www.ajmc.com/view/patients-with-cancer-are-building-ai-tools-to-provide-second-opinions-and-treatment-options). None found for India or Hindi in this search; a deeper India-specific scan was not done.

### 1E. Human second-opinion services

- **Teladoc Medical Experts (ex-Best Doctors):** acquired by Teladoc 2017 for $440M (MobiHealthNews, https://www.mobihealthnews.com/news/teladoc-acquires-virtual-medical-expert-consultation-platform-best-doctors); employer- or insurer-sponsored, free to eligible members, not the treating doctor (Teladoc, https://teladochealth.com/MedicalExperts).
- **Cleveland Clinic Virtual Second Opinions / MyConsult:** pricing in sources is inconsistent (older $565; $4,500 for non-US residents quoted by one source; current US price not confirmed): https://my.clevelandclinic.org/online-services/virtual-second-opinions. Cleveland Clinic's own analysis claims savings of over $8,700 per patient [company claim, 2024-03-26, https://newsroom.clevelandclinic.org/2024/03/26/new-analysis-by-the-clinic-by-cleveland-clinic-finds-virtual-second-opinions-save-over-8700-per-patient]. Discovery Health (South Africa) offers it as a member benefit (https://www.discovery.co.za/medical-aid/online-second-opinion).
- **2nd.MD:** reportedly acquired by Accolade (indirect source only; I did not confirm date or terms): **unverified**. **Amwell** expert opinion: nothing found: **unverified**. **Medcase:** not researched: **unverified**.
- **Who pays:** employers and insurers (B2B2C), or high out-of-pocket fees. **Weak spots:** slow and costly for individuals, needs the patient to assemble records, and the expert's value depends on the quality of what arrives. That "arrives messy" step is exactly what preparation tools address.

### 1F. Patient record summarisation and pre-visit intake (provider-side)

- **Notable Health:** nothing found in this research: **unverified**. **Innovaccer:** $275M Series F Jan 2025, trackers cite about $3.45B valuation (BusinessWire, https://www.businesswire.com/news/home/20250109241872/en/Innovaccer-Secures-275M-in-Series-F-to-Scale-its-Healthcare-Intelligence-Cloud; valuation is an aggregator figure). Enterprise data/"healthcare intelligence" platform sold to US health systems.
- **Weak spots (general):** these work on the provider's own structured data (EHR, claims). A patient's scanned outside reports, handwritten prescriptions and WhatsApp photos are the edge case they are not designed around (my inference; not evidenced by a source).

### 1G. India: consumer platforms, care delivery and clinic software

| Player | What was found | Source |
|---|---|---|
| **Practo** | FY25: reported "operating EBITDA of Rs 15 crore on revenue of Rs 234 crore"; Business Standard separately reported net loss narrowed to Rs 17 crore (FY24 data) and revenue up 22%. Sources conflict on revenue direction. IPO-bound; US pilots, UAE launch May 2025. Teleconsultation reportedly no longer a topline contributor. Practo Ray (clinic software, says ABDM-compliant), Insta (hospital HMS). | YourStory, https://yourstory.com/2025/08/practo-turns-profitable-fy25-expand-global-footprint (Aug 2025); Business Standard, https://business-standard.com/health/health-tech-platform-practo-narrows-losses-to-rs-17-crore-revenue-up-22-125010901144_1.html (2025-01-09); Entrackr, https://entrackr.com/exclusive/exclusive-practo-eyes-global-markets-after-6-profitable-quarters-pilots-underway-in-us-9624045; https://www.practo.com/ray |
| **Eka Care** | PHR app (ABHA, member-wise record storage), EMR, EkaScribe. $15M Series A 2022; about $19.5M total; about $3M annual revenue [press, YourStory Nov 2025]. | https://yourstory.com/2025/11/healthtech-startup-eka-care-ai-standardise-medical-records-doctor-patient ; https://www.mobihealthnews.com/news/asia/indian-connected-healthcare-platform-eka-care-scores-15m-series-funding ; https://apps.apple.com/app/id1561621558 |
| **Qure.ai** | AI radiology; $65M Series D Sept 2024 (Lightspeed, 360 ONE); "90+ countries, 3,000+ sites" [company claim]. No newer round found. Radiology-side, B2B, not patient preparation. | https://yourstory.com/2024/09/funding-global-healthcare-ai-startup-qureai-65-m-seriesd-round ; https://radiologybusiness.com/topics/artificial-intelligence/radiology-vendor-qureai-completes-65m-series-d-funding-round |
| **Tata 1mg** | About $200.4M total funding [aggregator]; revenue about Rs 1,900-1,968 crore (conflicting sources, year unclear). Pharmacy/diagnostics marketplace. | https://inc42.com/lists/top-30-healthtech-startups-in-india-2026-by-funding/ |
| **Apollo 24/7** | Inside Apollo HealthCo; Q1 FY26 revenue Rs 2,472 crore (HealthCo as a whole, not 24/7 alone); standalone listing targeted by Mar-quarter FY27. | YourStory, https://yourstory.com/2025/08/apollos-digital-retail-health-units-post-strong-q1 (Aug 2025) |
| **Pristyn Care** | About $181M funding [aggregator]; revenue figures conflict (Rs 225-230 crore FY23 vs Rs 600 crore 2024); IPO talk, unconfirmed. Surgical care provider. | Inc42 list above |
| **HealthifyMe** | Funding about $150M [aggregator]; latest round dated Oct or Nov 2024 depending on source ($20M or $45M); FY23 revenue about Rs 229 crore. Consumer nutrition/coaching. | https://multiples.vc/private-comps/healthifyme ; https://www.briter.co/companies/healthifyme |
| **Even Healthcare** | Managed-care hospitals in Bengaluru; $20M Jan 2026; $50M Series B Khosla-led reported (date conflicts, Oct 2026 likely); first hospital break-even under 6 months [company claim]. | https://www.businesstoday.in/latest/corporate/story/even-healthcare-secures-20-million-funding-hits-break-even-in-six-months-509595-2026-01-06 ; https://yourstory.com/2026/10/even-healthcare-raises-50m-in-series-b-round-led-by-khosla-ventures |
| **Ayu Health** | Hospital network; $33.3M total per an undated profile: unverified. | https://www.cbinsights.com/company/ayu-health |
| **Wysa** | Mental health; about $40M total; Feb 2026 grant round; 2024 revenue $4.68M [aggregator]. | https://www.cbinsights.com/company/touchkin/financials |
| **Mfine, DocsApp, Lybrate, Docon, Sugar.fit** | Still listed as operating in 2026 guides, except for Docon and Sugar.fit where nothing was found. No shutdown reports found. Deloitte and others describe post-Covid decline in teleconsultation volume. | https://www2.deloitte.com/in/en/pages/life-sciences-and-healthcare/articles/is-the-telemedicine-boom-over.html |
| **DocPulse, Clinicea, Insta** | Clinic/hospital management; DocPulse claims 400+ implementations [company]. Practo Ray is the typical small-clinic choice (my inference from search summary). Clinicea Capterra 4.9 on 13 reviews (tiny sample). | https://docpulse.com ; https://www.capterra.in/directory/20029/medical-practice-management/software?page=7 |
| **Sector** | Healthtech funding in India: about $700M over 54 deals in 2025 vs 78 deals in 2024 (Inc42); another source says $447M vs $707M (Venture Intelligence). Methodologies differ. | https://inc42.com/buzz/why-vcs-are-rethinking-their-healthtech-bets/ ; https://letsdatascience.com/news/india-healthtech-funding-plunges-to-five-year-low-e00e71d2 |
| **ABDM** | 93.95 crore ABHA numbers and 105 crore linked health records (July 2026, government figures via press); 52 crore records as of 2 Apr 2025. Scan and Share is QR-based OPD registration. Any "ABDM-enabled PHR app" can show records. | https://www.thestatesman.com/india/indias-digital-health-mission-crosses-93-95-crore-abha-registrations-health-ministry-1503615212.html ; https://www.mohfw.gov.in/press-info/7908 |

Caution: "records linked" counts include entries that are not necessarily rich or readable documents; this is my inference, not a source finding.

- **Who pays in India:** mostly out-of-pocket consumers (pharmacy, diagnostics, consults), employers (corporate wellness), and hospital chains (software). Few pay for "understanding" alone.
- **Weak spots:** consumer teleconsultation revenue has weakened; the PHR apps store records but (from what was found) do not reconcile conflicts across them; scribes serve the doctor in the room.

## 2. Insurers, TPAs and pre-authorisation (India)

- IRDAI rules reportedly require cashless pre-authorisation decisions within 1 hour and final discharge authorisation within 3 hours (PolicyBazaar summary, https://www.policybazaar.com/health-insurance/general-info/news/no-more-waiting-irdai-mandates-cashless-claim-within-hour, date not shown; verify against the IRDAI circular). TPAs handle roughly 72% of cashless claims (Moneylife, https://www.moneylife.in/article/cashless-health-insurance-in-india-hospital-desk%2Dprocess-and-preauthorisation-steps/81725.html, date not shown). The National Health Claims Exchange (NHCX) is meant to digitise hospital-insurer-TPA exchange, with an NHA document noting that many TPAs rely on manual processes (https://nathealthindia.org/wp-content/uploads/2025/06/National-Health-Claims-Exchange_Latest.pdf, 2025-06).
- No source was found on AI in pre-authorisation in India: **unverified**. This is a research gap, not evidence of absence.

## 3. Whitespace: jobs-to-be-done not well served

Basis: the competitor map above plus my inference. "Not served" means I did not find a product doing it in this research; it is not proof that none exists.

| Job | Who has it today | Gap |
|---|---|---|
| Patient arrives with messy outside records (photos, scans, WhatsApp PDFs, mixed language) and the doctor has 5 minutes | Epic/US systems pull structured records (HealthEx, b.well in US); Indian PHR apps (Eka, ABHA apps) store them | Reading, reconciling and flagging conflicts across unstructured Indian documents is not an evident product (not found; **needs a deeper India check**) |
| Pre-visit preparation (what to ask, what is missing) | Intake tools (Notable, Infermedica) capture symptoms/forms | Preparation based on the patient's own records, not a symptom form |
| Referral letters and case summaries | Scribes write the visit note; no patient-initiated structured brief found | A patient-originated, doctor-readable brief that needs no login (Rohini's share link) |
| Second-opinion handoff | Human services (Teladoc, Cleveland Clinic) require assembled records and are priced or sponsored for it | Cheaper preparation step before any paid second opinion; also useful to those services as better-prepared intake |
| Follow-up adherence | Scribes and chatbots (e.g., Hippocratic AI agents) in the US | Not Rohini's lead; positioning says reminders are secondary. Treat as an adjacency, not a thesis |
| Lab/diagnostic centre tie-ups | Tata 1mg, Healthians (FY25 Rs 263 crore revenue, near breakeven, Entrackr, https://entrackr.com/fintrackr/healthians-posts-rs-263-cr-revenue-in-fy25-nears-breakeven-10806865) deliver reports | Reports delivered as PDFs with ranges; no cross-lab trend/conflict view found (unverified) |
| Insurer/TPA pre-authorisation documents | NHCX digitises exchange | Document completeness and clinical-summary quality for pre-auth: not found whether anyone serves it; high regulatory and sales burden |
| Corporate health | Teladoc-style employer second-opinion benefits | Employer-paid preparation for Indian employees and families: untested |

## 4. Who could copy Rohini's approach, how fast, and what protects it

Honest assessment (judgment, based on the evidence above; none of this is measured):

- **Fastest copiers (weeks to a few months for a basic version):** OpenAI (ChatGPT Health) and Anthropic (Claude for Healthcare) already ingest uploaded records and could add Hindi, a "questions for your doctor" mode, or an India launch; a document-reading plus Q&A feature is not technically hard. ChatGPT Health has an India availability gap I could not confirm.
- **Medium (3-12 months):** Eka Care (already holds Indian record parsing, ABHA, doctors, a scribe) is the most credible Indian copier; Practo (large doctor and patient base, IPO-bound, pilots abroad) and Apollo 24/7 could add it as a feature. Small direct startups (ClearDiagnosis-style) could localise.
- **Slower:** Epic, Abridge, Microsoft are doctor-side and enterprise-sold; a patient-originated brief is not their buying center.
- **A head start (replicable):** the report pipeline, 51-perspective setup (which counsel may block anyway), Hindi/Hinglish prompts. A strong team can replicate prompts and pipeline.
- **Possible moats (unproven; need evidence before being claimed):**
  1. A corpus of real Indian reports and prescriptions with measured extraction and conflict-finding accuracy (not yet measured per positioning.md).
  2. Doctor-side network effects: clinics receiving briefs via QR and share links, so patients are already inside a workflow. Currently built, not proven.
  3. Trust and compliance posture (no commission, DPDP-aligned handling, delete-your-data) in a market where "AI doctor" brands carry liability, as Babylon showed.
  4. Neutrality: not owned by a hospital chain, lab or insurer.
- **Not a moat:** "nobody else does this". Big labs plus Eka/Practo each have a plausible path to it.

## 5. Top 10 findings

1. Doctor-side ambient scribes are the funded, crowded category (Abridge $5.3B, PitchBook over $4.8B raised since 2019) and Epic now bundles its own scribe. Rohini should not enter it.
2. OpenAI (2026-01-07) and Anthropic (2026-01-11) both launched consumer record-reading features, so "AI explains your records" alone is not defensible.
3. Both launches rely on US record plumbing (b.well, HealthEx). I found nothing equivalent for messy Indian paper and WhatsApp documents (needs follow-up).
4. Human second-opinion services (Teladoc, Cleveland Clinic) are sold mainly through employers and insurers; individual prices are high ($4,500 non-US quote, unverified-current).
5. Babylon's collapse is a warning for "AI doctor plus risk" models; Doctronic is moving the other way ($40M Series B, Mar 2026). Rohini's "preparation, not diagnosis" stance is the safer lane but also the less hyped one.
6. India's ABDM has 93.95 crore ABHA numbers and 105 crore linked records (July 2026, government figures), so record plumbing is arriving; the unmet part is making those records understandable and reconciled (my inference).
7. Eka Care is the closest Indian structural rival (PHR, EMR, scribe, NHA partnership), but small by revenue (about $3M, press) and funding (about $19.5M).
8. Practo is profitable on an EBITDA basis (company claim) with IPO plans; consumer teleconsultation is no longer a revenue driver, so it may look for adjacent patient tools.
9. Indian healthtech funding fell in 2025 (about $700M, 54 deals vs 78; other source $447M vs $707M); revenue proof matters more than narrative.
10. No evidence found of an Indian patient-facing, Hindi, multi-perspective second-opinion prep product, but the search was shallow and this is not proof of absence.

## 6. Top 5 whitespace opportunities (ranked by fit)

1. **Patient-originated structured brief for doctors (Doctor Share Link / send to clinic):** no-login hand-off of reconciled outside records; fits the clinic's 5-minute problem. Need real clinic pilots to prove value.
2. **Messy-Indian-record reading and conflict detection:** a measured accuracy benchmark would be the main differentiator against general chatbots.
3. **Pre-second-opinion preparation sold to second-opinion and hospital-referral channels:** better intake for Teladoc-style services, hospital international-patient desks or cancer/surgery referrals; start as a free first report via partner code.
4. **Corporate and family health benefit for India:** employer-paid preparation (not diagnosis); untested demand, needs a pilot.
5. **Insurer/TPA pre-authorisation document assembly:** a real pain point (government concern, NHCX) but heavy regulation and a long sales cycle; treat as later and exploratory.

(Follow-up adherence was considered but ranked lower: it is outside the positioning lead and well-served by other categories.)

## 7. Sources I could not open or confirm

- No individual pages were fetched; everything above rests on search summaries. All figures need primary-source checking before external use.
- Not found or not verified: Notable Health; K Health (round year); Amwell expert opinion; 2nd.MD terms; Medcase; Docon; Sugar.fit; Mfine/DocsApp/Lybrate current status beyond mention in lists; Counsel Health; Epic AI Charting adoption share; ChatGPT Health availability in India; AI in Indian TPA pre-authorisation; Heidi's $340M round date; Suki's $70M round date; Abridge's April 2026 extension; Ayu Health current funding; Pristyn Care IPO status; Eka Care and Qure.ai FY25 revenue and any 2025-26 rounds.
- Conflicting figures noted inline: Abridge revenue; Practo revenue direction and net-loss vs EBITDA basis; Doctronic total funding; Heidi rounds; Pristyn and HealthifyMe revenue; Even Healthcare round dates; Nabla total funding; India healthtech funding totals.
- Pages returned in search that I did not verify (aggregators and vendor pages): CB Insights, Sacra, Dealroom, Multiples, Clay, Techjockey, Capterra, vendor sites.
