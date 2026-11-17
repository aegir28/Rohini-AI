# Hardening, alerts and progress tracking (what was added, and how to run it)

All of this is code that runs without a model. Nothing here changes what a specialist or the report says about a person.

## Accuracy
* **Hedged findings stay hedged.** "possibly atypical", "suspicious nodule", "cannot be excluded", "may represent" are now treated as
  suspicions, not facts (`docintel/normalize.py: is_hedged`). A negated hedge ("no suspicious lesion") is not a suspicion. Evaluation:
  `uncertainty_preservation` 0.78 to 1.00.
* **A dose is a number.** A lone digit with a unit ("5 mg", "2 tablets", "7 days", "9%", "three days") is now checked against the
  evidence like any other number. A label ("type 2", "stage 3") is still not (`orchestration/verification.py`).

## Speed and readability
* **Plain-language fallback** (`safety/plainer.py`). If the model rewrite of a hard report sentence fails or is refused, a fixed pass
  splits long sentences at safe clause boundaries and swaps formal words for everyday ones. It never changes a number, a negation, a
  medical term or a date, and the same faithfulness check as the model rewrite still applies.

## Protection and operations
* **Rate limits** (`core/ratelimit.py`): 240 calls a minute per person on any route, plus daily caps (40 analyses, 300 uploads,
  400 chat messages). In memory, per backend instance.
* **Admin roles** (`auth/roles.py`): `viewer` reads dashboards, `reviewer` also rates and approves, `owner` also re-analyses and
  grants credits. `ADVISORAI_ADMIN_USER_IDS` are owners, so nothing changes for a deployment that already has them. Add others with
  `ADVISORAI_ADMIN_ROLES=uuid:viewer,uuid:reviewer`.
* **Unfinished uploads are cleaned up** (`services/upload_sweeper.py`, migration `20261111000001_stale_upload_sweep.sql`). Every 15
  minutes, `pending_upload` documents older than `ADVISORAI_STALE_UPLOAD_MINUTES` (default 120, never under 15) are deleted with their
  half-sent files. Finished documents are never touched. The migration was applied and checked on PostgreSQL 16; apply it to the cloud
  project with the manual `supabase-cloud-deploy` workflow.
* **Failure alerts** (`core/alerts.py`). Set `ADVISORAI_ALERT_WEBHOOK_URL` (a Slack, Teams or Google Chat incoming webhook). The team is
  told when a review ends as `failed` (either driver) or the upload sweep breaks. A message holds only a kind, a run id and a short code,
  at most one per kind every 5 minutes.
* **"Summary ready" notices from n8n runs** now work too (`orchestration/service.py: set_ended_hook`, wired in `main.py`).

## Progress over time
`GET /api/v1/people/{person_id}/trends` puts the same lab value from all of one person's finished reports on one line (at least two
different dates, same unit). The sentence beside it says only what the number did and where it sits against the laboratory's PRINTED
range, never "better" or "worse", and ends by pointing to the doctor (`casemodel/trends.py`). The Profile page shows it under each
person as "Progress over time". It reads only the caller's own reports; it runs no model and reads no document. The sentence is English
only for now; the labels around it are in English, Hindi and Hinglish.

## Evaluation ratchet
`evals/gates.yaml` floors raised for `uncertainty_preservation`, `contradiction_preservation` and `question_coverage.medication_issues`
to 1.0.

## Not done, and why
* Evidence gaps do not each become a question: the report keeps at most 5 (hard 6) questions by product decision.
* Specialist routing triggers (`registry/signals.yaml`, `review_status: starter_unreviewed`) are clinical content; they are not changed
  without a clinician.
* A cross-case cache of image readings: the stored reading carries ids that would need re-binding; not worth the risk without a live
  model to check it.
* Still needs people or devices this environment does not have: clinician review of the registries and gold cases, a native-speaker review
  of the Hindi and Hinglish wording, a push-notification run on a real phone, a live payment test, and a live-model run.
