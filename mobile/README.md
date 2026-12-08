# Rohini AI: the Android app

The app carries its own screens inside it. There is **no website to host**. The app talks only to your backend
(the FastAPI server) and to Supabase for sign-in.

## What you need once
- Android Studio (it brings the Android SDK and the emulator)
- **Java 21** (Java 25 does not work with this Gradle). In PowerShell: `winget install EclipseAdoptium.Temurin.21.JDK`
- Node 22 LTS

## Every time you open a new PowerShell window
Set these (use your real addresses; they are not stored in git):

    $env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-21.0.12.101-hotspot"
    $env:Path = "$env:JAVA_HOME\bin;$env:Path"
    $env:AGENT_JENNY_API_URL = "https://your-backend.example"
    $env:AGENT_JENNY_SUPABASE_URL = "https://your-project.supabase.co"
    $env:AGENT_JENNY_SUPABASE_ANON_KEY = "the public anon key"

Only the **public** anon key. The build refuses a secret key and any address that is not `https://`.

## One time: tell the backend about the app
The app's screens are served from `https://localhost` inside the phone. Add that to the backend's allowed origins
(Render setting `ADVISORAI_CORS_ORIGINS`, comma-separated, for example `https://localhost`). No `*`.

## Manual steps only you can do
Code cannot do these. Do them once before the first real release.

1. **Firebase push (`google-services.json`).** In the Firebase console create (or open) the project, add an Android app
   with the app id from `capacitor.config.ts`, download `google-services.json`, and put it at
   `mobile/android/app/google-services.json`. It is not secret, but it is specific to your Firebase project, so do not commit someone else's. Without it the app builds, but push notifications stay off.
2. **Render: allow the app's address.** In the Render dashboard open the backend service → Environment and set
   `ADVISORAI_CORS_ORIGINS=https://localhost` (if the variable already lists other origins, add it, comma-separated; never `*`).
   Then redeploy. Without it the app cannot reach the backend.
3. **Release signing.** Create the upload keystore and `mobile/android/keystore.properties` as described in
   [RELEASE.md](RELEASE.md), keep the keystore and both passwords in a password manager, and enrol in Play App Signing.
   Never commit the keystore or the properties file.

## First run
    cd mobile
    npm install
    npm run sync        # builds the screens, checks the config, copies them into the Android project
    npm run run:android # pick the emulator or your phone

If Gradle says it cannot find the SDK, create `android\local.properties` with
`sdk.dir=C:\\Users\\YOU\\AppData\\Local\\Android\\Sdk` (git ignores it).

## Change the screens, then run again
Edit the code in `frontend/`, then `npm run sync` and `npm run run:android` again. For quick checks of a screen
without the phone, `npm run dev` in `frontend/` still works.

## Build a debug APK
    npm run apk:debug

The file is `android\app\build\outputs\apk\debug\app-debug.apk`.

## How it works (short)
- `frontend/` is built with `NEXT_PUBLIC_TARGET=app` into plain files (`frontend/out`). The case pages are built once
  under `/cases/_/...` and the real case id travels after the question mark (`?id=...`).
- Capacitor copies those files into the Android project.
- Back goes back in history and exits only from the first screen. Links to other sites open in the phone's browser.
- Debugging of the WebView is off. Cleartext (http) traffic is off.

## Change the app id
The placeholder is `ai.rohini.app`. Set it in `capacitor.config.ts` (`APP_ID`), then make `namespace` and
`applicationId` in `android/app/build.gradle` match, and move the folder
`android/app/src/main/java/ai/rohini/app` plus the `package` line in `MainActivity.java`.
`npm run check` fails if the ids differ.

## Safety check
`npm run check` fails on an `http://` address, a remote `server.url`, a hard-coded key or password, or a wrong app id.
It runs on every `sync`. Never commit `.jks`, `.keystore`, `keystore.properties` or `.env`.

## Known gaps (next steps)
- **Google sign-in** opens in the phone's browser and returns through `ai.rohini.app://auth/callback`; add that link to
  Supabase's redirect URLs (see `docs/auth-app.md`).
- **Buying credits** uses the website's payment window, which is not allowed inside a Play Store app. Google Play
  Billing replaces it before release.
- Account deletion inside the app, a privacy policy page and the Play Console forms come before release.
