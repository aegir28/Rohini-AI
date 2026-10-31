// Fails if the mobile config has an http URL, a hard-coded server URL or key, or mismatched app ids.
import { spawnSync } from "node:child_process";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const problems = [];

const config = readFileSync(join(root, "capacitor.config.ts"), "utf8");
const gradle = readFileSync(join(root, "android/app/build.gradle"), "utf8");

// 1. No http:// anywhere in config or native sources (https only).
const SKIP = new Set(["node_modules", "build", ".gradle", "assets", "res"]);
function* walk(dir) {
  for (const name of readdirSync(dir)) {
    if (SKIP.has(name)) continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) yield* walk(p);
    else if (/\.(ts|java|kt|xml|gradle|json|properties|mjs)$/.test(name) && name !== "package-lock.json") yield p;
  }
}
const files = [join(root, "capacitor.config.ts"), ...walk(join(root, "android/app/src/main"))];
// http:// is allowed only in the standard XML/Android schema namespaces.
const allowedHttp = /http:\/\/(schemas\.android\.com|www\.w3\.org|schemas\.xmlsoap\.org)/;
for (const f of files) {
  const text = readFileSync(f, "utf8");
  for (const m of text.matchAll(/http:\/\/[^\s"'<>)]*/g)) {
    if (!allowedHttp.test(m[0])) problems.push(`${f}: http URL found: ${m[0]}`);
  }
  if (f.endsWith("capacitor.config.ts") || f.endsWith(".gradle") || f.endsWith(".properties")) {
    if (/https:\/\/(?!example\.)[\w.-]+\.[a-z]{2,}/i.test(text)) problems.push(`${f}: hard-coded server URL`);
  }
}

// 2. The app carries its own screens: no remote server address, no cleartext, screens come from the frontend's static export.
if (/\burl\s*:/.test(config.replace(/\/\/.*$/gm, ""))) problems.push("server.url must not be set: the app carries its own screens");
if (/cleartext:\s*true/.test(config)) problems.push("cleartext must not be true");
if (!/webDir:\s*"\.\.\/frontend\/out"/.test(config)) problems.push('webDir must be "../frontend/out"');

// 3. No hard-coded keys, secrets, or signing credentials.
const secretPattern = /(storePassword|keyPassword|api[_-]?key|secret|token|sk-[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN)/i;
for (const [name, text] of [["capacitor.config.ts", config], ["android/app/build.gradle", gradle]]) {
  // build.gradle reads the signing values from keystore.properties by name; only a literal value is a leak.
  const scanned = name.endsWith(".gradle") ? text.replace(/keystoreProps\['\w+'\]/g, "").replace(/(storePassword|keyPassword)\s+(?!["'])/g, "") : text;
  if (secretPattern.test(scanned)) problems.push(`${name}: looks like a hard-coded key or signing secret`);
}

// 4. App id matches in config and Gradle.
const id = config.match(/APP_ID\s*=\s*"([^"]+)"/)?.[1];
const ns = gradle.match(/namespace\s+"([^"]+)"/)?.[1];
const appId = gradle.match(/applicationId\s+"([^"]+)"/)?.[1];
if (!id || id !== ns || id !== appId) problems.push(`app id mismatch: config=${id} namespace=${ns} applicationId=${appId}`);

// 5. Release hardening: no cleartext, no backup, no signing secrets in files git tracks.
const manifest = readFileSync(join(root, "android/app/src/main/AndroidManifest.xml"), "utf8");
if (!/android:allowBackup="false"/.test(manifest)) problems.push('AndroidManifest.xml: android:allowBackup must be "false"');
if (!/android:usesCleartextTraffic="false"/.test(manifest)) problems.push('AndroidManifest.xml: android:usesCleartextTraffic must be "false"');
if (!/android:networkSecurityConfig="@xml\/network_security_config"/.test(manifest)) problems.push("AndroidManifest.xml: networkSecurityConfig is missing");
const nsc = readFileSync(join(root, "android/app/src/main/res/xml/network_security_config.xml"), "utf8");
if (/cleartextTrafficPermitted="true"/.test(nsc)) problems.push("network_security_config.xml: cleartextTrafficPermitted must not be true");
if (!/minifyEnabled true/.test(gradle) || !/shrinkResources true/.test(gradle)) problems.push("release build must set minifyEnabled and shrinkResources to true");
const tracked = spawnSync("git", ["ls-files", "--cached", "--others", "--exclude-standard"], { cwd: join(root, ".."), encoding: "utf8" });
if (tracked.status === 0) {
  for (const f of tracked.stdout.split(/\r?\n/).filter(Boolean)) {
    if (/(^|\/)keystore\.properties$/.test(f) || /\.(jks|keystore)$/.test(f)) problems.push(`${f}: a signing file must not be tracked (add it to .gitignore)`);
  }
}

if (problems.length) {
  console.error("mobile config check FAILED:\n- " + problems.join("\n- "));
  process.exit(1);
}
console.log("mobile config check passed");
