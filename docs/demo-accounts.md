# Five demo accounts (owner runbook)

> **Update (Google-only sign-in):** the app no longer has an email-and-password form. Accounts made by the script or the
> Dashboard with a password cannot sign in to the app. Use five **Google test accounts** instead (sign in once each with
> Continue with Google); the roles, cases and isolation checks below still apply. The password-based "Create" steps are kept
> only for API-level and CI use.

> **SYNTHETIC DATA ONLY. NEVER real patient information.** No password is stored in this repository.

Status: **not created**. Creating Auth users needs the Supabase Auth Admin API (a service-role key), which the
backend never holds and which the build environment could not reach. Everything needed to create them in minutes is
here and tested offline (`backend/tests/unit/test_demo_provisioning.py`, mock transport).

| Account | Role | Synthetic case to create after first sign-in |
|---|---|---|
| Rohini AI Demo User 01 | normal user | simple text-only case |
| Rohini AI Demo User 02 | normal user | medication-focused case (several medicines, one missing dose) |
| Rohini AI Demo User 03 | normal user | image-evidence case (synthetic photo, PDF, HEIC) |
| Rohini AI Demo User 04 | normal user | missing / contradictory information case |
| Rohini AI Demo User 05 | normal user | specialist-failure / QA case (run with the offline `fake` provider) |

All five are identical in permissions: Supabase role `authenticated`, **not** in `ADVISORAI_ADMIN_USER_IDS`, no custom
claim. The scenario column is a test scenario, not a permission level.

## Create (owner)

1. Apply the pending migrations first (see below) and confirm Auth settings in `docs/demo-account.md` section 1
   (Google provider on).
2. On a machine that can reach the project:
   `SUPABASE_URL=https://<ref>.supabase.co SUPABASE_SERVICE_ROLE_KEY=<from Dashboard> python scripts/provision_demo_users.py --domain <your domain> --out ~/demo-credentials.txt`
   The file is created `0600`, outside the repository; passwords are printed nowhere. Re-running leaves existing users alone.
   Alternative without the script: Dashboard, Authentication, Users, Add user, tick **Auto Confirm User**.
3. Hand each password over through a password manager. Never paste it into Git, chat or an issue.

## Verify after creation

1. Each user signs in at `/login` with Continue with Google, ticks consent, reaches the chat home, signs out.
2. Each creates its scenario case. User 01 sees none of 02 to 05's cases in the list.
3. Isolation: with user 01's session, `GET /v1/cases/<id of a case of user 02>` returns 404 and the report/documents
   endpoints for it also return 404; a direct Supabase REST read of another user's rows returns zero rows.
4. Upload a synthetic JPEG, PNG, WEBP, HEIC and PDF as user 03; confirm they are accepted (needs the image MIME migration).
5. Open the report on the website; confirm all 51 specialists are accounted for.

## Production migrations still to apply (not applied from the build environment)

* `20261015000001_image_mime_types.sql` (without it, WEBP/HEIC/HEIF uploads are refused by storage)
* `20261016000001_pin_function_search_path.sql` (closes the `function_search_path_mutable` advisor warnings)

The leaked-password protection toggle is Dashboard-only.
