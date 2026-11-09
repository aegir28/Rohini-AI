# Family members and "Ask about your case"

Two features, one branch (`feat/family-and-chat`). Synthetic data only. Hosted databases are changed only by the
maintainer, through the `supabase-cloud-deploy` workflow.

## A. Family members

* **Who:** an account has its own entry ("self") and up to `ADVISORAI_MAX_FAMILY_MEMBERS` (default 4) other people.
  A person is a name the owner types for their own use ("Papa"), a relation, sex, a date of birth or an age, and an
  optional pregnancy status.
* **Snapshot:** a new case takes age, sex and pregnancy status from the SELECTED person (`NewCaseInput.person_id`); the
  numbers the client sends are ignored in that case. The snapshot is still frozen by the existing trigger (pregnancy joins
  it). Without a `person_id` (an older client) the case is linked to the owner's own entry and the client's numbers are used.
* **Consent:** adding someone else needs a ticked box: "I have this person's permission to share their health
  information", or, for a minor, "I am their parent or guardian". The wording version and the time are stored and cannot be
  edited.
* **Separation:** every query is keyed by the case, and RLS keys everything by owner. The system (pipeline) role has no
  access to `people`: names and relations never reach a prompt. The pipeline learns exactly one thing about the
  person: `cases.for_someone_else`, a yes/no set when the case is created (never changed afterwards), so reports and
  questions can say "the patient" instead of "I" for a family member's case. It is never the relation or the name, and
  the chat is told only "yourself or someone else". Migration `20261109000001_case_for_someone_else.sql`; rollback
  `supabase/rollback/20261109000001_case_for_someone_else.down.sql`. `tests/integration/test_family_people.py` and
  `tests/integration/test_case_chat.py` prove one person's data does not appear in another's case.
* **API:** `GET/POST /api/v1/people`, `PATCH/DELETE /api/v1/people/{id}` (soft delete; earlier cases stay),
  `GET /api/v1/cases?person_id=`.
* **Migration:** `supabase/migrations/20261028000001_family_people.sql` (additive; backfills a "self" person for every
  account from its saved patient profile and links existing cases to it without changing their `updated_at`).
  Rollback: `supabase/rollback/20261028000001_family_people.down.sql`.
* **A policy change worth knowing:** the identity-separation pgTAP test allowed names only in `profiles.display_name`. It now
  also allows `people.display_name` and `people.date_of_birth`, an owner-only table the system role cannot read
  (`24_people.test.sql` asserts that).

## B. Ask about your case

* **API:** `GET/POST /api/v1/cases/{id}/chat`. Owner-only. `POST` takes `{message, language?}` and an optional
  `Idempotency-Key`; it returns the messages it added and `remaining`.
* **Answers:** gateway task `case_chat` (registry: tier 2, so `gpt-6-luna` on the openai route), through the existing
  gateway and privacy gate. The model sees ONLY: this case's report (case_report), its Fact Ledger (verified facts), the
  person's confirmed or corrected prescription lines, the last 10 messages of this chat, and up to three background passages
  from `knowledge/medical` (draft, cited by `kb.<id>`). Prescription marks are never included.
* **Safety (code, not prompt):** red-flag words in English, Hindi and Hinglish show the urgent-help message first
  (self-harm: that message and a helpline only, no model). Requests for a diagnosis or to start, stop or change a medicine are
  declined before any model runs. Every model reply passes the output lint and a chat gate (diagnosis, medicine directive,
  "the mark shows you took it", technical words, free citations, English twin of a Hindi reply); a reply that fails is replaced.
* **Limit:** `ADVISORAI_CHAT_MESSAGES_PER_CASE` (default 20). A question counts when a model answered it. Red-flag-only,
  declined, limit and failure replies are never counted. The count is taken under a per-case lock, so two requests at once
  cannot beat it.
* **Failure:** one try and one retry (`ADVISORAI_CHAT_TIMEOUT_SECONDS`, default 25 per try), then a calm "Please try again in
  a moment." that does not use a question.
* **Migration:** `supabase/migrations/20261029000001_case_chat_messages.sql` (append-only, owner-only RLS). Rollback:
  `supabase/rollback/20261029000001_case_chat_messages.down.sql`.
* **Offline demo:** the mock API answers with the old keyword matcher (`lib/chat/intent.ts`); the live sheet also uses it to
  point at the right part of the report when a question cannot be answered.

## What is not tested live

Nothing here calls the real model. The chat is tested with the fake provider (the safety gates, the context, the limit
and the language are all real code); the real `gpt-6-luna` answers have not been read by a clinician.
