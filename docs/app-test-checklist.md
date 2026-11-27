# Test on a real phone (do this before any Play upload)

Nothing below was run on a phone by me. Use a **test account** and **fictional documents** only. Install the signed test APK
(`npm run apk:release` in `mobile/`, see `mobile/RELEASE.md`) so you test the same shrunk build Google Play will get.

Tick each line. Write down what went wrong, with the phone model and Android version.

## Already checked on an Android 17 emulator (not a real phone)
Run against the signed, shrunk (R8) release build and a debug build with the built-in sample data (no real backend):
- Starts without a crash; dark start; secure window (screenshots blank, `FLAG_SECURE` confirmed).
- Landing, sign-up, sign-in screens (Google button only, no email or password box); sign-up links to the privacy notice and terms open, and the in-page Back button returns.
- Signed-in home, drawer, case page, new-chat flow with the safety check, Settings, About and privacy pages, Delete my account
  screen (button stays off until DELETE is typed; "Keep my account" works; the sample-data delete signs out).
- Back button: closes the drawer first, closes a pop-up first, then goes back, then leaves the app.
- Keyboard: the message box stays above it. Draft text survives killing the app.
- Upload: the system file picker opens, a photo attaches, a 22 MB file gets the calm "larger than 20 MB" message, and "Take a photo"
  opens the camera app and returns the picture with no permission prompt.
- Offline banner appears and disappears (by event). 1.5x system font size scales text without a crash.
- Credits show "Included" and the "coming soon" window; no price or payment text.
- Touch targets measured on those screens: all buttons are 48 dp or more.
NOT checked: signing in against your real backend, real analysis, the "Starting up" retry against a sleeping Render server,
the real network drop during an upload, account deletion against the real database.

## 1. Start and sign in
- [ ] App opens on a dark screen, no white flash. Status bar and navigation bar are dark with light icons.
- [ ] Tap Continue with Google, pick a Google test account in the phone's browser; you come back to the app (consent, then home). Sign out, sign in again.
- [ ] The sign-in and sign-up screens show no email box, no password box and no "Forgot password".
- [ ] Close the app completely (swipe away), open again: still signed in.
- [ ] Switch to airplane mode, open the app: a calm message, no raw error. Turn it back on: it recovers by itself.
- [ ] First start after the backend slept (wait 20 minutes idle): you see "Starting up, please wait", then the app loads by itself.

## 2. Uploads (the three ways)
- [ ] **PDF from Files:** attach a PDF (Attach button, then pick it from Files / Downloads). It shows as attached and uploads.
- [ ] **Photo from gallery:** attach a JPG or PNG from the gallery/photos picker.
- [ ] **Photo from camera:** tap **Take a photo**; the camera app opens; take a picture; it comes back attached. (No permission pop-up is expected.)
- [ ] A file over 20 MB: a calm message saying it was skipped, nothing crashes.
- [ ] A wrong type (for example a .docx or .zip): a calm message saying it was skipped.
- [ ] Turn on airplane mode in the middle of an upload: calm message, you can try again; nothing is lost silently.

## 3. Typing and keyboard
- [ ] Open a chat and tap the message box: the keyboard opens and the box stays **visible above** the keyboard.
- [ ] Type a long message, press Home, come back after a minute: the text is still there. Kill the app, reopen: the text is still there.
- [ ] Turn the phone sideways (if you allow it) and back: nothing is lost.

## 4. Back button
- [ ] Open the menu drawer, press Back: only the drawer closes.
- [ ] Open the "Delete my account" screen (Settings), press Back: goes back, account is NOT deleted.
- [ ] Open any pop-up window, press Back: the pop-up closes, the screen stays.
- [ ] On the first screen with nothing open, Back leaves the app.

## 5. Look and feel
- [ ] Phone Settings → Display → **Font size: largest**. The app text gets bigger and nothing is cut off or overlapping.
- [ ] Every button is easy to hit with a thumb (nothing tiny).
- [ ] Take a screenshot inside the app: the phone says it is not allowed, or the picture is blank. Open the recent-apps list: the preview is blank.

## 6. Settings, legal, deletion, credits
- [ ] Settings → **About and privacy**: each page opens and has a Back button.
- [ ] Sign-up screen: the privacy notice and terms links open and come back.
- [ ] Credits show **Included** or **Coming soon**. There is **no** price, no "Add credits", no payment window anywhere.
- [ ] On a throwaway account: Settings → **Delete my account**: type DELETE, confirm. You are signed out. Signing in again fails.
      (Check in Supabase that the files and rows are gone: see `docs/account-deletion-plan.md`. The migration must be applied first.)

## 7. The release build itself
- [ ] No crash anywhere in the above. (R8 shrinking can break things that only fail on a phone. If something works in the debug build
      but not here, note the screen.)
- [ ] `adb shell dumpsys package ai.rohini.app` lists exactly these requested permissions and no others: INTERNET, com.android.vending.BILLING, POST_NOTIFICATIONS, ACCESS_COARSE_LOCATION, ACCESS_FINE_LOCATION (plus the AndroidX DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION). Location and notifications are asked only when you use Nearby or turn notices on.
