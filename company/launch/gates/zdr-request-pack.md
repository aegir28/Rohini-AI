# OpenAI zero-data-retention evidence pack (gates `openai_zdr_approved`, `provider_endpoints_eligible`, `provider_limits_verified`)

Prepared by the compliance-trust bot, 2026-11-27. Draft for the founder to send. **Sending it to OpenAI is red: the founder sends
it, from the account owner's login or email. A bot sends nothing.** Nothing here records that any request was made or that any
gate is closed. Existing record of what is and is not proven: `docs/production-readiness/16-openai-zdr-evidence-record.md`,
`13-provider-endpoint-inventory.md`. Counsel decides whether the resulting terms are enough (Brief Q29).

## 1. Facts to give OpenAI (all re-checked in code on 2026-11-27)

| Fact | Value | Source |
| --- | --- | --- |
| Live provider/API in the deployment file | OpenAI, **Chat Completions** (`ADVISORAI_OPENAI_API=chat`); Responses is the code default and the alternate adapter | `render.yaml:48-50`, `backend/app/ai/providers/openai.py` |
| Endpoints the code can call | exactly two: `POST /v1/chat/completions` and `POST /v1/responses` | `16-openai-zdr-evidence-record.md`, `test_openai_zdr_payload.py` |
| Model | `gpt-6-luna` for every task (extraction, routing, 51 specialists, verification, review, report, questions, second opinion, case chat, image analysis) | `registry/models.yaml:97-100`, `render.yaml:54-58` |
| `store` | `false` in both adapters | `openai.py:150,302` |
| Chat Completions request keys | `model`, `messages`, `max_completion_tokens`, `store`, `reasoning_effort` (default `medium`, higher for some calls), `response_format` = `json_schema` with `strict` | `openai.py:297-316` |
| Responses request keys | `model`, `input`, `max_output_tokens`, `store`, `reasoning: {effort}`, `text.format` = `json_schema` strict; **plus `prompt_cache_key` (a hash of the run id) when the gateway supplies one** | `openai.py:145-166`, `ai/gateway.py:62-64,351` |
| Images | inline base64 data URLs in the user turn (`image_url` with `detail: high` on Chat; `input_image` on Responses); no Files API | `openai.py:133-143,284-295` |
| Not used | Files, Vector Stores, Conversations, Batch, Assistants, background mode, fine-tuning, tools / function calling, `metadata`, `user`, embeddings (local) | `16`, `13` |
| Streaming | not used (non-streaming POST, per `complete()`) [confirm before stating] | `openai.py:168-175` |
| Content class | health information (medical records text, photo images), Indian users, Hindi and English. Names, phones, emails and ID numbers are removed by software for text before sending (best effort). **Images are not scrubbed.** | `safety/deidentify.py`, `gateway.py:200-204` |
| Status of data | synthetic only today; real data is blocked by software until every release gate passes | `registry/release_gates.yaml` |
| Account state | the owner states ZDR is enabled (2026-10-10, chat). No document held | `16` |

**Discrepancy to fix before sending:** `16-openai-zdr-evidence-record.md` says no prompt-cache controls are sent and a test pins
it; the Responses adapter does add `prompt_cache_key` when it has a key. The live (Chat) path does not. The request below states
the truth for both. Engineering may remove the key from the Responses adapter, but until then do not claim "no prompt cache".

## 2. The request (copy, fill the brackets, send from the account owner)

Subject: Zero Data Retention: confirmation and endpoint eligibility for organisation [ORG ID] / project [PROJECT ID]

> Hello,
>
> We are [FOUNDER TO FILL: legal name/trading name as on the OpenAI account], building a patient-record explanation app in India.
> Our organisation id is [ORG ID] and the project that holds the production API key is [PROJECT ID]. Today we use only synthetic
> (fictional) data. Before any real health record reaches the API we need written confirmation of the points below. Please
> answer each point separately.
>
> **A. Status of our account**
> 1. Is Zero Data Retention (or Modified Abuse Monitoring) approved and active for organisation [ORG ID]? On which date did it
>    take effect, and what reference number or document records the approval?
> 2. Does it apply to project [PROJECT ID] and to the API key in production use, or must it be set per project? Does it apply to
>    all keys and models in that project?
> 3. Without ZDR, what is retained, for how long and for what purpose (abuse monitoring, safety, other)? What is retained with ZDR?
> 4. Is any of our content used to train or improve models? Please confirm in writing for this organisation and project.
>
> **B. Eligibility of the endpoints and features we use**
> Please confirm, for each row, "eligible with ZDR", "eligible with limitations (state them)", or "not eligible":
> 1. `POST /v1/chat/completions` (non-streaming), `store: false`. (This is our live path.)
> 2. `POST /v1/responses` (non-streaming), `store: false`. (Our alternate path.)
> 3. Structured Outputs: `response_format` of type `json_schema` (Chat) and `text.format` of type `json_schema` (Responses), strict
>    mode. Are the schemas themselves cached or retained, and for how long?
> 4. Image input as base64 data URLs in the user message (`image_url`, `detail: high`; Responses `input_image`). Is the image
>    retained, and are there restrictions under ZDR?
> 5. `reasoning_effort` (Chat) / `reasoning.effort` (Responses): are reasoning tokens or reasoning content retained?
> 6. `prompt_cache_key` on the Responses endpoint (we send an opaque hash per analysis run): is prompt caching available under ZDR,
>    how long is cached content kept, and does ZDR disable it?
> 7. Model `gpt-6-luna`: is there any model-specific exclusion, retention or regional limit under ZDR?
> 8. Confirm that we do not use, and that nothing we send creates, stored objects (Files, Vector Stores, Conversations, Batch,
>    Assistants, background responses, fine-tuning).
>
> **C. Data location and contract**
> 1. In which country or countries is our request content processed and any retained data stored? Is data residency for India or
>    another region available for our plan, and does it change eligibility?
> 2. Please provide your Data Processing Addendum and the list of sub-processors for our account, and tell us how we accept the
>    DPA for organisation [ORG ID].
> 3. What are the security-incident and breach-notification commitments to us?
> 4. Can you issue a short dated letter or document confirming A to C for our organisation? We will store it as compliance evidence.
>
> **D. Limits for the project** (see our usage plan below)
> 1. Our current usage tier, requests-per-minute and tokens-per-minute for `gpt-6-luna`, and any concurrency limit or
>    batch/queue rule.
> 2. Whether a monthly spend limit can be set at project level, and how to set it.
> 3. What increase would be needed for the burst described below, and how to request it.
>
> Thank you. Please reply to [FOUNDER TO FILL: OpenAI account owner email].

Send-via: the channel named on OpenAI's own "Data controls" page or the account's support/sales contact. The bot could not open
that page (see section 4), so the exact route must be read there by the founder. The founder should not paste an API key into
the message.

### Our usage plan to include under D (estimates, none measured; label them "estimate" in the message)

Derived from the repository, not from a load test:
* One analysis run = one call per specialist (51 in the registry, `registry/orchestration.yaml:31`) plus extraction (per
  document), routing, review batches (at most 12 by design, `docs/canary-51-specialists.md:72-73`), report, and questions. So **roughly
  65 to 80 calls per analysis [ESTIMATE from the design; not counted on a live run]**.
* The 51 specialist calls are issued as one parallel batch (`ADVISORAI_AI_MAX_CONCURRENT_REQUESTS=51`, `render.yaml:65`), so the
  **peak for one run is about 51 requests in flight**, inside a short window. `render.yaml:64` sets 300 requests/minute.
* Size per specialist call: about 1.9k plus 0.17k per extracted fact input tokens and about 450 output tokens (an estimate in
  `docs/canary-51-specialists.md:51-52`; reasoning tokens at effort `medium` are extra and unmeasured). A full run is therefore
  on the order of **100k to 250k input tokens and 25k+ output tokens [ESTIMATE]**, higher with images and long records.
* Expected volume at launch pilot: [FOUNDER TO FILL: planned users/day. No user count exists; do not invent one.]
* Our own caps (verified in config): per-run cap USD 1.00, per-UTC-day cap INR 500, cumulative INR 5000 (planning figure),
  INR 95 per USD, 10 percent reserve (`render.yaml:67-68`, `docs/provider-integration.md:126-130`). The Luna prices in the
  registry were supplied by the owner on 2026-10-10 (`docs/provider-integration.md:20-26`): input 0.10, output 0.50 USD per 1M tokens
  up to 272,000 input tokens. These are not read from OpenAI by any bot.

**Contradiction in the repository to settle first:** the deployment file says 300 requests/min and 51 concurrent, while
`docs/production-readiness/02, 13, 16` and `docs/provider-integration.md` still say 60 and 4. The numbers are all unverified. The
answer from OpenAI replaces both.

## 3. Evidence to collect and file (outside git)

Store everything in the company's private evidence folder (a private drive location the founder controls), not in this repository.
Never include an API key. Name files `YYYY-MM-DD_<item>`; record the id and date in the registry later. Items from
`16-openai-zdr-evidence-record.md` are numbered the same.

| # | Evidence | How | Closes |
| --- | --- | --- | --- |
| 1 | Organisation id and project id (Settings > Organization / Project) | screenshot, dated | `openai_zdr_approved` |
| 2 | Data controls page of that project: the ZDR or Modified Abuse Monitoring setting, effective date, and OpenAI's approval email or reference id | screenshot + the email as a file | `openai_zdr_approved` |
| 3 | Proof the production key belongs to that project. Free check from the owner's own computer, never sharing the key or output: `curl -sI https://api.openai.com/v1/models -H "Authorization: Bearer $KEY" | grep -i '^openai-'`, compare the `openai-organization` and `openai-project` headers with item 1 | write down "match / no match", date | `openai_zdr_approved` |
| 4 | The official Data controls / "Your data" guide (`https://developers.openai.com/api/docs/guides/your-data`) read on a stated date: the endpoint table rows for `/v1/chat/completions` and `/v1/responses` with limitations (structured outputs, image inputs, reasoning, caching). Save as PDF/print with the URL and date visible | founder opens the page | `provider_endpoints_eligible` |
| 5 | OpenAI's written reply to section 2 B and C | the reply email, saved as PDF | `provider_endpoints_eligible`, `hosting_subprocessor_terms` |
| 6 | The accepted DPA (date, who accepted, org id) | PDF of the acceptance | `hosting_subprocessor_terms` |
| 7 | Limits page for the project: RPM, TPM and any concurrency for `gpt-6-luna`, usage tier | screenshot, dated | `provider_limits_verified` |
| 8 | Project spend limit set (monthly cap) | screenshot of the setting | `provider_limits_verified` |
| 9 | Data residency / processing region as stated by OpenAI | the reply or the account page | counsel (cross-border) |

## 4. Registry evidence format (a person edits the files in a reviewed change; bots do not)

When items 1 to 9 exist, the CEO prepares the change; the founder reviews it; only then is it merged (red).

`registry/models.yaml`, the `openai` block of `data_handling`: all of these fields are required or the file refuses to load
(`16-openai-zdr-evidence-record.md`):
```
zero_retention: verified
privacy_status: verified
retention_status: zero_retention_verified
training_status: no_training_verified
zdr_status: approved
verification_source: https://developers.openai.com/api/docs/guides/your-data   # official https url
verified_at: YYYY-MM-DD
approval_reference: <OpenAI reference id or document id>
```
`registry/release_gates.yaml` (style matches the passing gates, which carry a dated sentence with ids):
```
- {id: openai_zdr_approved, status: PASS_WITH_EVIDENCE, evidence: "OpenAI ZDR approval ref <ID>, org <ORG ID>, project <PROJECT ID>, effective <DATE>; key-to-project header match recorded <DATE>; files <EVIDENCE-DOC-IDS>", owner: OpenAI account owner}
- {id: provider_endpoints_eligible, status: PASS_WITH_EVIDENCE, evidence: "Official data-controls table read <DATE> (<DOC-ID>) and OpenAI reply <DATE> (<DOC-ID>): /v1/chat/completions, /v1/responses, structured outputs, image input, reasoning, caching: <STATE EACH>; code pinned by test_openai_zdr_payload.py", owner: OpenAI account owner}
- {id: provider_limits_verified, status: PASS_WITH_EVIDENCE, evidence: "Dashboard <DATE> (<DOC-ID>): tier <T>, RPM <n>, TPM <n>, concurrency <n>, monthly cap USD <n>; render.yaml values aligned in change <REF>", owner: OpenAI account owner}
```
Do not write any of the above until the evidence exists. Do not mark a gate if any part is "eligible with limitations" that
affects a feature we use, until counsel has said it is acceptable.

Also after evidence exists:
* `render.yaml` request and concurrency values must match item 7.
* If OpenAI says image inputs are not ZDR-eligible or prompt caching is not available, engineering removes `prompt_cache_key`
  (Responses adapter) and the photo path stays closed; modality gate 16 depends on it.
* Even then real data stays blocked: ZDR covers the provider only, not Render, Supabase, n8n, GitHub or backups
  (`16-openai-zdr-evidence-record.md:47-48`).

## 5. What the founder does, in order (all red)

1. Read `https://developers.openai.com/api/docs/guides/your-data` yourself and save a dated copy (item 4). This one step can be
   done today and needs no OpenAI reply.
2. Collect items 1 to 3 and 7 from the dashboard (read-only).
3. Send the section 2 message from the account owner's login (or the route the Data controls page names). Do not include any key.
4. Accept the DPA when OpenAI provides it (item 6). Counsel reviews it.
5. Set a monthly spend cap in the project (item 8) and tell the CEO the numbers so `render.yaml` can be aligned.
6. Give the CEO the dated document ids. The CEO prepares the registry change; a person reviews and merges it.

## 6. What this pack does not do

* It does not say ZDR is active. The owner statement of 2026-10-10 is recorded and unverified.
* It does not say GPT-6 Luna is ZDR-eligible; the model page and the eligibility table were not read by any bot.
* It does not decide whether `store: false` plus ZDR is contractually enough (counsel, Brief Q29).
* The live eligibility table could not be read from the build sandbox. Whether it can be read from the founder's browser is the point of step 1.
