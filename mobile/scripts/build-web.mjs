// Builds the app's screens (the frontend as a static export) into ../frontend/out, refusing anything unsafe first.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "frontend");
const need = ["AGENT_JENNY_API_URL", "AGENT_JENNY_SUPABASE_URL", "AGENT_JENNY_SUPABASE_ANON_KEY"];
const missing = need.filter((n) => !process.env[n]);
if (missing.length) {
  console.error(`Set these first (see mobile/README.md): ${missing.join(", ")}`);
  process.exit(1);
}

const problems = [];
for (const name of ["AGENT_JENNY_API_URL", "AGENT_JENNY_SUPABASE_URL"]) {
  let u;
  try {
    u = new URL(process.env[name]);
  } catch {
    problems.push(`${name} is not a web address`);
    continue;
  }
  if (u.protocol !== "https:") problems.push(`${name} must start with https://`);
  if (u.pathname !== "/" || u.search) problems.push(`${name} must be only the address, with nothing after the host`);
}
const key = process.env.AGENT_JENNY_SUPABASE_ANON_KEY;
const role = (() => {
  try {
    return JSON.parse(Buffer.from(key.split(".")[1] ?? "", "base64url").toString()).role;
  } catch {
    return null;
  }
})();
if (role === "service_role" || /service[_-]?role/i.test(key) || key.startsWith("sb_secret_")) {
  problems.push("AGENT_JENNY_SUPABASE_ANON_KEY is a secret key. Use the public anon key only.");
}
if (problems.length) {
  console.error("Cannot build the app screens:\n- " + problems.join("\n- "));
  process.exit(1);
}

// Standard (webpack) build, not Turbopack: Turbopack cannot resolve the Baloo 2 Google font on Windows.
const result = spawnSync("npx", ["next", "build"], {
  cwd: frontend,
  stdio: "inherit",
  shell: true,
  env: {
    ...process.env,
    NEXT_PUBLIC_TARGET: "app",
    // Google Play Billing screens are compiled in only when asked for (ROHINI_GOOGLE_BILLING=1); the default is balance only.
    NEXT_PUBLIC_GOOGLE_BILLING: process.env.ROHINI_GOOGLE_BILLING === "1" ? "1" : "",
    NEXT_PUBLIC_API_MODE: "http",
    NEXT_PUBLIC_AUTH_MODE: "supabase",
    NEXT_PUBLIC_API_BASE_URL: new URL(process.env.AGENT_JENNY_API_URL).origin,
    NEXT_PUBLIC_SUPABASE_URL: new URL(process.env.AGENT_JENNY_SUPABASE_URL).origin,
    NEXT_PUBLIC_SUPABASE_ANON_KEY: key,
  },
});
if (result.status !== 0) process.exit(result.status ?? 1);
if (!existsSync(join(frontend, "out", "index.html"))) {
  console.error("The build finished but frontend/out/index.html is missing.");
  process.exit(1);
}
console.log("App screens built in frontend/out");
