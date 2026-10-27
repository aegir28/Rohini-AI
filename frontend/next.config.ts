import type { NextConfig } from "next";

import { appContentSecurityPolicy, contentSecurityPolicy } from "./src/config/csp";

export { appContentSecurityPolicy, contentSecurityPolicy };

/**
 * Which kind of deploy this build is. Netlify sets CONTEXT (production | deploy-preview | branch-deploy | dev); Vercel sets
 * VERCEL_ENV (production | preview | development). Both map to the names src/lib/environment.ts already understands, so
 * a preview on either host never touches the shared services. Neither set -> "local".
 */
export function deployContext(env: NodeJS.ProcessEnv = process.env): string {
  if (env.CONTEXT) return env.CONTEXT;
  switch (env.VERCEL_ENV) {
    case "production":
      return "production";
    case "preview":
      return "deploy-preview";
    default:
      return "local";
  }
}

/** Headers every page gets (formerly netlify.toml [[headers]]); host independent, so Netlify and Vercel behave alike. */
export const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

/** The landing-page frames and stills are static files: let browsers and the CDN keep them for a week. */
export const landingCache = "public, max-age=604800, s-maxage=604800, stale-while-revalidate=86400";

/**
 * NEXT_PUBLIC_TARGET=app builds the phone app: every page is written out as a file (a static export) and packed into the
 * Android app, so no website has to be hosted. Files cannot carry response headers, so the security headers and the
 * cache rule only apply to the website build; the app puts its policy in a <meta> tag (src/app/layout.tsx).
 */
const IS_APP = process.env.NEXT_PUBLIC_TARGET === "app";

const nextConfig: NextConfig = {
  ...(IS_APP ? { output: "export" as const, trailingSlash: true, images: { unoptimized: true } } : {}),
  // Exposed so the app can refuse to use the shared services from a preview (see src/lib/environment.ts).
  env: { NEXT_PUBLIC_DEPLOY_CONTEXT: deployContext() },
  ...(IS_APP ? {} : { async headers() {
    return [
      {
        source: "/:path*",
        headers: [...securityHeaders, { key: "Content-Security-Policy", value: contentSecurityPolicy() }],
      },
      { source: "/landing/:path*", headers: [{ key: "Cache-Control", value: landingCache }] },
    ];
  } }),
};

export default nextConfig;
