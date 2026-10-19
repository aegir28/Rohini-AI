# Agent Jenny — OpenRouter Free Model Research

**Research date: 2026-10-06. Research and verification only. Nothing was implemented, no API key exists, no model was called,
and OpenRouter was not contacted.**

> **SYNTHETIC TESTING ONLY. FAIL — NOT SUITABLE FOR REAL PATIENT DATA.**
> No free OpenRouter model meets the project's TRUE zero-data-retention (ZDR) requirement. Nothing here is a claim of
> clinical validation or of HIPAA or other healthcare compliance.

## How far this evidence can be trusted

The network proxy for this research environment blocks `openrouter.ai`, so **no OpenRouter page could be opened**. Every
fact below comes from search-engine summaries of OpenRouter pages, from mirrors and aggregators of its catalog, and from
third-party write-ups. Treat each number as "reported", not "verified". Evidence grades: **B** = the summary is of an
official OpenRouter or model-vendor page; **C** = third-party or mirror only. Where a fact could not be found, it says
**not found**; nothing was filled from memory. The free list also **rotates**: re-read the live model page on the day a
model is chosen (section 7 lists exactly what to re-check).

---

## 1. Executive Recommendation

| | |
| --- | --- |
| **BEST FREE MODEL FOR ADVISORAI TESTING** | **Qwen3.8 27B (free)** — `qwen/qwen3.8-27b:free` |
| **SECOND BEST** | **NVIDIA Nemotron 3 Ultra (free)** — `nvidia/nemotron-3-ultra-550b-a55b:free` |
| **THIRD BEST** | **NVIDIA Nemotron 3 Super (free)** — `nvidia/nemotron-3-super-120b-a12b:free` |
| **Do free OpenRouter models pass our ZDR requirement?** | **No. FAIL — NOT SUITABLE FOR REAL PATIENT DATA.** |
| **Use one temporarily?** | **Yes, but only for synthetic-data testing, behind the AI Gateway, with the fake provider and the GPT-6 Luna adapter both kept.** The privacy gate needs an explicit, owner-approved "synthetic test only" exception first (section 7). The free daily request limit is also very small unless $10 is spent (section 5). |

Why the privacy answer is a flat no: OpenRouter's own documentation says prompt logging is off by default on its side, but
each underlying provider keeps its own retention and training policy, and free endpoints are the ones allowed to train on
inputs (there is a separate account setting, "Enable free endpoints that may train on inputs"). The one free endpoint whose
terms I could find, Nemotron 3 Ultra (free), says outright that use is logged "to improve NVIDIA products and services" and
that confidential or personal data must not be uploaded. None of the free endpoints is listed as a ZDR endpoint in any
source I found. This is acceptable only because the purpose is synthetic testing.

---

## 2. Candidate Comparison Table

"Free?" means the catalog lists a `:free` variant priced at $0 input and $0 output. "Overall /10" is **my judgment** for
Agent Jenny synthetic testing (not a benchmark): it weighs structured output, reasoning, context, reliability, and the
privacy and limit penalties that apply to every free model. Medical suitability is **not measured** for any model: no
MedQA or HealthBench figure was found for any of them (**not found**).

| Model | Model ID | Provider (maker) | Free? | Context | Reasoning | Medical suitability | Multilingual | Vision / document | Structured output | Tool calling | Privacy | Training / data-use risk | Rate limits | Overall /10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Qwen3.8 27B (free)** | `qwen/qwen3.8-27b:free` | Alibaba Qwen (open weights, Apache-2.0, released 2026-08-14) | Yes, $0/$0 | 262k (up to 236k out) | Strong; reasoning mode; GPQA Diamond 89.2% reported (C) | General model; no medical benchmark found; not medical-tuned | Not found for this model (family is multilingual) | **Image and video in** | **Yes** (listed) | **Yes** | FAIL for real data; free endpoint's own data policy **not found** | Assume it may train (free endpoints may) | Account-wide, see section 5 | **7.5** |
| **Nemotron 3 Ultra (free)** | `nvidia/nemotron-3-ultra-550b-a55b:free` | NVIDIA (hybrid Mamba-Transformer MoE, 550B total / 55B active) | Yes, $0/$0 | Paid model 1M; **free variant's window not confirmed** (a free entry can be shorter) | Very strong; GPQA Diamond about 86% (C); chain-of-thought | General; no medical benchmark found | Not found | Text only | **Yes** (JSON schema, listed on the model) | **Yes** | FAIL: free endpoint logged and used to improve NVIDIA products (B/C) | **Confirmed**: use may improve NVIDIA products; do not upload personal or confidential data | Account-wide; the **most-used** free model (about 5.5T tokens/week), so expect congestion | **7.0** |
| **Nemotron 3 Super (free)** | `nvidia/nemotron-3-super-120b-a12b:free` | NVIDIA (120B total / 12B active, open weights) | Yes, $0/$0 | 262k (paid version 1M) | Good (smaller than Ultra) | General; none found | Not found | Text only | **Yes** | **Yes** | FAIL (same NVIDIA trial-style free terms assumed; not confirmed for this endpoint) | Assume it may train | Account-wide | **6.5** |
| Gemma 4 31B (free) | `google/gemma-4-31b-it:free` | Google DeepMind (dense 30.7B, Apache-2.0, 2026-04-02) | Yes | 256k | Good; configurable thinking | General; none found | **140+ languages** | **Text and image in** | **Not confirmed** | **Yes (native)** | FAIL; data policy of the free endpoint not found | Assume it may train | Account-wide | 6.5 |
| Laguna S 2.1 (free) | `poolside/laguna-s-2.1:free` | Poolside (118B / 8B active, OpenMDW-1.1) | Yes | 262k | Strong for **code** | Not a medical model | Not found | Text only | Not confirmed | Yes | **Stated: inputs and outputs may be used to train** | **Confirmed risk** | Account-wide | 4.5 (coding model) |
| Ling 3.0 Flash Sante (free) | `inclusionai/ling-3.0-flash-sante:free` | inclusionAI (124B / 5.1B active; **health-focused**) | Yes | 262k (32k out) | Medical knowledge, clinical safety, evidence retrieval (stated by its card) | **Highest stated medical focus**; no benchmark found | Not found | Text only | **No: `response_format` not supported** | Yes | FAIL; policy not found | Assume it may train | Account-wide | 5.5 |

Other free entries seen in the 2026-10-05 list, **not assessed in depth** (small, special-purpose, or too new to
find anything): Apodex 1.1 Mini, Cohere North Mini Code, Dots3-Note Preview, LiquidAI LFM 2.5, Poolside Laguna XS 2.1,
Thinking Machines Inkling, and NVIDIA Nemotron 3.5 Lightning, Nemotron 3.5 Content Safety and Nemotron Nano Omni.
Qwen, Gemma and the two Nemotrons above were the only large general models with tool calling and structured output.
**Not available as a free variant, so not candidates:** DeepSeek, Meta Llama, Mistral, Moonshot (Kimi), MiniMax,
Tencent and Zhipu. No `:free` entry for them appeared in any current list I found. The `openrouter/free` router also
exists, but it picks a different model per request, which is the opposite of what a repeatable test needs; do not use it.

---

## 3. Agent Jenny Workload-by-Workload Evaluation

Judgments only. None of these models was run on Agent Jenny prompts, and no medical benchmark was found. The existing
safeguards (quote check, evidence verifier, safety lint, JSON schema validation with bounded re-asks) are what keep
output honest whichever model is used, and the benchmark harness in `evals/` is how any of this should be confirmed.

Agent Jenny does its own OCR (local Tesseract) and its own embeddings, so **vision input is a nice-to-have, not a need**,
and raw files are never sent to a provider.

| Workload | 1. Qwen3.8 27B | 2. Nemotron 3 Ultra | 3. Nemotron 3 Super |
| --- | --- | --- | --- |
| **Document extraction** (text already OCR'd and de-identified) | Good. Native JSON schema; image input is an extra | Good. JSON schema; the largest window | Adequate. JSON schema |
| **Medication review** | Fair to good. General knowledge, no medical tuning; must be held to the evidence-citation rules | Good reasoning depth; same caveat | Fair |
| **Specialist reasoning** | Good. Dense, steady, reasoning mode | **Best raw reasoning** of the three | Fair to good |
| **Evidence verification** | Good at instruction following (reported). Verifier output is validated in code anyway | Good | Fair |
| **Reviewer synthesis** | Good | **Best** for long synthesis | Fair |
| **Patient-friendly report** | Good | Good, may be verbose from long reasoning | Good |
| **Personalised questions** | Good | Good | Good |
| **Second-opinion comparison** | Good | Good; large window helps | Fair |
| **Multilingual** | Likely strong (family); not confirmed | Not found | Not found |
| **Long context** | 262k, confirmed free | Up to 1M on the paid model; **free window unconfirmed** | 262k on the free variant |

One full case is about 17 model calls (about 52k input and 19k output tokens in earlier sizing), so context is not the
constraint for any of the three; **request count and reliability are** (section 5).

---

## 4. Privacy Analysis

**OpenRouter platform.** Reported: prompts and completions are **not logged by default**; logging them is an opt-in that
earns a discount. OpenRouter logs request metadata (time, model, token counts) and samples a small number of prompts for
categorisation using a zero-retention model, anonymised unless you opted in to logging. (B, from OpenRouter's privacy
and logging pages as summarised.)

**Individual provider.** Each provider on OpenRouter sets its own logging, retention and training terms, and OpenRouter
only reflects them in endpoint data; it does **not** change routing by retention. Opting out of training in account
settings makes OpenRouter avoid providers that train. (B.)

**Free-model training and data use.** There are separate account settings for paid and free endpoints that "may train on
inputs". Free endpoints are where this is most likely. Confirmed examples: Nemotron 3 Ultra (free): use is logged to
improve NVIDIA products, and personal or confidential data must not be uploaded; Laguna S 2.1 (free): inputs and outputs
may be used to train. For Qwen, Nemotron 3 Super, Gemma and Ling, **no endpoint policy was found**, so assume the same.

**ZDR.** OpenRouter has a ZDR feature: a `zdr` request setting and a list of ZDR endpoints at
`/api/v1/endpoints/zdr`; enforcement covers inference routing only, not plugins like web search. For Nemotron 3 Ultra the
ZDR-marked endpoint is a **paid** provider (Baseten). I found **no free endpoint on that list**. Free endpoints are
therefore not ZDR in practice, and sending a request with ZDR enforced would be expected to exclude them (unconfirmed
without calling the API).

**Result: FAIL — NOT SUITABLE FOR REAL PATIENT DATA.** Real patient data, real names, real reports and anything
identifiable are prohibited with any free OpenRouter model. No HIPAA or healthcare-compliance claim is made or verified.

---

## 5. Free Limits

Reported, current as of the sources below (B for OpenRouter support/pricing pages as summarised; C for blogs):

* **20 requests per minute** on free models.
* **50 requests per day** on an account that has not bought credits.
* **1,000 requests per day** once the account has bought at least **$10** of credits (one-time, counted over all time,
  does not expire). That is about ₹950 at ₹95/$, nearly a fifth of the ₹5,000 prototype budget, **so it is a real spend
  decision**, not a free upgrade.
* The limits are **per account, not per model or per key**; more keys or accounts do not add capacity, and pinning one
  free model does not raise them.
* A `:free` entry can have a **shorter context window** than its paid base model.
* No per-token limit was found; context limits are in the table. Provider-level rate limits and queueing on free
  endpoints: **not found**; popular free models are shared, so congestion and `429` responses are likely.
* An OpenRouter account is required; a card is needed only to buy the credits.

What that means for Agent Jenny: one full case is about 17 calls. At **50 requests a day, that is about 3 cases a day**
(fewer with re-asks). At 1,000 a day it is about 58. Smoke and benchmark runs (20 cases, repeated) are only practical
with the $10 purchase, or spread over days.

---

## 6. Final Decision

**Choose: Qwen3.8 27B (free), `qwen/qwen3.8-27b:free`.**

Why it is the best temporary testing model for Agent Jenny, specifically:

1. **It meets the hard technical needs on the free variant itself:** JSON-schema structured output, tool calling, a
   262k window and reasoning, all listed on its free page. Agent Jenny's gateway depends on schema-validated JSON.
2. **Dense and predictable.** A 27B dense model should behave more evenly across the multi-stage chain than a very
   large mixture-of-experts model, and it is not the most-used free model, so it should queue less.
3. **Open weights under Apache-2.0**, so the same model can later be self-hosted for a real ZDR path if wanted.
4. **Image and video input exists** as a bonus if document understanding is ever tested without OCR (synthetic only).
5. **Why not Nemotron 3 Ultra:** stronger raw reasoning on paper, but its free endpoint is an NVIDIA trial-style
   endpoint with explicit logging for product improvement, it is the most congested free model, its free context window
   is unconfirmed, and it is text-only. It is the best **second** choice and the one to switch to if Qwen's reasoning
   proves too weak on the benchmark.
6. **Why not Ling 3.0 Flash Sante** despite being the only health-focused model: it does not support `response_format`,
   so JSON would be prompt-only. It is worth one separate trial for the medication-review step, nothing more.

This choice is a judgment from specifications and third-party reports, **not from running Agent Jenny's benchmark**. The
expected reliability gap between free and paid models is large, so a free-model run proves that the pipeline works, not
that the clinical content is good.

**Fit as a temporary replacement for the Fake Provider:** partly. It can exercise the real wire format, schema re-asks,
latency, rate-limit handling and the usage ledger, which the fake cannot. It cannot replace the fake in automated tests
or CI: it is nondeterministic, rate-limited to a few cases a day, and needs the network. **Keep the fake provider as the
default and for all automated tests.**

---

## 7. Integration Recommendation (what would change later; nothing is implemented)

```
Agent Jenny
  ↓
AI Gateway            (unchanged: privacy gate, budget, usage ledger, schema validation, retries)
  ↓
OpenRouter adapter    (new, behind the same Provider interface)
  ↓
qwen/qwen3.8-27b:free (one registry entry; swap the id to change model)
```

The fake provider and the GPT-6 Luna adapter stay available and selectable. n8n, the frontend and the backend routes
do not change.

What would need to change, in order:

1. **An explicit, owner-approved "synthetic test only" privacy state.** Today the gateway refuses any provider that is
   not verified for zero retention, and there is deliberately no setting that relaxes it. A free OpenRouter model can
   never be "verified", so using one needs a new, narrow registry status that works **only** with the synthetic-only
   data mode, is refused if the data mode is anything else, and is listed as a blocker in `app.ai.status`. This weakens
   a hard control, so it needs a written decision first; it should not be done silently.
2. **The adapter.** OpenRouter's documented surface is OpenAI-compatible chat completions. The existing adapter speaks the
   Responses API (`/responses`); I did not confirm that OpenRouter serves that path. Plan on a small chat-completions
   adapter (also useful for other hosts). It needs: a pinned model id (never the `openrouter/free` router, never a
   fallback list), `response_format` JSON schema, the provider-routing preference that allows free endpoints (the
   "free endpoints that may train" setting must be on, which is the privacy trade-off, acceptable for synthetic data
   only), the same fixed error codes, and no response text in logs or errors.
3. **Key handling.** One backend-only secret (for example `OPENROUTER_API_KEY`) in the Render environment only, read in the
   settings, never in the frontend, n8n, the database or logs. The repository guard currently names the allowed key
   variable; adding a second would be a guard change with its own test.
4. **Registry and cost.** Free means price $0, but the registry currently refuses a model with a zero price, so free
   models need a rule that records them as `priced: true, $0` with the source and date, while the budget guard still
   counts requests. **Add a daily request cap** (the binding limit is requests, not tokens or rupees), with a clear
   "free quota used up" message instead of a retry storm.
5. **Verification before first use.** On the day of use, re-read the live model page and confirm: still `$0/$0`, the
   context window of the **free** variant, `response_format` and `tools` support, the account's current free limits, and
   any data-policy line. Then run `app.ai.status`, one smoke call on synthetic text, and the benchmark gate.
6. **Honesty in the product.** While a free model is behind the demo, state that results come from a free test model
   and are not clinical analysis. The demo account stays synthetic-only.

---

## 8. Sources

None could be opened directly (blocked); each is a page that a search surfaced. Grade B = official OpenRouter or
vendor page seen via a search summary; C = third-party or mirror.

* OpenRouter, Free AI Models collection — https://openrouter.ai/collections/free-models (B)
* OpenRouter, Privacy and logging — https://openrouter.ai/docs/features/privacy-and-logging (B)
* OpenRouter, Provider logging — https://openrouter.ai/docs/guides/privacy/provider-logging (B)
* OpenRouter, Zero Data Retention — https://openrouter.ai/docs/features/zdr and https://openrouter.ai/blog/insights/zero-data-retention/ (B)
* OpenRouter, Privacy Policy — https://openrouter.ai/privacy (B)
* OpenRouter, API limits — https://openrouter.ai/docs/api/reference/limits (B)
* OpenRouter, Model variants (`:free`) — https://openrouter.ai/docs/projects/docs/guides/routing/model-variants/overview (B)
* OpenRouter, Pricing and Support — https://openrouter.ai/pricing , https://openrouter.ai/support (B)
* OpenRouter, Free LLM API comparison — https://openrouter.ai/blog/tutorials/free-llm-apis-compared/ (B)
* OpenRouter, Free Models Router — https://openrouter.ai/openrouter/free (B)
* Qwen3.8 27B (free) — https://openrouter.ai/qwen/qwen3.8-27b:free ; mirror https://custom.typingmind.com/tools/estimate-llm-usage-costs/openrouter/qwen3-8-27b-free (B/C)
* Qwen3.8 27B benchmarks and license (third party) — https://www.qubrid.com/blog/qwen38-27b-api-benchmarks-pricing-and-the-complete-developer-guide , https://regolo.ai/qwen3-8-27b-benchmarks-every-test-where-alibabas-27b-model-beats-claude-opus-4-6-max/ (C)
* Nemotron 3 Ultra (free) — https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free ; terms and endpoint summaries https://pasqualepillitteri.it/en/news/4298/how-to-try-nemotron-3-ultra (C); providers/parameters https://www.requesty.ai/models-new/nvidia/nemotron-3-ultra-550b-a55b (C)
* Nemotron 3 Ultra paper — https://arxiv.org/pdf/2606.15007 ; benchmarks https://vals.ai/models/nvidia_nemotron-3-ultra-550b-a55b , https://benchlm.ai/models/nemotron-3-ultra (C)
* Nemotron 3 Super (free) — https://ai-router.triadasite.ru/nvidia/nemotron-3-super-120b-a12b:free , https://modelcompare.dev/es/models/openrouter/nemotron-3-super-120b-a12b-free (C)
* Gemma 4 31B (free) — https://openrouter.ai/google/gemma-4-31b-it:free (B)
* Laguna S 2.1 (free) — https://openrouter.ai/poolside/laguna-s-2.1:free (B); https://rits.shanghai.nyu.edu/ai/poolside-releases-laguna-s-2-1-a-118b-open-weight-coding-model/ (C)
* Ling 3.0 Flash Sante (free) — https://openrouter.ai/inclusionai/ling-3.0-flash-sante:free (B)
* Free-model lists and usage ranks (third party, 2026-10) — https://costgoat.com/pricing/openrouter-free-models , https://buldrr.com/openrouter-free-models-list-2026-all-27-models-ranked-tested/ , https://www.teamday.ai/blog/best-free-ai-models-openrouter-2026 (C)

*Research date: 2026-10-06.*
