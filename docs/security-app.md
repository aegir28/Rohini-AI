# Security of the Android app

## Screenshots are allowed (decision of the owner, versionCode 17)
`MainActivity` no longer sets Android `FLAG_SECURE`: screenshots and screen recording work in every build and the recent-apps
preview shows the last screen. Anyone who can unlock the phone can capture health records on screen. The text below describes
the earlier, stricter behaviour and is kept for the record.

## (Earlier) Screens were secure (Android `FLAG_SECURE`)
`MainActivity` set `FLAG_SECURE` on the window before anything was drawn. Effect: screenshots and screen recording were
blocked and the recent-apps preview was blank. It covers **every** screen, including sign-in and the information pages,
because they share one window; this is deliberately stricter than "only the health screens" (nothing to forget). Not
proven on a real phone yet: see `docs/app-test-checklist.md`.

## Where the sign-in session is kept
The Supabase session (access and refresh token) is kept by the Supabase library in the WebView's `localStorage`, inside the
app's **private** folder. Other apps cannot read it, it is not copied by Google backup or phone-to-phone transfer
(`allowBackup=false`, `data_extraction_rules.xml`), and WebView debugging is off in release builds.

**Not Keystore-backed.** A Keystore plugin (for example `@aparajita/capacitor-secure-storage`) would encrypt the tokens with a
hardware-backed key. It was **not** added: it needs the frontend to import the native plugin and a custom storage adapter
for the Supabase client, and cannot be verified here without a phone. **Risk that remains:** on a rooted phone, or with
malware that has root, the tokens can be read from the app's folder. A stolen refresh token lets someone use the account
until the person signs out everywhere or deletes the account. Mitigations in place: short access-token life (Supabase
setting), sign-out, account deletion, secure window. Planned fix: add the plugin and adapter, then test sign-in, restart and
sign-out on a real phone. [TO DECIDE before wide release]

## Network
https only (`usesCleartextTraffic=false`, `network_security_config.xml` with no cleartext and only system certificate
authorities). The page's Content-Security-Policy (a `<meta>` tag) allows connections only to the configured backend and
Supabase. Links to other sites open in the phone's browser.

## Permissions (merged manifest of the release build)
| Permission | Reason |
| --- | --- |
| `android.permission.INTERNET` | Talk to the backend and to sign-in. The only permission the app asks for. |
| `ai.rohini.app.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` | Added automatically by AndroidX so that only this app can message its own receivers. Not shown to the user. |

Not requested, on purpose: camera (the system camera app takes the photo and hands the file back), storage and photos (the
system picker hands over only the file the person chose), microphone, location, contacts, notifications.
`<queries>` lists the camera intent so Android 11+ lets the app find the camera app (this is not a permission).

## Other
- `allowBackup=false`: no cloud backup of app data. `WebView.setWebContentsDebuggingEnabled` is off unless the build is a debug build.
- Release build is shrunk and obfuscated with R8 (`proguard-rules.pro` keeps what Capacitor needs by name). **Not run on a phone yet**: R8 can break reflection, so the first release build must be tested (checklist).
- No keys in git: the build check (`npm run check` in `mobile/`) fails if a keystore, `keystore.properties` or a password literal is tracked.
