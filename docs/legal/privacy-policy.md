# Rohini AI: Privacy Policy (DRAFT for publishing)

> **Read this first.** This draft is written only from what the code and the project documents show. Every statement a
> lawyer must check is marked **[LAWYER REVIEW]**. Every fact nobody has confirmed is marked **[TO CONFIRM]**. Do not
> publish it until both kinds of marks are resolved and removed. Host the final text on any free page host (for
> example GitHub Pages) and give that public address to Google Play as the privacy-policy URL.

_Last updated: 16 November 2026_
_Who is responsible for your data (data fiduciary / controller): Akshat Gupta (Rohini AI), Whitefield, Bengaluru, Karnataka, India._
_Contact for privacy questions and complaints (grievance officer): Akshat Gupta, ai.rohinicorp@gmail.com._ **[LAWYER REVIEW]**

## What Rohini AI is

Rohini AI (app id `ai.rohini.app`) is an app that helps you understand your own medical records and prepare questions
for a qualified doctor. It is not a doctor, does not diagnose, prescribe or treat, and is not an emergency service.

## What we collect

- **Account details:** your email address and a password (the password is handled by our sign-in service and is not
  readable by us), and the name you choose to show.
- **Health records you add:** documents (such as PDF reports) and photos (such as pictures of a report, a
  prescription or an X-ray) that you upload, and the notes, questions and profile details (for example age) you type
  into a case. You may add records about family members; add them only if you are allowed to.
- **Results we create for you:** the case, the AI-prepared summary and report, chat messages, and your question lists.
- **Usage and technical records:** counts and codes about what the service did (for example that an analysis ran, how
  long it took, how many credits it used). The service logs are designed to hold codes and counts, not medical
  content. The app itself has no analytics or crash-reporting tool. Google Play may show us anonymous crash
  and performance reports (Android vitals) if you have allowed that on your phone.
- **Credits:** a record of the credits you were given and used.

We do not ask for your location, contacts or microphone. The app asks only for internet access, to show Google Play
billing, and (if you turn them on) notifications. When you add a photo, you pick it with your phone's own camera or
gallery screen.

## Why we use it

To run your account, read your documents, prepare the summary and report you asked for, keep your cases available to
you, prevent misuse, and keep the service working and safe. We do not sell your data, and we do not use it for
advertising. **[LAWYER REVIEW]**

## Who processes it

- **A database and file-storage service (Supabase)** holds your account, your cases and your uploaded files in private
  storage. Records are not shown to other users. You choose whether to send a case to a clinic. Region: Tokyo, Japan. **[LAWYER REVIEW: wording; operator and service-provider access to be described]**
- **A server host (Render)** runs our backend, which processes your requests. Region: Singapore.
- **A workflow service (n8n Cloud)** coordinates the steps of an analysis. It does not hold your documents or any AI
  provider key. **[TO CONFIRM: what content passes through it and where it is retained]**
- **An AI model provider** reads text taken from your documents to prepare the report. Before text is sent, we try to remove names and
  contact details. This may not catch everything, so please do not type names or phone numbers into notes. The original uploaded PDF or photo file is not sent to the provider as a file; only
  extracted text segments are. **[TO CONFIRM: provider(s) in use, their retention and training terms, whether
  zero-data-retention is in force; the project records say it is not yet held]** **[LAWYER REVIEW]**

These services may process data outside India. Japan and Singapore for our database and server; **[TO CONFIRM: the country of the AI provider and n8n Cloud]** **[LAWYER REVIEW: cross-border transfer
under the Digital Personal Data Protection Act, 2023 and its Rules]**

## Important limit today

The project's own records state that the service is, for now, tested with fictional data only and that real patient
data must not be used until safety, legal and provider checks are complete. **[LAWYER REVIEW; TO CONFIRM: what the
public wording must say at launch]**

## How long we keep it

Your data is kept while your account exists. You can delete a single case in the app (this removes its files and case
records) or delete your whole account (see below). Backups age out on the schedule of our database service.
**Backups are kept for about 30 days. **[TO CONFIRM: that Supabase's plan really keeps backups for 30 days; how long anonymous credit and audit records are kept]****

## Security

Files are in private storage and opened only through short-lived links. Access to each person's records is enforced
in the database. Connections use HTTPS. The app keeps your sign-in in its private storage and hides health screens
from screenshots and the recent-apps preview. No system is perfectly secure.

## Your choices and rights

You can see and correct your details in the app, delete cases, and delete your account. To ask anything about your
data, or to complain, write to the contact above. **[LAWYER REVIEW: rights, response times and grievance process
required by law]**

## Deleting your account and data

Use **Settings → Delete my account** in the app, or follow the public instructions in `account-deletion.md`
(published at **[TO CONFIRM: URL of the published deletion page]**). 

## Children

The app is not meant for children under 18 to use on their own. A parent or guardian may add a child's records.
**[LAWYER REVIEW; TO CONFIRM: target-audience answer in Play Console]**

## Changes

If we change this policy we will update the date above and, for material changes, tell you in the app.

## Contact

Akshat Gupta (Rohini AI), Whitefield, Bengaluru, Karnataka, India
Email: ai.rohinicorp@gmail.com
