# Buyer research: what Indian providers struggle with and pay for

Researched 2026-11-24 for Rohini AI. Read with `company/playbooks/positioning.md` (positioning rules override anything here) and `docs/strategy/product-direction.md`.

## How to read the evidence in this file

- **Method limit (important).** Every fact below comes from web-search result summaries only. The session blocked direct page fetches (WebFetch could not resolve medicaldialogues.in, healthray.com, eka.care, yourstory.com, business-standard.com, bajajgeneralinsurance.com), so no source page was opened and read in full. Treat each claim as "reported by a search summary of that URL", not as verified by reading the page.
- **Dates.** Search summaries rarely showed publication dates. Where a date is known (from the URL, the document title or the text) it is given. Otherwise it says "date not shown", and the retrieval date is 2026-11-24.
- **Strength labels.** strong = peer-reviewed or official source, or several independent sources agree. weak = single small study, vendor page, or sources conflict. anecdotal = one vendor claim, sting, opinion or blog.
- **"unverified"** marks anything we could not confirm. Most India-specific business numbers (no-show cost, referral leakage, willingness to pay) are unverified.
- Prices are list prices from vendor or aggregator pages, before 18% GST unless stated, and may be stale.

---

## 1. Pain: time, records, no-shows, follow-up, referrals

### 1.1 Consultation length
- Indian OPD studies show very short consults, roughly 2 to 10 minutes, with waits far longer. No national average exists (search summary said so). Strength: weak to strong for "short"; unverified for any single national average.
  - Tertiary hospital, Kolkata (2023): mean consult about 6.5 min versus mean wait about 99 min. Source: https://doaj.org/article/eddf9f61ef654d8ea8c61cea48214dd9 (Indian Journal of Community Medicine, Apr 2024 listing; exact paper unconfirmed).
  - Government super-specialty clinics: about 2 min per patient in gastro, neuro and oncology; surgical about 10 min. Source: https://search.bvsalud.org/gim/resource/en/sea-201648 (date not shown).
  - Radiation oncology OPD: about 9.5 min consult; 84% of time in OPD spent waiting. Source: https://www.ijcmph.com/index.php/ijcmph/article/download/16572/9846/86585 (date not shown).
  - Tamil Nadu tertiary OPD time-motion study: https://imsear.searo.who.int/handle/123456789/228018 (date not shown; figures not seen).
  - Uttar Pradesh CAG audit (2019): rising load per doctor cut consult time per patient. Source: https://cag.gov.in/uploads/download_audit_report/2019/Chapter_2_Out_patient_Services_of_Report_No_2_of_2019_Hospital_Management_in_Uttar_Pradesh_Government_of_Uttar_Pradesh.pdf
  - Media summary "about 2 minutes globally, 1.9 to 3 minutes in an Indian study": https://medicaldialogues.in/doctors-in-india-see-patients-for-just-two-minutes-study (date not shown). Strength: anecdotal (news summary).
- Caveat: these are mostly government or tertiary settings. Private solo and small-clinic consults are not covered by these results. Unverified for our buyers.

### 1.2 Time lost to disorganised records
- No source found that measures consult time lost to scattered patient records. Unverified. We should not claim a number.
- Qualitative support only: it is common for patients to come for review without old prescriptions or investigations; WhatsApp now lets families send photos on the spot (opinion piece). Source: https://ijme.in/articles/whatsapp-doc/?galley=html (Indian Journal of Medical Ethics, 2017 per listing). Strength: anecdotal.
- Delhi-NCR survey: nearly 8 in 10 patients go to Google or social media after a visit; sample and method not confirmed. Source: https://theprint.in/health/whatsapp-cures-easy-access-indias-hypochondriacs-make-self-medication-deadly-2nd-wave-issue/674226 (date not shown). Strength: anecdotal.
- Eka Care frames its pitch as standardising India's chaotic medical records with AI. Source: https://yourstory.com/2025/11/healthtech-startup-eka-care-ai-standardise-medical-records-doctor-patient (Nov 2025 per URL). A competitor is selling the same pain, which is a signal that the pain is real, not proof of payment.
- Practice: ask 10 to 20 doctors to time the first 3 minutes of a consult with and without records. That is our own cheapest evidence.

### 1.3 Documentation burden
- HealthPlix (EMR) claims 14,000+ doctors and about 5 min saved per consult. Source: https://www.sarvam.ai/stories/healthplix (date not shown). Strength: anecdotal (company claim).
- Paper records still dominate in a semi-urban central India qualitative study (2025); no usage percentage. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC12459205/ . Strength: weak.
- Stated willingness: 93% of 105 postgraduate doctors in a rural Ujjain private hospital wanted an EMR (https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12087044/); 83% of 1,413 survey respondents (2019 data) willing to use digital platforms to access records (snowball sample; link in the same search, https://bmcmedinformdecismak.biomedcentral.com/track/pdf/10.1186/s12911-020-01190-2). Strength: weak (willingness, not payment).
- National EMR adoption percentage for solo or small clinics: not found. Unverified.

### 1.4 No-show rates and cost
- No rigorous independent India study found. Strength: anecdotal.
  - Vendor and blog claims range from about 15% to 32%; "20 to 30%" is the common band. A "2026 industry analysis" claiming a 32% median for private hospitals was not traced to a primary source. Sources: https://www.falconebiz.com/blogs/cutting-patient-no-shows-with-smarter-scheduling.html , https://medhive.in/blog/appointment-scheduling-no-shows (dates not shown).
  - A Pune imaging centre case study claims about 20 to 21% no-show and about Rs 85 lakh lost in 6 months. Source: https://hashnode-hub.vercel.app/posts/68b539ced15bdf5b3ba6e81f (vendor blog, date not shown). Unverified.
  - A "14-clinic chain Mumbai and Pune" voice-agent case study: https://fawksai-new-landing-page.pages.dev/case-studies/ai-voice-agent-healthcare-appointment-reminder-no-show-reduction (vendor marketing). Unverified.
- Non-India benchmarks: US VA clinics mean 18.8% and about US$196 per no-show (2008 data). Source: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4714455/ . International primary care benchmark 5 to 10%. Evidence that reminders work is mixed (vendors claim 38 to 40% reduction; one US study found no difference).
- Implication: no-show reduction is a plausible but unproven ROI claim. Positioning says no ROI claim until measured. Keep it secondary.

### 1.5 Follow-up and repeat-visit drop-off
- Only local clinical studies exist, no national figure. Strength: weak.
  - Sickle cell, tribal western India: one quarter of 404 patients lost to follow-up. Source: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6958453/
  - HIV pre-ART, Karnataka: 41% of 715 lost within a year. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC7053785 (as attributed by the search summary; not confirmed).
  - Hypertension, Punjab: top reasons for not returning were "not feeling sick" (24.8%) and distance (22.3%). Mumbai hypertension project: 51% followed up over 14 months. Sources: https://pmc.ncbi.nlm.nih.gov/articles/PMC8678807 , https://pmc.ncbi.nlm.nih.gov/articles/PMC10793189 (attribution by search summary, not confirmed).
- Private-clinic revisit rate: not found. Unverified.

### 1.5b Referral leakage
- No India-specific leakage percentage found. Unverified.
- Non-India: a US patent background claims leakage of 55 to 65% for large hospitals, with no stated source. Do not cite. Source: https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11600381 . Strength: anecdotal.
- Private tertiary hospitals reportedly get 15 to 25% of inpatient volume from PSU or corporate channels and 30 to 60% of enquiries via portals or call centres. Source: Alvarez and Marsal report https://www.alvarezandmarsal.com/sites/default/files/am_healthcareperformanceimprovement_indianhospitals_final.pdf (date not shown; summary only). Strength: weak.
- Public-sector referral audit in Bhopal found back-referral rarely recorded (Indian Journal of Community Medicine, Apr 2024): https://doaj.org/article/b93e98f93e1f480a843740e330f820bb . Strength: weak, public sector.

---

## 2. What providers already pay for (price points)

All prices are list prices; verify before quoting.

### 2.1 Clinic software
| Product | Reported price | Source and date | Strength |
|---|---|---|---|
| Practo Ray | Rs 999 to 1,999 per month (FitGap); from Rs 1,499 (TechJockey); about US$15 per user per month (Capterra); Rs 1,000 to 6,000 per doctor per month (a competitor's claim); G2 says vendor gave no price; SaaSWorthy data last updated 06/08/2020 | https://us.fitgap.com/products/ray-by-practo , https://www.techjockey.com/detail/practo-ray , https://www.capterra.com/p/167778/Ray/ , https://www.g2.com/products/ray-by-practo/pricing (dates not shown) | weak, conflicting |
| Practo Tab add-on | Rs 17,000 one-time plus Rs 750 per month | FitGap link above | anecdotal |
| Eka Care (official page) | Eka Doc Plus from Rs 19,999 per year; Doc Pro from Rs 24,999 per year (cached discounts Rs 16,999 / 18,749); Eka Clinic Pro (multi-doctor) Rs 1,25,000 reduced to Rs 1,00,000 per year for 5 doctors and 15 staff; yearly billing only; all plus 18% GST | https://eka.care/practice-management/plan-pricing , https://product.eka.care/practice-management/plan-pricing (date not shown) | weak to strong (vendor's own page, seen via summary) |
| Eka Care older tiers | Rs 4,999 / 9,999 / 16,999 / 37,999 per year (Plus, Pro, Pro + Pharmacy, Pro + iPad) | https://www.eka.care/eka-for-doctors/emr-ehr-medical-software/cardiologists | weak (older) |
| EkaScribe (AI scribe) | US$20 to 25 per month (YourStory, Nov 2025); Rs 19,999 per user per year (SoftwareSuggest) | https://yourstory.com/2025/11/healthtech-startup-eka-care-ai-standardise-medical-records-doctor-patient , https://www.softwaresuggest.com/ekascribe | weak |
| Other AI scribes | Heidi-type tools US$39 to 119 per clinician per month (generic roundup, not India); Indian startups Rs 1,199 to 2,499 per doctor per month; commentary estimates Rs 600 to 1,500 per doctor per month needed to break even | https://dev.to/mr_manushukla/ambient-ai-medical-scribes-in-india-the-2026-build-vs-buy-and-dpdp-guide-42m6 , https://ecorpit.com/ambient-ai-medical-scribes-india-build-vs-buy-dpdp-2026/ (2026 per titles) | anecdotal |
| e-Sushrut@Clinic (government, C-DAC/NHA) | Rs 499 per month for up to 5 users, Rs 50 per extra user, first 3 months free (as reported) | https://www.business-standard.com/industry/news/nha-cdac-esushrut-clinic-hmis-small-healthcare-providers-125081500689_1.html (Aug 2025 per URL), https://www.devdiscourse.com/article/politics/3942440-affordable-revolution-esushrutclinic-transforms-small-healthcare-facilities | weak to strong (official launch, price via press) |
| HealthRay | pricing page exists ("No. 1 for Transparency") but contents not seen | https://healthray.com/pricing/ | unverified |
| HIS for 50-bed hospital | SaaS Rs 5 to 8 lakh in year one, Rs 4 to 7 lakh per year after (vendor blog); other vendor guides Rs 2 to 12 lakh per year; Rs 54,000 per year per care centre for one plan | https://codingclave.com/guides/hospital-management-software-cost-india-2026 , https://onecity.co.in/blog/hospital-management-software-cost-india/ | anecdotal (vendor blogs) |

Takeaway: the solo-doctor software floor is about Rs 6,000 per year (government) to Rs 12,000 to 25,000 per year (commercial). Anything we charge a solo GP on top of an EMR must be clearly cheaper or clearly different. Rohini is not an EMR, so it is an add-on budget, not a replacement.

### 2.2 Messaging tools
- WhatsApp Business Platform bills per delivered template message since 1 July 2025. India rates reported for 1 Oct 2026: marketing about Rs 0.8631, utility Rs 0.115 (one source) or Rs 0.145 (others); plus BSP fees and 18% GST. Meta's own rate table was not seen. Sources: https://myoperator.com/blog/whatsapp-business-api-pricing-india-2026 , https://developers.facebook.com/docs/whatsapp/pricing , https://m.aisensy.com/blog/whatsapp-pricing-update-october-2026/ . Strength: weak (conflicting).
- Implication: reminders are cheap to send, so nobody will pay much for reminders alone. This supports the positioning rule that reminders are not the lead.

### 2.3 Lab tie-up money (what is NOT a legitimate model)
- Informal doctor commissions from labs have been alleged at 25 to 50% (2014 Delhi sting; Bangalore pathologist's 25%, IJME 2003). Sources: https://www.occrp.org/en/daily/2554-india-after-undercover-sting-health-minister-calls-for-graft-crack-down , https://ijme.in/articles/problems-with-private-pathology-practice/?galley=print . Strength: anecdotal (old and unaudited).
- 2026 Rajya Sabha allegation (MP Raghav Chadha): commissions inflate bills 15 to 20%, worse in tier-2/3 cities. Source: https://theprint.in/politics/bjp-mp-raghav-chadha-flags-doctors-cut-money-nexus-with-labs-in-rs-seeks-crackdown-on-referrals/3007233/ (2026 per search summary, dates inconsistent). Strength: anecdotal (political claim).
- Implication: do not model any revenue on lab or pharmacy referral fees. Lab chains as customers should pay for software or reports delivery, not for sending patients.
- Lab-chain digital reports: Thyrocare and Redcliffe apps already provide digital reports and family tracking. Sources: https://apps.apple.com/in/app/thryocare/id1117762349 , https://apps.apple.com/us/app/-/id1602990503 . No B2B or white-label pricing found. Unverified.

---

## 3. Willingness-to-pay signals

| Offer | Signal found | Evidence strength |
|---|---|---|
| Pre-visit intake / structured brief | No India price found. Competitor Eka Care sells records standardisation; HealthPlix sells time saved. No direct purchase evidence for patient-initiated briefs. | anecdotal |
| AI summaries / scribe | EkaScribe sells at about Rs 1,700 to 2,100 per month equivalent (US$20-25) or Rs 19,999 per year; Indian startups Rs 1,199 to 2,499 per doctor per month. Proves doctors are being asked to pay for documentation AI; adoption numbers not found. | weak |
| Second-opinion programmes | Consumer second opinions priced Rs 500 to 5,000 (SecondMedic FAQ; undated); Rs 199 per query (old article, 2010s); Tata 1mg with Navya offers cancer second opinions (no price shown); Navya claims 100,000+ people from 75 countries (vendor claim). Sources: https://www.secondmedic.com/app/ask/is-it-expensive-to-get-a-second-opinion-on-cancer-diagnosis-in-india-and-is-it-worth-it , https://1mg.com/cancer-care/Get-Second-Opinion , https://openthemagazine.com/health/the-second-opinion-market . Note: our product prepares for a second opinion, it does not deliver one. | weak |
| International patients / medical tourism | HFS Research (via search summary): about 650,000 international patients in 2024, up from about 180,000 in 2020; medical tourism is 7 to 12% of revenue at major corporate hospitals; process fragmented across hospitals, facilitators and agents. Source: https://www.hfsresearch.com/research/indian-hospitals-orchestrate/ . KPMG report on medical and wellness tourism (July 2025): https://assets.kpmg.com/content/dam/kpmgsites/in/pdf/2025/07/heal-in-india-catalysing-medical-and-wellness-tourism-for-a-healthier-global-future.pdf . A marketing playbook suggests agent commission of about 15% of bill (vendor opinion, cut off, unverified): https://upgrowth.in/wp-content/uploads/2026/08/upgrowth-healthcare-playbook-international-patient-acquisition.pdf . Hospitals pay for international patient desks and facilitators; a records-summarising tool fits the "case review before travel" step. No tool pricing found. | weak |
| TPAs / insurers (claims, pre-auth) | Insurers must decide cashless pre-auth within one hour of receiving documents (Mint, 26 May 2026, via Bajaj Insurance PDF), with a call for standard document checklists: https://www.bajajgeneralinsurance.com/download-documents/news/may-2026/26.05.26_Mint-Online.pdf . IRDAI: settle within 30 days of last required document (Ditto explainer, regulation text not checked): https://joinditto.in/articles/health-insurance/tpa-vs-in-house-claim-settlement-process-in-health-insurance/ . Bariatric pre-auth delays of weeks (Outlook Money): https://www.outlookmoney.com/personal-finance/insurance-delays-keep-bariatric-patients-waiting-despite-coverage-rule . IIMA TPA survey (2005, old): https://www.iima.ac.in/publication/third-party-administrators-and-health-insurance-india-perception-providers-and . No quantified turnaround study or budget found. Our product is not a claims tool; selling here would be a different product. | weak |
| Corporate employee health programmes | Platforms list Rs 145 to 500 per employee per month (Onsurity membership from Rs 145; Mantra from Rs 500); SME total benefit spend Rs 150 to 300 per employee per month (broker, includes insurance); group insurance Rs 100 to 1,300 per employee per month. Sources: https://www.onsurity.com/group-health-insurance-cost , https://mantra.care/india/ , https://www.apollo247.com/corporate-partnerships (all vendor marketing, dated early 2026 per summary). No second-opinion-specific price found. | weak |
| Pharma patient support | UCPMP 2024 (notified March 2024) bans gifts, hospitality, travel and cash to doctors and families; samples limited. It is unclear whether the code is legally binding or voluntary (sources conflict). Nothing found on patient support programmes specifically. Sources: https://nishithdesai.com/research-and-articles/hotline/regulatory-hotline/code-for-pharmaceutical-marketing-practices-refurbished-no-room-for-non-compliance-14952 , https://theprint.in/health/no-conferences-in-foreign-locales-no-gifts-or-hospitality-govts-new-marketing-code-for-drugmakers/1998909 . **Recommendation: do not pursue pharma money until counsel clears it; it touches prescribing influence and doctor trust.** | anecdotal / unverified |

---

## 4. Revenue models: legal and doctor-safe

- NMC Registered Medical Practitioner (Professional Conduct) Regulations, 2023 took effect 2 Aug 2023 (as reported). They bar solicitation, commissions and fee splitting, using online forums or agents to procure patients; suspension up to 3 months reported. The regulation text itself was NOT read. Source: https://medicaldialogues.in/health-news/nmc/attn-doctors-using-online-forums-agents-to-procure-patients-can-lead-to-3-months-suspension-115744 . Another report says the NMC bars gifts, commissions or incentives for referring to specialists or labs, with 1 to 3 month suspensions: https://theprint.in/politics/bjp-mp-raghav-chadha-flags-doctors-cut-money-nexus-with-labs-in-rs-seeks-crackdown-on-referrals/3007233/ . Strength: weak to strong (consistent across two outlets, primary text unread). **Counsel must read the gazette text.**
- Safe pattern (consistent with the repo's stated policy): flat subscription charged to the clinic for software, regardless of how many patients we send or they refer. This matches how Practo Ray, Eka Care and e-Sushrut are priced (per doctor, per clinic or per user per month/year; see 2.1). No competitor found that charges the doctor per patient referred; not exhaustively checked.
- Risky patterns to avoid: percentage of consult fee, paid referrals, lead selling, per-booking fees charged to doctors, lab or pharmacy kickbacks, ranking doctors for payment without clear disclosure. The "listed in doctors near you" perk in `positioning.md` item 7 should be reviewed by counsel because paid ranking can look like solicitation or advertising (NMC and advertising rules not checked here; unverified).
- Patient-paid fees (reports, credits, "Doctor check") are a separate model, not covered by the cut-practice concern as written, but a doctor-review add-on needs its own legal check (already noted in product-direction decision 4).
- Medical tourism: hospital-to-facilitator commissions are common in commercial practice (see 3), but whether and how that is permitted is not established here. Unverified; counsel.

---

## 5. Channels that work for selling to Indian doctors

- Owner-doctor clinic: decision maker is the owner, no committee, one or two meetings, closes in 2 to 4 weeks, local peer reference beats a brochure. Source: https://callyzer.co/blog/healthcare-sales-strategies/ (vendor blog, date not shown). Strength: anecdotal.
- Hospitals: need an internal champion; procurement involves the promoter, CIO and increasingly consultants. Source: https://www.dqindia.com/8-points-to-consider-while-selling-it-to-indian-hospitals (date not shown). Strength: anecdotal. No cycle length found; unverified.
- Associations: IMA tie-up exists only as Lybrate in 2015 (training 2.5 lakh doctors; no member discount mentioned). Source: https://www.ciol.com/2-5-lakh-ima-registered-doctors-to-be-tech-trained . Eka Care is preferred clinic software for IADVL (12,500+ members) and has an MoU with the Academy of Family Physicians of India: https://www.lokmattimes.com/business/iadvl-makes-eka-care-as-their-preferred-clinic-management-solution/amp , https://www.healthcareitnews.com/news/asia/indian-doctors-group-taps-eka-care-online-healthcare-platform . Pattern: specialty societies, not IMA head office, have been the working door. Strength: weak. Current IMA deals not found; unverified.
- CME and doctor platforms: Doceree reaches about 235,000 doctors through 35 platforms (Mfine, Medscape, Curofy, Docplexus, Omnicuris etc.); CLIRNET runs CME sessions. Source: https://www.outlookbusiness.com/enterprise/big-idea/selling-prescription-drugs-can-be-a-pain-doceree-offers-an-easy-way-out-6078 . Strength: anecdotal (vendor claims).
- Medical representatives: reps are reportedly not equipped for doctors' changing needs (global study) per https://business.medicaldialogues.in/medical-representatives-not-equipped-to-meet-doctors-changing-needs-global-study ; using pharma reps would also create UCPMP and ethics exposure. Do not use.
- Lab chains: no evidence found of lab chains buying software from startups; unverified.
- Government rails: ABDM/e-Sushrut free or cheap tools set a low price anchor for small clinics.

---

## 6. Ranked buyer pains (8)

Ranked by combined strength of evidence that the pain exists and that someone pays to relieve it. Rank is a judgement, not a measurement.

| # | Buyer pain | Who feels it | Evidence strength | Price range seen | Notes |
|---|---|---|---|---|---|
| 1 | Doctor has 2 to 10 minutes per patient and no time to read records or write notes | Solo GP, small clinic, OPD doctors | **Strong** for short consults and wait times (several peer-reviewed or audit sources); **weak** for record-reading time lost | Documentation tools: Rs 1,200 to 2,500 per doctor per month; EMR Rs 6,000 to 25,000 per year | Our brief targets this, but no measured time saving exists |
| 2 | Writing notes and prescriptions (documentation burden) | Doctors, all sizes | **Weak** (vendor claims of about 5 min saved; EMR willingness surveys) | EkaScribe Rs 19,999 per year; scribes Rs 1,199 to 2,499 per month | Crowded, funded competitors (Eka, HealthPlix, Practo) |
| 3 | Patients arriving with scattered paper, photo and WhatsApp records | Doctors, clinics, hospitals | **Anecdotal** (opinion pieces, competitor positioning); no time measurement | None directly; adjacent EMR prices | Core of our wedge but least proven; needs our own timing data |
| 4 | Running a clinic: records, billing, scheduling | Small clinics, nursing homes | **Strong** that people pay (Practo, Eka, e-Sushrut, HIS vendors) | Rs 6,000 to 1,25,000 per year clinic; Rs 4 to 8 lakh per year for 50-bed HIS | Not our product; sets budget ceiling and price anchor |
| 5 | No-shows | Clinics, diagnostic centres, hospitals | **Anecdotal** (vendor blogs, 15 to 32%); independent India evidence absent | WhatsApp utility message about Rs 0.12 to 0.15 each; reminders bundled in EMR | Cheap to solve, so low willingness to pay separately |
| 6 | Pre-auth and claim document friction | Hospitals, TPAs, insurers | **Weak** (regulatory pressure, news on delays; no quantified study) | Not found | Different product and buyer; high ticket but long sales cycle; unverified |
| 7 | International patients' fragmented case files and onboarding | Hospital international desks, facilitators | **Weak** (HFS and KPMG on market size and fragmentation) | Not found; facilitator commission about 15% (vendor opinion) | Hospital groups in 3 to 5 cities; needs consent and cross-border data checks (DPDP, counsel) |
| 8 | Employee health access and second opinions | Corporate HR, insurers, employee benefit platforms | **Weak** (vendor pricing only) | Rs 145 to 500 per employee per month platform memberships | Large volume, low price per head, benefit platforms already own the relationship |

Follow-up drop-off and referral leakage have no usable Indian evidence (see 1.5, 1.5b) and are left out of the ranking.

## 7. Three segments easiest to win first

1. **Solo and small-clinic specialists in one city, reached through a specialty society or personal visits.** Owner decides alone, 2 to 4 week cycle (anecdotal source), already pays Rs 12,000 to 25,000 per year for software, and society tie-ups (IADVL, AFPI with Eka) show that route works. Lead with the pre-visit brief on a free 30-day trial. Fits the "ten clinics the founder visits" plan in `product-direction.md`. Risk: they may consider it a feature of their EMR.
2. **Nursing homes and 10 to 50-bed hospitals with an international or out-of-town patient flow.** Smaller than corporate groups, usually owner-led (needs a champion, per DQ India), already buy Rs 0.5 to 8 lakh per year of software, and benefit from a structured case brief for travelling patients. Weaker evidence than segment 1 and no price found for this use. Treat as the second pilot.
3. **Diagnostic labs and small lab chains that want to give patients a better report (digital, explained, family view).** Thyrocare and Redcliffe already do digital reports, so the pain is understood and the buyer is a business owner. Pay by flat subscription or per-report white-label fee, never per referral (see 2.3, 4). Evidence of lab spend on software from startups: none found, so this is a hypothesis to test with 5 lab owners before building.

Not recommended first: TPAs and insurers (different product, long cycles), corporate programmes (per-head prices low, incumbents), pharma programmes (ethics and legal), medical reps (UCPMP risk).

## 8. Open questions to close with the founder and counsel

- Read the NMC 2023 regulations text and decide wording for the "nearby care ranking" perk and any partner dashboard.
- Run 10 to 20 doctor interviews: minutes spent reading patient records in the first consult, what they currently pay, what they would pay Rs per month for the brief.
- Get Practo Ray and Eka quotes in person to replace conflicting third-party prices.
- Confirm Meta's current India WhatsApp rate card before budgeting reminders.

## 9. Sources I could not open

Direct page fetches were blocked for every host tried (network allow-list). Not opened, so used only through search summaries:
- https://medicaldialogues.in (NMC conduct regulations article and others)
- https://healthray.com/pricing/
- https://eka.care/practice-management/plan-pricing and https://product.eka.care/practice-management/plan-pricing
- https://yourstory.com/2025/11/healthtech-startup-eka-care-ai-standardise-medical-records-doctor-patient
- https://www.business-standard.com/industry/news/nha-cdac-esushrut-clinic-hmis-small-healthcare-providers-125081500689_1.html
- https://www.bajajgeneralinsurance.com/download-documents/news/may-2026/26.05.26_Mint-Online.pdf
- Every other URL in this file was also only seen as a search result, not opened. These are also not read in full: the NMC gazette text, Meta's rate card, Practo's pricing page, the HFS, KPMG, A&M and Grant Thornton reports.
- One search (NMC regulation text on medicaldialogues, nmc.org.in, livelaw, barandbench) failed because indianexpress.com is not accessible to the search tool; it was not rerun.
