import type { NextConfig } from "next";

import { appContentSecurityPolicy, contentSecurityPolicy } from "./src/config/csp";

export { appContentSecurityPolicy, contentSecurityPolicy };

/**
 * Which kind of deploy this build is. A hosting service may set CONTEXT (production | deploy-preview | branch-deploy | dev)
 * or VERCEL_ENV (production | preview | development); both map to the names src/lib/environment.ts already understands,
 * so a preview build never touches the shared services. Neither set -> "local" (the phone-app build and local work).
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

/** Headers every page gets for the website development build; host independent. */
export const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Location: only Rohini's own pages may ask (doctors near you), and only after the person allows it in the browser.
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
];

/** The landing-page frames and stills are static files: let browsers and the CDN keep them for a week. */
export const landingCache = "public, max-age=604800, s-maxage=604800, stale-while-revalidate=86400";

/**
 * NEXT_PUBLIC_TARGET=app builds the phone app: every page is written out as a file (a static export) and packed into the
 * Android app, so no website has to be hosted. Files cannot carry response headers, so the security headers and the
 * cache rule only apply to the website build; the app puts its policy in a <meta> tag (src/app/layout.tsx).
 */
const IS_APP = process.env.NEXT_PUBLIC_TARGET === "app";

/** Where each retired patient URL goes. Email/password screens go to the one Google sign-in screen. */
export const legacyRedirects = [
  { source: "/login", destination: "/welcome", permanent: false },
  { source: "/signup", destination: "/welcome", permanent: false },
  { source: "/reset-password", destination: "/welcome", permanent: false },
  { source: "/home", destination: "/new", permanent: false },
  { source: "/cases", destination: "/reports", permanent: false },
  { source: "/cases/:path*", destination: "/reports", permanent: false },
  { source: "/profile", destination: "/settings", permanent: false },
  { source: "/profile/:path*", destination: "/settings/privacy", permanent: false },
  { source: "/health-book", destination: "/new", permanent: false },
  { source: "/nearby", destination: "/new", permanent: false },
  // /appointments, /clinic and /clinic/brief are 2.0 pages again (doctors near you, the clinic's requests, the doctor brief).
  { source: "/appointment", destination: "/appointments", permanent: false },
  { source: "/send/:path*", destination: "/new", permanent: false },
  { source: "/send", destination: "/new", permanent: false },
  { source: "/shared/:path*", destination: "/welcome", permanent: false },
];

const nextConfig: NextConfig = {
  ...(IS_APP ? { output: "export" as const, trailingSlash: true, images: { unoptimized: true } } : {}),
  // Exposed so the app can refuse to use the shared services from a preview (see src/lib/environment.ts).
  env: { NEXT_PUBLIC_DEPLOY_CONTEXT: deployContext() },
  // Pages from before 2.0 now go to their 2.0 homes (the phone app is a static export: it simply has no such pages).
  ...(IS_APP ? {} : { async redirects() { return legacyRedirects; } }),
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
