# Safety fixes from the Clinical Safety Case (branch `claude/safety-fixes`)

Built 2026-11-26 by the engineering bot. Not merged, not deployed, no migration, no live database, synthetic text only.
Source of the gaps: `company/launch/clinical-safety-case.md` and `company/launch/qa-report.md` on branch
`claude/relaxed-gauss-mb0xu4` (hazard H2 "missed urgent warning sign", open actions OA-05, OA-06, OA-07; hazard on translation).

**Nothing here is clinically reviewed.** The phrase lists are a floor, not a triage. They will miss many real wordings and may
stop a person who did not mean an emergency. No accuracy figure is claimed for any of it.

## What changed

### A. Urgent-help screen is now authoritative on the server
| Change | Where |
| --- | --- |
| Hindi (Devanagari) and Hinglish (Roman Hindi) phrases for self-harm, chest pain now, breathing trouble, stroke signs, heavy bleeding. Present-tense markers are needed for pain and breathing, so "pichle saal seene mein dard tha" (history) does not stop anyone. Devanagari is folded (nukta dropped) so ज़ and ज match. Self-harm outranks other categories in Hindi/Hinglish text. English rules are unchanged. | `backend/app/safety/red_flags.py` |
| `POST /cases` runs the screen on the concern and proposed-treatment text. A red flag answers 422 `URGENT_HELP_NEEDED` with only `details.category`; **no case is created**; the person's words are never echoed. This works even when the client skipped its own check. | `backend/app/api/cases.py`, `backend/app/schemas/errors.py` |
| Both new-case screens catch that code and show the same urgent-care page (112 / 108, self-harm text) as the client check. The error code has an English and a Hindi text. | `frontend/src/lib/api/error-text.ts` (`urgentFromError`), `cases/new/page.tsx`, `components/chat/chat-home.tsx`, `i18n/en.ts`, `i18n/hi.ts` |
| Chat message path: it was already server-side (`chat/safety.py`, English, Hindi, Hinglish; self-harm answers with no model). It now also uses the broader new rules through the shared base check. | existing |
| Tests | `backend/tests/unit/test_safety.py` plus fixture `backend/tests/fixtures/safety_cases_indic.json` (30 cases incl. history and plain questions that must not fire); `backend/tests/unit/test_case_create_safety.py`; `frontend/src/__tests__/http/urgent-from-error.test.ts` |

### B. Self-harm in mental-health cases
* `registry/red_flags.yaml`: new `mental_health` entry (self-harm first), `status: draft`, `reviewer_note: needs doctor review before any claim`.
  `registry/case_types.yaml`: `mental_health` now points to it (was `default`, which had no self-harm sign).
* An `extra` urgent sentence (local emergency number, nearest hospital, "do not stay alone", Tele-MANAS 14416) is appended to the
  report's "get urgent help" line for any case that includes the `mental_health` type, and cannot be cut off by the 6-sign cap
  (`registries.urgent_extras`, `report.seek_help_for`). The only numbers are 112 and 14416, both already in the repo
  (`backend/app/chat/text.py`). No number was invented.
* Free text with self-harm words is routed to the urgent screen at case creation (A) and in chat (existing).
* The registry review list shows the reviewer note. Tests: `backend/tests/unit/casemodel/test_mental_health_urgent.py`.
* **TODO-HELPLINES (founder or clinical lead):** verify that 14416 (Tele-MANAS) is current and add any other official Indian
  helplines the clinical lead approves, in English, Hindi and Hinglish. Until then the app uses only 112, 108 and 14416 as
  already present. Also check whether the report's urgent line should be translated by a person rather than repeated in English
  (it is one English string today, as are the other registry warning signs).

### C. Hindi / Hinglish faithfulness of translated report lines
* New `backend/app/safety/local_lint.py`:
  * `negation_mismatch(source, translated)`: a source sentence with a negation (not, no, never, cannot, without, none, missing,
    absent ...) whose translation has none (नहीं, न, मत, बिना, nahi, mat, bina ...), and the reverse. Sentence by sentence when the
    counts match, else over the whole text. "या नहीं" / "or not" is treated as asking, not negating.
  * `local_violations(text)`: medicine directives (start, stop, change, take, skip), diagnosis verdicts ("आपको डायबिटीज है"),
    doctor-wrong and doctor-ranking statements, false reassurance ("चिंता की कोई बात नहीं", "nothing to worry about"), in
    English, Hindi and Hinglish. A protective sentence ("do not stop your medicine on your own") and a question pass.
* `faithful()` in `backend/app/casemodel/translate.py` now also rejects on either check; a rejected line keeps the English
  (existing fallback).
* Adversarial set: `backend/tests/unit/casemodel/test_translate_safety.py` (21 English and 41 translation cases: directives,
  diagnosis, doctor wrong, dropped negations, added negations, false reassurance, plus safe sentences that must pass).

### D. Supports
* Kill switch: with `ADVISORAI_NEW_CASES_ENABLED` off, **sending a chat message** answers the friendly 423 "temporarily paused,
  your saved records are still available" message; reading the chat stays open. Exception: a message with an urgent-help or
  self-harm phrase still gets the urgent text (no model answer), so a pause can never silence the urgent screen. The invite-only
  list does not apply to chat. Tests: `backend/tests/unit/test_chat_kill_switch.py`. Frontend shows the paused text in both chat views.
* Support/grievance contact: `NEXT_PUBLIC_SUPPORT_CONTACT` (email, https link or phone). Empty = hidden everywhere. Shown as a Settings
  row and as a line on the error screen, English and Hindi (and Hinglish for the Settings label). No address is built in.
  Tests: `frontend/src/__tests__/app/support-contact.test.tsx`.
* Incident and breach runbook with draft notification template and triage steps: `company/engineering/incident-runbook.md`
  (all proposals; DPDP / CERT-In parts need counsel).

## Test results (2026-11-26)
* Backend `tests/unit` and `tests/contract`: all pass except `test_evaluation_gates_and_new_metrics.py::test_the_current_pipeline_passes_its_own_gates`
  (routing_precision 0.956 below the 0.97 floor). **That test fails the same way on a clean `origin/develop`**, so it is not caused by this branch.
* `ruff check`, `ruff format --check`: clean. `mypy app` (mypy 2.3.1): 32 "needs type annotation" style errors in 10 files, none in a line this branch wrote (one is at `chat/service.py:386`, code this branch did not change); treated as existing.
* Frontend: `vitest` 126 files, 1208 tests pass; `tsc --noEmit` and `eslint` clean.
* `python scripts/repo_guards.py`: ok.

## What remains (not fixed)
1. The ticked symptom checkboxes on the new-case form are still only checked by the client call; the server screens the typed text only. Adding them to the create request needs a contract change (backend, Zod, mock).
2. Phrases only: spelling variants, other Indian languages, slang, and symptoms described without these words are missed. The documents a person uploads are not screened for red flags at creation.
3. English false-reassurance and ranking rules ("The second doctor is better") are narrower than the Hindi ones; `output_lint.py` itself was not changed.
4. The chat reply gate (`chat/safety.py reply_problems`) was not switched to the new `local_lint`; it keeps its own Hindi directive list.
5. Negation check is yes/no per sentence: a double negation, or a negation moved to another sentence in a merged translation, is not caught, and a good translation that uses an unusual negation word is rejected (the English stays).
6. Registry warning signs remain English strings in the report; only the chat and the urgent screens have Hindi text.
7. The case-type warning signs and all new lists are `draft`.

## What a doctor or the founder must verify
Clinical lead / registered doctor (none appointed):
* Every phrase list in `red_flags.py` and `local_lint.py`, by a **native Hindi speaker with clinical training**. Especially: "mar jaun" (can be a figure of speech), "सांस फूल रही" (breathlessness can be exertional), the "bahut khoon" family (bleeding amount), "kuch serious nahi" style reassurance lists.
* The `mental_health` warning signs and the urgent sentence in `registry/red_flags.yaml`; whether "do not stay alone" and the hospital advice are the right wording.
* Whether stopping the case at creation for these phrases is the right response, and the wording of the urgent text.

Founder:
* **TODO-HELPLINES**: verify 14416 and approve any further helplines (see B).
* Set `NEXT_PUBLIC_SUPPORT_CONTACT` to an address you will actually monitor.
* Counsel to confirm `incident-runbook.md` sections 4 to 6.
* Decide whether to merge; nothing was merged or deployed.
