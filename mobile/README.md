# Agent Jenny – Android app (Capacitor)

The app is a thin Android shell. It opens your hosted web app (remote URL mode).
Your server address is **not in git**. You give it through one setting.

## What you need once
- Node 20 or newer
- Android Studio (it brings the Android SDK and the emulator)
- Java 17 (Android Studio includes it)

## 1. Install
Open PowerShell in the `mobile` folder:

    npm install

## 2. Set your server address (https only)
In the same PowerShell window:

    $env:AGENT_JENNY_SERVER_URL = "https://your-app-host.example"

You must set it again in every new window. Any `http://` address is refused.

## 3. Sync
    npm run sync

This checks the config, then copies it into the Android project.
Run it again whenever you change the address or `capacitor.config.ts`.

## 4. Run on the emulator or a phone
- Emulator: in Android Studio open **Device Manager** and start a device.
- Phone: turn on **Developer options** and **USB debugging**, then plug it in.

Then run:

    npm run run:android

Pick your device when asked. (Or run `npm run open` and press the green Run button in Android Studio.)

## 5. Build a debug APK
    npm run apk:debug

The file is here:
`android\app\build\outputs\apk\debug\app-debug.apk`

Copy it to a phone and open it, or install it with `adb install app-debug.apk`.
If Gradle says it cannot find the SDK, create `android\local.properties` with
`sdk.dir=C:\Users\YOU\AppData\Local\Android\Sdk` (this file is ignored by git).

## Behaviour
- Only your server host loads inside the app. Every other link opens in the phone's browser.
- Back goes back in history. It exits the app only when there is no page to go back to.
- WebView debugging is on in debug builds and off in release builds.

## Change the app id
The placeholder is `com.example.agentjenny`. Set it in `capacitor.config.ts` (`APP_ID`),
then make `namespace` and `applicationId` in `android/app/build.gradle` match, and move the
folder `android/app/src/main/java/com/example/agentjenny` plus the `package` line in `MainActivity.java`.
`npm run check` fails if the config and Gradle ids differ.

## Safety check
`npm run check` fails if it finds an `http://` URL, a hard-coded server address, or a key or
signing password in the config. It runs on every `sync`. Never commit `.jks`, `.keystore`,
`keystore.properties` or `.env` (all ignored).
