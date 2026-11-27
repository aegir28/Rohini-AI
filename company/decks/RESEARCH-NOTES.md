# Rohini AI decks: research notes (26 Nov 2026)

Two decks: `startup/Rohini-AI_Startup-Pitch-Deck.pptx` (24 slides) and `business/Rohini-AI_Business-Model-Deck.pptx` (18 slides). PDFs sit beside them. Speaker notes are in every slide. Rebuild with `python3 _build/startup.py` and `python3 _build/business.py` (python-pptx).

## What top decks and investors reward (and how we used it)
| Lens | Lesson | Where used |
|---|---|---|
| Sequoia / YC structure | Purpose a child understands; problem with proof; why now; market; product; team; ask | Slides 2-6, 10, 18-19 |
| Airbnb | Plain-label slides, one idea each, named competitors | Slides 4, 13 |
| Uber | "Why now" is the story (GPS in every phone) | Slide 6 (ABHA, AI behaviour, DPDP, eSanjeevani) |
| Bezos | Write the press release first; flywheel | Startup 2, Business 9 |
| Musk | First principles: what can a bigger company not copy in a quarter? | Startup 14, Business 14 |
| Shark Tank India (sourced coverage) | Unit economics, CAC vs order value, execution discipline, product-market fit, no "fake it" | Startup 12, Business 5-8, 14 |
| Ashneer-style straight talk | No vanity metrics; show the empty column | Startup 16 ("Not yet"), Business 13 |
| Aman Gupta-style | Distribution and brand trust | Business 10 |
These are our design lenses, not quotes from any person.

## 2024-2026 data used (source, caveat)
* Consult 6.5 min vs waiting 98.6 min: Kolkata tertiary-hospital OPD study, Indian J Community Medicine, Apr 2024 (one site).
* Out-of-pocket 39.4% of health spend, Rs 3,56,254 Cr: National Health Accounts 2021-22, released 25 Sep 2024 (provisional).
* 13.86 lakh allopathic doctors; 1:1,263 (1:811 incl. AYUSH): Govt replies to Parliament 2025 (NMC data has known discrepancies).
* Claims rejected Rs 26,037.65 Cr, ~11% FY24: Moneylife/IRDAI-reported; another dataset says 16%.
* ABDM: 93.95 crore ABHA IDs, 104 crore records linked (Jul 2026); 49.06 crore records (Feb 2025).
* 958M internet users, 57% rural: IAMAI-Kantar 2025.
* 230M weekly health askers on ChatGPT; ChatGPT Health launched Jan 2026 (record linking US-only): OpenAI via press.
* 85% of Indian consumers use AI for health; 61% prefer instant AI answers: BCG survey via The Week, Apr 2026.
* eSanjeevani: 43 crore (Nov 2025), 50 crore (Sep 2026): MoHFW / PIB.
* DPDP Rules notified 13 Nov 2025; consent managers Nov 2026; core duties 13 May 2027.
* Eka Care: ~65k doctors, ~18M users, ~$3M revenue, ~$19.8M raised (YourStory, Nov 2025). No new round found.
* Healthtech funding 2025: ~$447M (Venture Intelligence) vs ~$707M in 2024; Inc42 counts ~$700M. Methods differ.
* Medical value travel: 507,244 foreign nationals for treatment in 2025 (Ministry of Tourism).
* Diagnostics market 2025: USD 11-51B depending on publisher; we did not use it.

## Gaps and honesty flags
* Searches returned summaries, not primary pages; verify each figure at the primary source before external use.
* No 2024-26 India-specific misdiagnosis rate and no reliable count of small clinics were found; the deck says so.
* The 2017 "2-minute consult" statistic is outside the two-year window and was not used.
* Pricing, AI-cost and margin numbers are ESTIMATES from `company/finance.md` (provider prices unverified). Clinic price Rs 1,999 is a placeholder.
* Ask of Rs 2 Cr, fund split, 3-year scenario, kill criteria are PROPOSALS for the founder to confirm.
* Founder bio, contact details are placeholders. No traction, testimonials or accuracy figures were invented.
* Hindi used sparingly as design: PARCHI (problem mnemonic and stamp), BHAROSA (trust stamp), plus the brand name Rohini.

## Round 2: national (all-India) data added, 27 Nov 2026
* NSS 80th round (Jan-Dec 2025, released Apr 2026): average out-of-pocket per hospitalisation Rs 34,064; private Rs 50,508 vs public Rs 6,631; medians Rs 24,000 vs Rs 1,100. Govt-empanelled private hospitals count as private.
* Doctors: 13.86 lakh allopathic, 1:1,263 (Parliament 2025). Rural CHC specialists: 4,413 of 21,964 needed (79.9% shortfall; Health Dynamics of India 2022-23).
* PM-JAY: 48.5 crore cards (21 Sep 2026); 13.25 crore admissions worth Rs 2.03 lakh crore (31 Aug 2026).
* Union Budget 2026-27: Health Ministry Rs 1,06,530.42 crore (about +10%). Some outlets print 1,05,530; most sources agree on 1,06,530.
* NCD screening (Parliament, Aug 2025): over 5 crore hypertension and 3 crore diabetes diagnosed. These are screening counts, not prevalence (ICMR-INDIAB 2023 estimated about 10 crore diabetes, 31 crore hypertension).
* Clinician AI use (Elsevier): 12% (2024), 41% (2025), 42% (2026; some outlets say 48%). Only about 16% use it for clinical decisions.
* IAMAI-Kantar: 958M internet users 2025 (57% rural); 98% of 2024 users (870M of 886M) use Indic languages.
* WhatsApp India users: estimates 535-550M; no official figure, so not used.
* Policy: SAHI and BODH launched 17 Feb 2026; CDSCO draft software-as-medical-device rules Oct 2025 (final status unchecked). NMC AI guidance not found.
* Funding: Indian AI startups about $1.1B in Jan-Sep 2026 (Inc42); India tech funding $10.3B Jan-Sep 2026, deals down 38% (Tracxn); healthtech H1 2026 about $310M (Digital Health News).
* Diagnostics market 2025: USD 10.95B (IMARC), 12.4B (Ken), 18.55B (MarkNtel); about 12% yearly growth (CARE Ratings).
* Consult/wait time: no nationally representative survey exists. Used three sites: Kolkata 2024 (wait 98.6, consult 6.5), North India govt teaching hospital (wait 242.8, consult 12.8), two medicine-OPD studies (6.2 and 7.0 min).
* Founder facts come from the founder's résumé (12 Sep 2026), self-reported. Company contact as given by the founder.
