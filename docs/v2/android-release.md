# Android release: Rohini AI 2.0 (Capacitor shell in `mobile/`)

Application id `ai.rohini.app`, version **2.0.0 (versionCode 16)**, minSdk 24, target/compile SDK 36.
Single source for the version: `mobile/android/variables.gradle`.

## READ FIRST: placeholder artifacts are NOT releasable

The AAB and APK used to prove the build were made with **placeholder** addresses
(`https://api.example.invalid`, `https://example.invalid`) and a **fake anon key**. They cannot sign anyone in or reach any
backend, and the AAB is **unsigned**. Never upload them to Google Play or hand them to patients. A releasable build needs
the real three addresses/keys below and your own upload key. The debug APK is debuggable and not secure-flagged; it is for
a developer's own device only.

## What the shell does (verified in the built manifest)
- Permissions: `INTERNET` and `ACCESS_COARSE_LOCATION` (plus `ACCESS_NETWORK_STATE`, `WAKE_LOCK`, FCM `RECEIVE` merged
  in by the Firebase library). Approximate location is for "Doctors near you" (a 10 km search); it is asked for only
  when the person opens that screen, sent once with that search and never stored. `MainActivity` replaces only the
  WebView's location prompt so it asks for approximate location alone (Capacitor's default asks for precise as well,
  which fails on Android 11 and older when only approximate is declared) and only for the app's own pages. Precise
  location, notifications and billing permissions stay removed in the manifest (`tools:node="remove"`).
- **Play Console before release**: Data safety must now declare *Location > Approximate location*, collected, not
  shared, processed ephemerally, optional, for *App functionality*. Without location the screen offers a city list. Photos/PDFs use the system picker and the system camera app (no CAMERA permission).
- https only: `usesCleartextTraffic=false`, `network_security_config.xml` has no cleartext, `allowMixedContent=false`.
- No backup: `allowBackup=false`, data-extraction rules exclude everything.
- WebView debugging only in debuggable builds; a release build is never debuggable and sets `FLAG_SECURE` (no screenshots).
- Release build uses R8 and resource shrinking.
- Dark colour `#070D0C` for the splash, window background, status-bar config and launcher-icon background.

## Sign-in return path (Google via Supabase, inside the app)
Already implemented (`frontend/src/features/auth/google-auth.ts`, `frontend/src/v2/auth/auth.tsx`,
`MainActivity.deliverAuthLink`): with `NEXT_PUBLIC_TARGET=app` the app asks Supabase for the Google URL with
`redirectTo = ai.rohini.app://auth/callback` (`skipBrowserRedirect`), opens it in the phone's browser (Google blocks
embedded WebViews), and Android returns to the app through the intent filter `scheme=ai.rohini.app host=auth` (already in
`AndroidManifest.xml`). The page then calls `exchangeCodeForSession(code)`. **No manifest change is needed.**

What you must configure:
1. **Supabase Dashboard, Authentication, URL Configuration, Redirect URLs**: add exactly `ai.rohini.app://auth/callback`
   (keep your website URLs too). Site URL stays your website.
2. **Supabase, Authentication, Providers, Google**: enabled, with your Google client id and secret.
3. **Google Cloud Console, APIs & Services, Credentials, your OAuth *Web application* client**: Authorised redirect URI =
   `https://<your-project-ref>.supabase.co/auth/v1/callback` (shown on the Supabase provider page). The custom scheme is
   **not** added in Google, only Supabase's https callback. No Android-type OAuth client is needed.
4. **OAuth consent screen**: publish it (not "Testing"), with app name, support email, privacy policy URL, authorised domain.
5. **Backend CORS** (Render `ADVISORAI_CORS_ORIGINS`): include `https://localhost` (the app's own origin). No `*`.

## Build commands for the REAL release

Prerequisites: JDK 21, Node 22, Android SDK with `platforms;android-36`, `build-tools;35.0.0` (or newer), `platform-tools`.
Use only the **public anon key** (the build refuses a service-role/secret key and non-https addresses).

### Upload key (once; keep outside git, back it up twice)
    keytool -genkeypair -v -keystore ~/rohini-keys/rohini-upload.jks -alias rohini-upload -keyalg RSA -keysize 2048 -validity 10000

Create `mobile/android/keystore.properties` (git-ignored) with:

    storeFile=/home/YOU/rohini-keys/rohini-upload.jks
    storePassword=...
    keyAlias=rohini-upload
    keyPassword=...

### Linux / macOS
    export JAVA_HOME=/path/to/jdk-21
    export ANDROID_HOME=$HOME/Android/Sdk
    export AGENT_JENNY_API_URL=https://<real-backend>
    export AGENT_JENNY_SUPABASE_URL=https://<project-ref>.supabase.co
    export AGENT_JENNY_SUPABASE_ANON_KEY=<public anon key>
    (cd frontend && npm ci) && cd mobile && npm ci
    npm run check
    npm run bundle:release      # check + build:web + cap sync, then gradlew bundleRelease signed with keystore.properties
    # output: mobile/android/app/build/outputs/bundle/release/app-release.aab

Linux notes: `gradlew` is committed without the executable bit, so `scripts/release.mjs` (which runs `./gradlew`) needs
`chmod +x mobile/android/gradlew` first. `next/font/google` downloads fonts during the build, so the build machine needs
access to fonts.googleapis.com (behind a proxy set `NODE_USE_ENV_PROXY=1` and `NODE_EXTRA_CA_CERTS`).

### Windows (PowerShell)
    $env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-21..."; $env:Path = "$env:JAVA_HOME\bin;$env:Path"
    $env:AGENT_JENNY_API_URL = "https://<real-backend>"
    $env:AGENT_JENNY_SUPABASE_URL = "https://<project-ref>.supabase.co"
    $env:AGENT_JENNY_SUPABASE_ANON_KEY = "<public anon key>"
    cd frontend; npm ci; cd ..\mobile; npm ci
    npm run check
    npm run bundle:release
    npm run apk:release         # optional signed APK to test on your own phone

### Verify before upload
    java -jar bundletool.jar validate --bundle app-release.aab
    java -jar bundletool.jar dump manifest --bundle app-release.aab     # applicationId, versionCode 16+, permissions
    jarsigner -verify -verbose -certs app-release.aab                   # must show YOUR upload certificate
    unzip -p app-release.aab base/assets/public/index.html | grep -c example.invalid   # must be 0

## Version rule
`appVersionCode` must be strictly higher than anything ever uploaded to Play, including rejected or internal-track uploads
(this release: 16; next upload 17, 18, ...). `appVersionName` is the user-facing text (2.0.0). Edit only
`mobile/android/variables.gradle`.

## Play Console checklist (the items that matter)
- **App signing**: enrol in Play App Signing; upload the AAB signed with your upload key; keep the upload key backed up.
- **Target API**: 36 (meets the current requirement; re-check the Play Console notice before each release).
- **Data safety form**: declare health information (symptoms, reports, uploaded medical records), personal info (name and
  email via Google sign-in), photos and files (uploads), and diagnostics if the backend logs them; data is encrypted in
  transit; users can request deletion (in-app deletion exists under Settings; Play also needs a public deletion URL).
- **Health apps declaration** (Policy, App content): declare it is a health-information app that is not a medical device
  and not for diagnosis; keep the in-app disclaimers consistent with the store listing.
- **Privacy policy URL**, account-deletion URL, content rating questionnaire, target audience (not directed to children),
  ads declaration (none).
- **Payments**: the shell still compiles Google Play Billing code but its permission is removed and the 2.0 screens do not
  call it. Digital credits sold inside an app on Play generally must use Play Billing. Decide before release; do not ship
  an external payment window.
- Use the internal testing track first; give Play review a test Google account and testing notes.
- Listing assets (icon 512, feature graphic, screenshots) are not produced here.

## Observations for the owner
- The static export packs every route of the frontend, including `/admin/*`, `/design-preview` and marketing pages. They
  contain no secrets, but consider excluding them from the `app` target.
- Launcher/splash vector art was not redrawn; only palette colours were updated (`#070D0C`).
- Push (FCM) code stays compiled but is inactive without `google-services.json` (never commit it).
