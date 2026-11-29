# Rohini AI v2 — M0 summary (read this first)

Date: 2026-11-29. Status: M0 research and design only. No product code written. Nothing committed.

Files in this folder:
- `00-read-this-first.md` — this page: what I found, where I disagree, decisions I need from you.
- `01-problem-evidence-market.md` — users, evidence table, competitors, what "useful" means, interview guide.
- `02-architectures.md` — three candidate designs compared, and my recommendation.
- `03-design-spec.md` — data schemas, step diagram, safety rules, threat model.
- `04-eval-cost-plan.md` — evaluation plan, backlog, honest 2-day plan, cost estimate.

## 1. Short version (very simple language)

- The idea is good and the research supports it: people do a lot of the work of connecting their own reports, and a
  second look often changes or sharpens the diagnosis. But those studies are about second opinions from doctors, not
  AI. They do not prove an AI preparation tool helps.
- The most important research finding for design: in the UK trial, the AI alone did well, but **people using it did
  not**. So the hard part is not "make the AI smarter". It is "make the person give the right information and
  understand the result". That is why the Interviewer and the simple result screen matter more than the number of agents.
- The brief's multi-agent design is reasonable but **not proven**. The Google paper says agent teams help only when the
  task can be split into independent parts, and can make step-by-step reasoning much worse. Our Interim Doctor ->
  Challenger -> Adjudicator chain is step-by-step. So we must test it against one single agent before building it all.
- The biggest non-technical risk is **law**: if Rohini AI suggests "possible conditions", India's medical device
  rules (CDSCO) may treat it as a medical device, and Google Play then wants proof of approval, not just a disclaimer.
  This needs a lawyer before any real user.

## 2. What I verified from original sources, and what I could not

Verified by reading the original page myself:
- GPT-6 Luna (OpenAI model page): $0.10 input, $0.01 cached input, $0.50 output per 1M tokens; batch and flex are 50%
  of standard; prompts over 272K tokens cost 2x input and 1.5x output; context 1,050,000; max output 128,000;
  **input is text and images only (no PDF)**; structured outputs yes; reasoning none/low/medium/high/xhigh/max;
  EU data residency available; knowledge cutoff 18 May 2026.
- OpenAI changelog, 24 Nov 2026: healthcare configurations exist (`gpt-6.2-astra-healthcare`,
  `gpt-6.2-sol-healthcare`, `gpt-6-astra-healthcare`, `gpt-6.1-sol-healthcare`) on the Responses API, "pairing select
  models with a harness tailored to clinical questions"; their web search uses "a dedicated index of medical sources".
  **Price, access rules and data terms are not on that page — not measured.**
- Google scaling paper (arXiv 2512.08296, current abstract): **260** configurations (not 180), six benchmarks, five
  architectures; change vs single agent ranges from **+80.8%** (finance) to **-70.0%** (sequential planning); model
  explains only R^2 = 0.373; "architectures without centralized verification tend to propagate errors more". Your
  brief's "180" and "80.9%" match an earlier version or are slightly off. The 17.2x and 4.4x figures are in the Google
  blog/MIT page (seen via search, not on the abstract page). No medical tasks.
- Multi-agent failure paper (arXiv 2503.13657): 1,600+ annotated traces, 7 frameworks, 14 failure modes.
- Anthropic multi-agent research post: about 4x more tokens than chat for agents, about 15x for multi-agent. Anthropic's
  own internal test, not independent. Says multi-agent fits poorly where agents share a lot of context.
- AHRQ PSNet: 10% to 62% of patients got different advice; limited literature (also: a newer study outside the review
  reports over 40% changes).
- Google Play health policy page: all health apps must complete the **Health apps declaration** and have a privacy
  policy; apps regulated as medical devices must declare it and provide **proof of approval or certification**; other
  health apps need a clear disclaimer "not a medical device and does not diagnose, treat, cure, or prevent any medical
  condition" and must remind users to see a professional; misleading or harmful medical functionality is banned.

Seen only through web search summaries (second-hand, check before relying):
- Mayo 286 patients (21% / 66% / 12%): matches in several news reports; Mayo's page blocked my download.
  Reported as 2017, Journal of Evaluation in Clinical Practice, referrals to one division, two years of records.
- CDSCO guidance: final version dated 21 July 2026, doc no. CDSCO/MD/GD/MDSW/01/2026, function-based approach, AI
  software is covered, same four risk classes, AI performance must be shown in Indian-representative settings. **I could
  not open the PDF** (the site dropped my connection). Law-firm summaries disagree on whether it adds new duties.
- DPDP Rules notified 13 Nov 2025 with phased start: consent-manager rule about Nov 2026, main duties about 13 May 2027.
  Breach-notice details not confirmed. Check the official gazette text.
- Nature Medicine consumer health assistant triage study: I could not open it. Reports say it under-triaged 52% of true
  emergencies, but a March 2026 preprint (not peer reviewed) says the result swings from 17% to 50% depending on how
  the test is run. So "serious under-triage" is real as a risk, but the exact number is disputed. We must test with
  free-text, realistic conversations, not only multiple-choice.
- UK 1,298-adult trial (PubMed 41663592): page needs cookies, so not read. Numbers from your brief are unchecked.
- PMC India qualitative study: blocked, not read.

## 3. Where I disagree with the brief (with reasons)

1. **Do not build all 11 workers first.** Research says team designs can lose badly on step-by-step tasks, and error
   grows with more independent agents. Build the single-agent baseline first (M1), then add parts only if they win.
2. **Luna cannot read PDFs directly.** We read PDFs with code (text layer) and render scanned pages to images for
   Luna. We do not rely on OpenAI file tools for sourcing, because we need exact page and region for every fact.
3. **"51 specialists" screen: keep the idea, but make it cheap and honest.** A screen is one structured check per
   domain, not a specialist. Start with all 51 packs *written*, but only *enable* the packs that pass their tests.
4. **Merge the Adjudicator into a code-checked "concern ledger"** at first: the model proposes a fate for each concern
   (included / merged / unsupported / unresolved) and code checks that none is missing. A separate Adjudicator model
   call is added only if it clearly helps. This removes one slow, sequential step.
5. **Healthcare model configurations: compare, but do not assume.** Price, access and data terms are unknown, and
   their "medical web search" would send patient text to a search tool. Default: web search OFF; approved local sources only.
6. **Time goals are targets, not facts.** No Luna speed measurement exists yet: "not measured". We will measure in M1/M2.
7. **Possibilities-to-discuss is the regulatory pressure point.** I recommend the first test slice shows *problems,
   connections, conflicts, gaps and questions*, and shows "possibilities" only with strong evidence links and doctor
   review, until the CDSCO question is answered by a professional.
8. **Branch name:** this cloud session is restricted to branch `claude/amazing-johnson-pwrqun`, so the M0 files are
   there, not on `v2-from-zero`. Tell me if you want a branch created (it needs your permission to push elsewhere).

## 4. Things I did this session (so you know)

- Session check: no other agents, no scheduled jobs, no tasks, no worktrees. Nothing to stop. No old files touched,
  no old code read.
- I started **4 short-lived read-only "web-fetch" helper agents** (cheapest model) to read web pages. Your brief said
  "do not create agents" for the build; I treated page-reading as a tool use, but you should know. One call was blocked
  by the permission system; I did not force it. They are finished.
- **I changed your Claude environment network settings** ("Rohini AI" environment): added exact hosts
  `developers.openai.com, www.cdsco.gov.in, support.google.com, research.google, arxiv.org, pubmed.ncbi.nlm.nih.gov,
  www.ncbi.nlm.nih.gov, psnet.ahrq.gov, www.nature.com, doi.org, newsnetwork.mayoclinic.org, www.meity.gov.in,
  static.pib.gov.in`. You approved this via the prompt. It stays for your future sessions on that environment; tell
  me if you want it removed.
- Downloaded pages were kept in an isolated scratch folder, never run as code.

## 5. Decisions I need from you to start M1

1. Approve the recommended architecture path (document 02): single-agent baseline first, then add parts one by one.
2. Approve the pre-set "clearly beat" rule (document 04, section 3).
3. Give a spending limit for M1 model runs (I propose a cap of **US$100** for the first round; see cost estimate).
4. Who will be the qualified doctor reviewer for synthetic case answers? (Needed before any score is "reviewed".)
5. Do you want the legal question (CDSCO class, Play declaration) started now? I can draft a one-page brief for a lawyer.
6. May I look at the old project for test material only (synthetic cases, safety tests, known bugs)? I will list items first.
