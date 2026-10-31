// Builds a signed release for Google Play: `node scripts/release.mjs bundle` (.aab) or `apk` (signed test APK).
// Refuses to start without android/keystore.properties (see RELEASE.md) and without every value in it.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const kind = process.argv[2];
if (!["bundle", "apk"].includes(kind)) {
  console.error('Usage: node scripts/release.mjs bundle|apk');
  process.exit(1);
}

const propsPath = join(root, "android", "keystore.properties");
if (!existsSync(propsPath)) {
  console.error(
    "Cannot build a signed release: mobile/android/keystore.properties is missing.\n" +
      "Create your upload key first. The steps are in mobile/RELEASE.md.",
  );
  process.exit(1);
}
const props = Object.fromEntries(
  readFileSync(propsPath, "utf8")
    .split(/\r?\n/)
    .filter((l) => l.includes("=") && !l.trim().startsWith("#"))
    .map((l) => [l.slice(0, l.indexOf("=")).trim(), l.slice(l.indexOf("=") + 1).trim()]),
);
const missing = ["storeFile", "storePassword", "keyAlias", "keyPassword"].filter((k) => !props[k]);
if (missing.length) {
  console.error(`keystore.properties is missing: ${missing.join(", ")}. See mobile/RELEASE.md.`);
  process.exit(1);
}
if (!existsSync(props.storeFile)) {
  console.error(`The key file named in keystore.properties does not exist: ${props.storeFile}`);
  process.exit(1);
}

const run = (cmd, args, cwd) => {
  const r = spawnSync(cmd, args, { cwd, stdio: "inherit", shell: true });
  if (r.status !== 0) process.exit(r.status ?? 1);
};
run("npm", ["run", "sync"], root);
run(process.platform === "win32" ? ".\\gradlew.bat" : "./gradlew", [kind === "bundle" ? "bundleRelease" : "assembleRelease"], join(root, "android"));
console.log(
  kind === "bundle"
    ? "Done: android/app/build/outputs/bundle/release/app-release.aab"
    : "Done: android/app/build/outputs/apk/release/app-release.apk",
);
