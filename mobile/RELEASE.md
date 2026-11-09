# Making a release for Google Play (simple steps, Windows PowerShell)

Google Play wants every update signed with the **same key**. That key is yours. **If you lose it you may not be able to
update the app.** (Play App Signing lets Google keep the real signing key and lets you reset a lost *upload* key, but
do not count on it: back it up.) Never put the key or its passwords in git, in chat, or in an email.

## 1. Make your upload key (once)

Open PowerShell and run:

    $env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-21.0.12.101-hotspot"
    $env:Path = "$env:JAVA_HOME\bin;$env:Path"
    mkdir "$env:USERPROFILE\rohini-keys"
    keytool -genkeypair -v -keystore "$env:USERPROFILE\rohini-keys\rohini-upload.jks" -alias rohini-upload -keyalg RSA -keysize 2048 -validity 10000

`keytool` asks you for:
- a **keystore password** (make a long one and keep it in a password manager)
- your name, organisation, city and country (these only go into the key's certificate)
- a **key password** (you may press Enter to use the same as the keystore password)

The folder `rohini-keys` is **outside the git folder on purpose**.

## 2. Back it up in two places (do this now)

Copy `rohini-upload.jks` to **two different places**, for example a USB stick kept at home and a private cloud drive that
has two-step login. Store the passwords in your password manager, **not** next to the file.

## 3. Tell the build where the key is

Create the file `mobile\android\keystore.properties` (git ignores it) with exactly these four lines, with your values.
Use forward slashes in the path:

    storeFile=C:/Users/YOU/rohini-keys/rohini-upload.jks
    storePassword=YOUR_KEYSTORE_PASSWORD
    keyAlias=rohini-upload
    keyPassword=YOUR_KEY_PASSWORD

## 4. Build

Set the three public addresses (same as in `README.md`) and Java, then:

    cd mobile
    npm install
    npm run bundle:release     # the file to upload to Google Play (.aab)
    npm run apk:release        # a signed .apk you can install on your own phone to test

If `keystore.properties` is missing, both commands stop and tell you so.

Files appear here:
- `android\app\build\outputs\bundle\release\app-release.aab`
- `android\app\build\outputs\apk\release\app-release.apk`

## 5. Version number

Change it in **one** place: `mobile/android/variables.gradle` (`appVersionCode` and `appVersionName`).
`appVersionCode` must be **higher than the last one you uploaded** to Google Play (1, 2, 3, ...). `appVersionName` is the
text people see (for example `1.0.1`).

## 6. Upload

In Play Console: your app → Testing → Closed testing → Create release → upload the `.aab`. Choose **Play App Signing**
when asked. See `docs/app-release-checklist.md` for the full list.

## What the build already does for you
- Shrinks and hides the code (R8) and removes unused resources.
- No backup of app data, no http traffic, https only.
- Target Android version 36 (API 36): Google Play requires new apps and updates to target the newest release (API 36
  from 31 August 2026). This rule changes every year; check the notice in Play Console before each release.

## Release notes

### 1.0.7 (versionCode 8)
- **Simpler app, like a chat app:** the finished review is a short result and the top questions for the doctor, inside the
  case conversation. Nothing else is on it (no buttons, no folds, no findings list).
- **Fewer screens:** the separate result, all-questions, second-opinion, analysis (6 screens), print, upload, cases-list and
  new-case screens are removed. What is left: Home (new case), the case conversation, the case's reports, Profile.
- The case title and the case code line no longer repeat at the top of the conversation; rename is under "More about this case".
- The "questions left" line shows only when 3 or fewer are left.

### 1.0.6 (versionCode 7)
- **Short result:** the Result screen opens with 4 to 8 plain lines (the case in one sentence, the main problems, what the
  review team found, results that need attention, the medicines, what doctors usually consider, what to do next), then the
  top questions. Everything else (all questions, share with a doctor, the full report) is behind one closed "More details".
- **No download / PDF:** the Download button, "Save PDF", the report menu and the "Save your report as a PDF" line in the
  credits list are gone.
- Better questions (server side, no app change needed): "I took these medicines but it has lasted N days, why is it not
  improving?", "all tests are normal but it is still there", and a question about an injection on the record.

### 1.0.3 (versionCode 4)
- **Left pane back:** a permanent left sidebar on tablets (new case, history by date, credits, Settings) and a menu drawer
  on phones. Home is the greeting and one box, like a chat app.
- **Re-analyse** is a visible button on the Result screen.
- **Debug builds only:** screenshots are allowed (`FLAG_SECURE` is skipped when the app is debuggable). Release builds
  are unchanged and stay secure.
- Google Play Billing code is unchanged and still OFF unless built with `ROHINI_GOOGLE_BILLING=1`.

### 1.0.2 (versionCode 3)
- **Save as PDF** opens inside the app (no browser, no new sign-in, the app stays dark). Android's own print dialog then
  saves a real PDF or shares it. `FLAG_SECURE` is unchanged. No new plugin and no new permission (a small bridge in
  `MainActivity.java`, `RohiniNative.printPage`).
- **Case screen:** the *Questions* and *Second opinion* icons open their own pages (they used to send you back to the
  report section).
- **Speed:** fewer database round trips per analysis stage and all specialists allowed in one parallel batch
  (`registry/orchestration.yaml`, `render.yaml`); no step, check or model was removed.
- Play "What's new" text: `docs/launch/play-store-listing.md`.

### 1.0.1 (versionCode 2)
- Hindi/English fixes and release preparation.
