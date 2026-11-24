# Security model (summary)

- **Data**: synthetic only. `real_data` mode is refused structurally. The app says "Test version: use sample, fictional
  records only" on a first-run screen, on every upload box and in the consent text (English and Hindi), and an optional
  invite-only gate and a new-cases kill switch exist (`company/engineering/launch-safety-fixes.md`). Nothing inspects the content
  of an upload, so this is a control on people, not a technical block.
- **Identity and isolation**: Supabase Auth (Google OAuth). Every user-path query runs under Row Level Security as the
  verified user (`app_backend` -> `authenticated`, `set_config`). Another person's case, document, timeline, analysis,
  report, questions, second opinion or comparison is the same 404 as one that does not exist; this is tested
  per read path (`test_results_api.py`, `test_api_aliases.py`, `test_report_pdf_api.py`, `test_acceptance_e2e.py`).
- **System path**: the n8n-facing backend endpoints use a column-limited role (`app_system`) through SECURITY DEFINER
  functions with an empty `search_path`; the reference-evidence table and the metrics functions follow the same pattern
  (no table privilege at all for the application roles).
- **Storage**: a private bucket and short-lived signed URLs only; the backend never serves a document publicly.
- **Orchestration**: n8n calls the backend with HMAC-signed requests (timestamp + method + path + body hash). n8n holds
  no provider key and never calls a provider; the AI Gateway is the only provider boundary.
- **Secrets**: none in source, the frontend, prompts or n8n workflow JSON (repo guard + CI). Provider key: backend
  environment only, `SecretStr`.
- **Logs**: no medical content. Fixed error codes only; usage rows carry counts, never text.
- **Output safety**: generated text passes a lint that refuses directive language ("stop / start / change a medicine",
  "you definitely have", ranking or blaming a doctor); an unsafe specialist answer is refused whole. Unsupported
  claims are removed by the verifier before the report is written.
- **Admin metrics**: aggregate counters only, readable by the user ids in `ADVISORAI_ADMIN_USER_IDS`; everyone else
  gets a 404.
