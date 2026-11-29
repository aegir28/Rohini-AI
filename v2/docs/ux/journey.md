# UX journey - Android app (v2, UNREVIEWED)

Status: written by AI. Needs native-speaker (Hindi) and doctor review. Labels live in `v2/shared/strings.json` (key names
in `code font`). Long fixed texts (disclaimer, urgent, screen note, review running, incomplete) come from the server or
`v2/shared/fixed_texts.json`; never re-word them in the app.

## 0. Who and what
A stressed person, often older, sometimes reading Hindi, holding papers they do not understand. Goal: understand what is
in the papers and know what to ask a doctor. The app is *preparation for your doctor* - never a doctor.

## 1. Rules for every screen
1. One main action per screen, big button at the bottom, reachable by thumb. Plain words, short sentences.
2. Never scary without a reason. Only the urgent-care state (from the server's rule lane) may be alarming, and it uses
   the fixed approved text only.
3. Never say "you are safe", "all normal, no need to see a doctor". Never name a diagnosis as fact, never say start/stop/change
   a medicine, never judge a doctor. Use "your report shows", "ask your doctor", "this is missing".
4. Never claim a number of specialists. The screen note is shown as written by the server.
5. Show server text (result, questions, urgent) exactly as given; the app only translates its own labels.
6. A "Test data only" banner (`synthetic_banner`) is visible on every screen while v2 is synthetic-only.
7. Every wait shows what is happening (`step_*`) and that leaving the screen is fine.
8. Every error is a sentence plus one clear action (retry / go back / sign in). No codes shown.
9. Large text (up to 200%) and TalkBack must work on every screen (section 6).

## 2. Flow at a glance
`Sign-in -> Consent + test-data notice -> Case list -> Upload -> Reading -> CHECK FACTS -> Questions -> Progress -> Result`
Side screens: Chat, Share, Sources, Delete, Settings (language), Urgent (full screen, may interrupt any step).

## 3. Screens

| # | Screen | Purpose | Main action | Loading | Empty | Error | Success |
|---|---|---|---|---|---|---|---|
| 1 | Sign-in (`signin_title`) | Know who owns cases | "Sign in with Google" (`signin_google`) | Spinner on button, button disabled | n/a | `signin_failed`, retry; no network -> `err_no_network` | Go to consent (first time) or case list |
| 2 | Consent + test notice (`consent_title`, `synthetic_notice_*`) | Honest expectation: not a doctor, test data only | Tick `consent_check`, press `consent_continue` | n/a | n/a | n/a | Remember acceptance on this account; show the short disclaimer later in footers only |
| 3 | Case list (`cases_title`) | Find or start a case | "New case" (`cases_new`) | Skeleton rows; cached list shown first if offline | `cases_empty_title/body` + New case button | `err_*` banner with retry; cached list stays | Rows: name, date, state label (`case_state_*`), urgent tag if urgent. Long-press or menu -> delete |
| 4 | Upload (`upload_title`) | Get papers in | Three equal buttons: camera, gallery, PDF; then `upload_start` | Per file: `upload_uploading` -> `upload_checking` -> `upload_ok` | `upload_empty_hint`, Start disabled | Per file, see 3a | File chips with remove; optional goal box (`upload_goal_label`) |
| 5 | Reading (`progress_title`) | Show progress while papers are read | None needed (can leave); `progress_cancel` secondary | 12-step list (`step_*`) with status icons + words, elapsed seconds | n/a | `err_run_failed` + retry | When `facts_ready`: `progress_first_results` + button to Check facts |
| 6 | **CHECK FACTS** (`facts_title`) | Person confirms or corrects what was read, before conclusions | Per fact: `fact_confirm` / `fact_correct` / `fact_reject`; bottom `fact_done` | Skeleton | `facts_empty` + retake/add papers | Save failed -> `err_*` on the row, value kept so nothing is lost | Uncertain ones first under `facts_uncertain_header`, then others. Each fact: name, value, unit, date, status chip, `fact_show_source` (page + exact text). Counter `fact_remaining` |
| 7 | Questions (`questions_title`) | A few answers to focus the review | Answer then `questions_next`; last: `questions_submit` | Skeleton | `questions_none` -> skip straight to progress | `err_*` retry; answers kept locally | Max 5, one per screen, `questions_progress`. **First is always** "what do you want decided" (`questions_goal_first`). Every question has `questions_skip` and a "Why we ask" line (`why`); `questions_skip_all` always visible |
| 8 | Progress / early view (`analyzing_title`) | Keep person informed while the review runs | "See what we found so far" | Steps + elapsed | n/a | `err_run_failed` | Early view (facts, timeline, conflicts, gaps) under a fixed ribbon `review_running_label` + `review_running_note`; never styled like a final result |
| 9 | Result (`result_title`) | Simple understanding + what to ask | Read; `result_copy_questions`, `result_show_to_doctor` | Skeleton | Hide empty sections; if all empty show `section_empty` | `err_case_not_ready` -> back to progress | See 3b |
| 10 | Sources (sheet) | Prove where a point comes from | Tap "Where this comes from" | n/a | n/a | n/a | Bottom sheet: document name, page, exact text (`result_source_page`, `result_source_quote`). One tap from any item |
| 11 | Chat (`chat_title`) | Ask about the papers | Type + `chat_send` | `chat_thinking` | `chat_empty` | `err_*`; offline -> `chat_unavailable_offline` | Answer with sources link; if `refused`, show `chat_refused_note` (server text first); urgent in a chat reply opens the urgent screen |
| 12 | Share (`share_title`) | Give a doctor/family a read-only view | `share_create` | Spinner | Explanation `share_explain` first | `err_*` | Link + `share_copy`/`share_send`, expiry (`share_expires`, 24 h), `share_revoke` with confirm |
| 13 | Delete (dialog) | Remove everything | `delete_confirm_yes` (red, not default) | Spinner | n/a | `delete_failed` | `delete_done`, back to list; local cache and cached result removed too |
| 14 | Urgent (full screen) | Get the person to real help | `urgent_call_112`; `urgent_find_hospital` | n/a | n/a | n/a | See 3d |
| 15 | Settings (`settings_title`) | Language, text size, sign out | Choose language | n/a | n/a | n/a | See section 5 |

### 3a. Upload checks and rejected files
Checks happen on the phone first (type, size, page count) and again on the server. Limits: pdf/png/jpg only, 10 MB, 30 pages,
15 files per case.

| Problem | Message key | What the person can do |
|---|---|---|
| Wrong type | `err_unsupported_type` | Pick another file |
| Too big | `err_file_too_large` | Pick smaller / take a photo |
| Too many | `err_too_many_files` | Remove one first |
| Unsafe | `err_unsafe_file` | Pick another file (no details shown) |
| Not synthetic | `err_not_synthetic` | Stop; use test data only |
| Photo too blurry (`scan_quality: poor`) | `upload_poor_quality` + `upload_retake` | Retake in better light; may continue anyway |
| Read failed (`status: failed`) | `doc_status_failed` | Retake or remove |

A rejected file never blocks the others: the row shows `upload_rejected_title` + the specific message + `upload_rejected_other`,
the rest of the files stay. Removing an already-read file asks `upload_remove_confirm` (it starts a new record version).
Camera: ask permission only when "Take a photo" is first pressed, with `perm_camera_rationale`; if denied show
`perm_camera_denied` and keep gallery/PDF working. No notifications permission is requested (`perm_notifications_note`).

### 3b. Result screen layout
1. Urgent card first, if any (stays pinned, section 3d).
2. Ribbon if `completeness: incomplete` (3e) or case still running (`review_running_label`).
3. **Simple view** (default): one short card per non-empty section in this order: `attention`, `connections`, `changes`,
   `conflicts_missing`, (`possibilities` only if the server sent it), `next_steps` - each shows only its `summary`. Then
   **Questions to ask your doctor** (`top_questions`): each with text, "Why ask this" line (`why_ask`) and the `could_change` label.
4. "See details" (`result_details`) on each section expands its items (text, optional `detail`). Sources: a small
   "Where this comes from" link per item opens the Sources sheet (one tap).
5. Footer: screen note (server text, under `result_screen_note_title`), disclaimer (server text), Share, Chat, Delete.
`possibilities` is absent by default; if present it is the last-but-one card, titled `section_possibilities`, with no
diagnosis wording and never auto-expanded.

### 3c. Wording tests for every result string the app writes itself
Allowed: "your report shows", "this is missing", "ask your doctor", "preparation for your doctor". Not allowed anywhere:
"second opinion", "AI doctor", "you are safe/fine", a disease named as fact, "stop/start <medicine>", a specialist count.

### 3d. Urgent-care state
- Trigger: `urgent.active = true` on Case, Status, Result or Chat. Shown **at once**, full screen, above every other screen,
  including during reading/questions. Text = `urgent.message` verbatim (offline fallback: `fixed_texts.json` -> `urgent`).
- Title `urgent_title`, two large buttons: `urgent_call_112` (opens the dialler), `urgent_find_hospital` (opens maps search).
- The only other control is `urgent_continue` (smaller, below). It never says anything reassuring. After it, a pinned
  banner `urgent_banner_short` stays on every later screen of that case and on the result; tapping it reopens the full screen.
- Back button on the urgent screen: does not leave the app silently; it goes to the pinned-banner state only after the
  person pressed `urgent_continue`. TalkBack announces `a11y_urgent_alert` immediately.
- Case list shows `case_urgent_tag` on that case.

### 3e. Incomplete or failed
State `incomplete`: Result opens with a ribbon `result_incomplete_title` + `result_incomplete_body`/server `incomplete` text and a
visible `result_retry`. Parts that exist are shown but never styled as final; no "ready" tick; sharing is allowed only after a
confirm that repeats the incomplete warning. State `failed`: no result, `err_run_failed` + retry. Retry calls
`POST /retry`, goes back to the progress screen (`result_retrying`), and keeps the confirmed facts and answers.

## 4. Waiting, errors, offline

| Situation | What the person sees | Action |
|---|---|---|
| Slow (>`deadline` estimate or `elapsed_s` high) | Steps keep moving; after ~2 min extra line `progress_slow` | Wait or leave; no scary wording |
| Timeout of a request | `err_timeout` | Retry (same request is safe) |
| 429 / `rate_limited` | `err_rate_limited` with `retry_after_s` counting down | Button re-enables when done |
| No network, nothing cached | `err_no_network` | Retry |
| No network, cached data | Banner `state_offline_banner`; case list and last result open from the phone copy with `result_cached_label` + `result_cached_note`; chat, upload, share, retry disabled with reason | Reconnect; banner `state_back_online` then refresh |
| 401 | `err_unauthorized` -> sign-in, return to the same screen | Sign in |
| 404 on a case | `err_forbidden_not_found`, remove it from the local list | Back to list |
| `budget_exhausted`, `run_failed`, `case_not_ready`, `validation` | Matching `err_*` | Retry or back |
Cache rules: results and facts cached encrypted, excluded from backup, cleared on sign-out (`signout_confirm`) and on delete.
Urgent flag is cached with the case so it still shows offline.

## 5. Restart, back button, language

### Back button and restart
| Moment | Back does | After app restart / process death |
|---|---|---|
| Upload with files added | Asks nothing; files already uploaded stay in the case | Case reopens at Upload with its files list |
| Reading / progress | Leaves to case list; the review keeps running on the server | Case list -> open case -> resumes at the right screen from `state` |
| Check facts | Saves each decision immediately; back leaves to list | Reopens at Check facts, decided facts stay decided |
| Questions | Back = previous question; answers typed so far kept in the draft | Reopens at the first unanswered question; skipped ones stay skipped |
| Result | Back to case list; expanded/collapsed state is not kept | Opens the result (cached if offline) at the top |
| Urgent | See 3d | Urgent screen shows again on open until `urgent_continue` pressed for the case |
| Dialogs (delete, share revoke) | Cancel | Dialog is not restored; nothing was changed |
Screen to open is always decided by server `state`: `created`->Upload, `reading`->Reading, `facts_ready`->Check facts (with ribbon),
`awaiting_answers`->Questions, `analyzing`->Progress, `complete`/`incomplete`->Result, `failed`->error + retry. `state_restored` may be
shown once. Unsent drafts (answers, goal text, chat text) are kept locally and cleared on sign-out.

### Language
Three choices in Settings and on first launch: English, Hindi, Hinglish (`language_*`; each shown in its own style so the
person can find theirs: "English / हिन्दी / Hinglish"). Default from the phone language, Hindi phones -> Hindi.
Switching changes app labels at once. Server text of an existing case stays in the case language; offer `language_rerun`
and explain with `language_switch_note`. Medicine and lab names are shown as written in the paper, never translated.
Numbers, units and dates stay as written. Hinglish uses everyday text-message spelling.

## 6. Large text and screen reader
- Support system font scale to 200% and an in-app `settings_text_size` (normal / large / extra large); no text in images,
  no fixed-height rows; buttons min 48 dp tall, 8 dp apart; body text 18 sp or more by default.
- Contrast at least 4.5:1; status is never colour only (chip has words: `fact_status_*`, `step_status_*`).
- Hindi (Devanagari) needs extra line height (about 1.4) and a font with full matras; test every screen in Hindi at 200%.
- TalkBack: one logical order per screen (title, urgent first, main content, main button); every icon button has a content
  description (`a11y_*`); progress read as `a11y_progress`; step changes announced politely, urgent announced assertively;
  expanders say expanded/collapsed (`a11y_expand`/`a11y_collapse`); facts read as "name, value, unit, status".
- Do not rely on gestures only; no time-limited actions; no auto-advancing screens.
- Avoid jargon and abbreviations in the app's own words; if a medical term must appear, it comes from the paper and has a
  short plain explanation from the server's text.

## 7. Open questions for the Chief Supervisor
1. API gap: no endpoint lists the language of past results for "re-run in another language" (`POST /analyze` takes no language). Needs contract change or decision to skip.
2. API gap: `Status` has no per-document progress; the upload screen uses `Document.status` polling.
3. Doctor and native-speaker review of all strings and urgent wording is still pending.
