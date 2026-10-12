import type { NextConfig } from "next";

/**
 * Content-Security-Policy. Built from the same public variables the app already uses, so `connect-src` allows exactly
 * the configured backend and Supabase project and nothing else.
 *
 * Residual, stated plainly: `script-src` keeps 'unsafe-inline' because the pages are prerendered and Next.js writes its
 * inline bootstrap scripts into the HTML; a nonce would need every page rendered per request. 'unsafe-eval' is NOT
 * allowed. Frames, plugins, other origins' forms and a changed <base> are all refused.
 */
function origin(value: string | undefined): string | null {
  try {
    return value ? new URL(value).origin : null;
  } catch {
    return null;
  }
}

export function contentSecurityPolicy(env: NodeJS.ProcessEnv = process.env): string {
  const connect = ["'self'", origin(env.NEXT_PUBLIC_API_BASE_URL), origin(env.NEXT_PUBLIC_SUPABASE_URL)].filter(Boolean);
  return [
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    // The signed address of an X-ray or photo points at the Supabase storage origin, so images may load from it too.
    `img-src ${["'self'", "data:", "blob:", origin(env.NEXT_PUBLIC_SUPABASE_URL)].filter(Boolean).join(" ")}`,
    "font-src 'self' data:",
    `connect-src ${connect.join(" ")}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "worker-src 'self' blob:",
  ].join("; ");
}

const nextConfig: NextConfig = {
  // Netlify sets CONTEXT (production | deploy-preview | branch-deploy | dev) while building. It is exposed so the app can
  // refuse to use the shared services from a preview (see src/lib/environment.ts). Unset -> "local".
  env: { NEXT_PUBLIC_DEPLOY_CONTEXT: process.env.CONTEXT ?? "local" },
  async headers() {
    return [{ source: "/:path*", headers: [{ key: "Content-Security-Policy", value: contentSecurityPolicy() }] }];
  },
};

export default nextConfig;
