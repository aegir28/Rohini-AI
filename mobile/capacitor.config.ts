import type { CapacitorConfig } from "@capacitor/cli";

// The ONE place for the app id. Also update android/app/build.gradle (npm run check tells you).
const APP_ID = "ai.rohini.app";
const APP_NAME = "Rohini AI";

// The app carries its own screens: `npm run sync` builds them (frontend, NEXT_PUBLIC_TARGET=app) into frontend/out and
// copies them into the Android project. There is no website to host and no server address in this file; the app talks
// only to your backend, whose https address is given at build time (see scripts/build-web.mjs).
const config: CapacitorConfig = {
  appId: APP_ID,
  appName: APP_NAME,
  webDir: "../frontend/out",
  server: {
    // The app's own files are served from https://localhost inside the phone. List that origin in the backend's
    // ADVISORAI_CORS_ORIGINS. Every link to another site opens in the phone's browser, never in the app.
    androidScheme: "https",
    cleartext: false,
    allowNavigation: [],
  },
  plugins: {
    // Dark from the first frame (the dark page colour of the Rohini AI theme), hidden by itself once the page is ready.
    SplashScreen: { launchShowDuration: 300, launchAutoHide: true, backgroundColor: "#0B1A19", showSpinner: false },
    // Light icons on a dark bar; the page does not draw under it.
    StatusBar: { style: "DARK", backgroundColor: "#111716", overlaysWebView: false },
  },
  android: {
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
    backgroundColor: "#111716",
  },
};

export default config;
