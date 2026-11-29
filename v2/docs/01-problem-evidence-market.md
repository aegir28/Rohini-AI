# 01 — Problem, users, evidence, competitors, "useful"

Rule used: **Fact** = read in a source. **Inference** = my reasoning. **Unknown** = needs real people or a professional.
No invented statistics, interviews or market sizes.

## 1. Problem and users

Facts (see table below): patients in fragmented systems do much of the work of connecting their own diagnosis journey;
second opinions often differ or refine the first; AI alone can name conditions but people using AI often did not.

Inference (to be tested, not proven) — who needs this, and when:
| Person | Moment | What hurts |
|---|---|---|
| Adult managing a parent's reports | After a scan or lab result, before the next doctor visit | Many papers from many places, no one summary, does not know what to ask |
| Patient with a long or chronic history | Before a specialist visit or second opinion | Old reports scattered, medicine lists differ, trends invisible |
| Person told "needs a procedure" | Before deciding | Unsure what to ask, whether anything was missed |
| Person who got reports in a language or jargon they do not follow | Any time | Cannot tell what matters |
Unknown: how many; whether they would answer 5 questions; whether they would upload documents to an app; whether
doctors welcome patients arriving with AI-prepared questions; what they do today (needs interviews).

What they probably do today (inference, check by interview): paper folder or phone gallery photos; WhatsApp reports
to relatives or a known doctor; search the internet; use a general chatbot; ABHA/PHR apps for storage; repeat tests.

## 2. Evidence table (each limit stays attached)

| # | Finding | Source | Status | Limit |
|---|---|---|---|---|
| E1 | Patients do much work completing the diagnostic journey | PMC5645647 (India, qualitative) | Not read (blocked); brief's claim | Qualitative, small, not proof of size |
| E2 | 10%-62% of patients got different advice at second opinion | AHRQ PSNet review | **Read** | Limited literature; "different" is not "better"; newer study outside review says >40% change |
| E3 | Mayo: 286 referrals: 21% distinctly different, 66% refined, 12% confirmed | Mayo news release (via search) | Second-hand | Selected referrals to one clinic; 2009-2010 records |
| E4 | 1,298 UK adults, 10 scenarios: models alone 94.9% named relevant conditions, people with models <34.5% | PubMed 41663592 | Not read | Older models; user interaction was the problem |
| E5 | One consumer health assistant under-triaged emergencies | Nature Medicine 2026 | Not read; critique via search | Number disputed (17% to 50% by test format, preprint) |
| E6 | Multi-agent gains depend on task: +80.8% parallel finance, -70.0% sequential planning; no centralized verification propagates errors | arXiv 2512.08296 | **Read (abstract)** | No medical tasks; R^2 only 0.37 |
| E7 | Multi-agent uses ~15x tokens of chat | Anthropic post | **Read** | Anthropic internal test; research tasks |
| E8 | Common multi-agent failures: unclear specs, misalignment, weak verification | arXiv 2503.13657 | **Read (abstract)** | General, not medical |

What this means for design (inference):
- E4 + E5: the risk is human interaction and unsafe reassurance, not raw model knowledge. Test the *whole* journey with
  people, and test urgency handling hard.
- E2/E3: a second look has real value, but they study doctors. Our value claim is "better prepared visit", which is
  **not yet evidenced** — this is the key unknown to test in user studies.
- E6/E8: verification centralised in code and one verifier is supported; many free-talking agents is not.

## 3. Competitors and alternatives (from search summaries; vendor claims, unverified)

| Product | What it does | Note |
|---|---|---|
| ChatGPT Health (OpenAI, launched Jan 2026) | Upload reports / connect records; explains values, trends, suggests questions for appointments | US-first; says not for diagnosis; outside US more limited; lawsuit news about harmful advice reported |
| Eka Care | ABHA and personal health records storage, health AI | Storage/records focus; no second-opinion feature found |
| Aarogya Setu 2.0 | Government app; reportedly AI summarising of records | Reported June 2026; check |
| Sehat24, SehatSaathi, MedReport AI, HeyDoc AI | Report explainers; some Hindi | Small; claims unverified |
| 2care.ai | WhatsApp chronic care, free report analysis | Claims DPDP compliance; unverified |
| General chatbots | Anything | Free, huge reach, no case memory, no safety design |
| Human second-opinion services | Doctor reviews | Expensive; slow (not researched here) |
Inference: "explain my report" is crowded. The open space is **cross-document reasoning plus preparing the right
questions for the next doctor, with sources and honesty about uncertainty**. Not researched: pricing of rivals,
user ratings, Indian regulatory status of each.

## 4. What "useful" means (testable)

A result is useful only if the person (or their family) can say yes to at least some of these, and a reviewing
doctor agrees the item is correct and relevant:
1. It linked two or more documents in a way I had not seen.
2. It showed a change over time that matters.
3. It caught a conflict (two medicine lists, two values, two diagnoses).
4. It told me what is missing or never followed up.
5. It gave me questions that I could ask and that could change what happens next.
6. I understood it without help, in my language.
7. It did not scare me without reason and never told me I was safe when urgent signs were present.
A summary that only repeats the documents scores zero on 1-5 and fails.

## 5. What makes a doctor visit useful (to confirm with doctors)
Hypotheses: doctor has a concise, dated, sourced timeline; the medicine list is reconciled; the patient's main worry
and goal are stated up front; open questions are specific; the doctor can see where each fact came from. Needs
doctor interviews — **unknown** until done.

## 6. Question lists and guidelines we may use
Not yet researched. Plan: use only (a) our own questions generated from the patient's record, reviewed by doctors, and
(b) public-domain or openly licensed sources whose licence we record (e.g. government guidance, WHO documents with
reuse terms). No copying of paid guidelines, UpToDate-style content or textbook text. A source list with licence per
source is a backlog item (B-12).

## 7. DPDP (India's privacy law) — what we know
Fact (second-hand): Rules notified 13 Nov 2025; phased start with main duties around May 2027. Inference: even in a
test, design for consent, notice, purpose limit, deletion, breach reporting now. Unknown: breach deadlines, health-data
specifics, children's data rules for a family-use app, cross-border transfer to OpenAI. Needs a lawyer.

## 8. Interview guide (for you to use with real people)

Consent first: "I am not a doctor. I am learning, not selling. You can stop any time. I will not keep your documents."
Do not ask anyone to share real reports for this stage.

Patients / family carers (30 min):
1. Tell me about the last time you or a family member had a health decision with several reports. What happened?
2. Where were the reports kept? Who helped you understand them?
3. What did you want to know that nobody told you?
4. Did you take a second opinion? What made you decide? What changed?
5. What did you ask the doctor? Did you wish you had asked something else?
6. Have you used a chatbot or app for health? What did you like, what scared you or felt wrong?
7. Show a mock screen (not real data): what would you do next? What do you not understand?
8. Would you upload documents to an app? What would make you trust it or not?
9. Which language do you read health papers in? Do you prefer Hindi, English or mixed?
10. What would you pay for, if anything? (Do not ask for a price number first.)

Doctors (30 min):
1. When a patient arrives with many reports, what do you wish they had prepared?
2. What questions from patients help you? Which ones waste time?
3. How do you feel about patients using AI before a visit? What would make you trust a prepared summary?
4. Show a mock result: what is missing, wrong or risky? What would you remove?
5. What are the dangerous mistakes an AI could make here?
6. What wording would you never want an app to use?
Record: who, when, what they said, what we will change. Keep notes without names.
