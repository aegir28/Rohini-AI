import type { CapacitorConfig } from "@capacitor/cli";

// The ONE place for the app id. Also update android/app/build.gradle (npm run check tells you).
const APP_ID = "com.example.agentjenny";
const APP_NAME = "Agent Jenny";

// The server address comes from the environment only. It is never stored in git.
const raw = process.env.AGENT_JENNY_SERVER_URL ?? "";
let url: URL;
try {
  url = new URL(raw);
} catch {
  throw new Error("Set AGENT_JENNY_SERVER_URL to your https address before running cap.");
}
if (url.protocol !== "https:") {
  throw new Error("AGENT_JENNY_SERVER_URL must start with https://");
}

const config: CapacitorConfig = {
  appId: APP_ID,
  appName: APP_NAME,
  webDir: "www",
  server: {
    url: url.origin,
    cleartext: false,
    // Any host not listed here opens in the system browser, not in the WebView.
    allowNavigation: [url.host],
  },
  android: {
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
    backgroundColor: "#ffffff",
  },
};

export default config;
