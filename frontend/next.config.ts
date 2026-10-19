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

/** Razorpay Checkout (the payment window for buying credits): its script, its frame and its own network calls only. */
const RAZORPAY = {
  script: "https://checkout.razorpay.com",
  frame: ["https://api.razorpay.com", "https://checkout.razorpay.com"],
  connect: ["https://api.razorpay.com", "https://lumberjack.razorpay.com", "https://checkout.razorpay.com"],
  img: "https://*.razorpay.com",
};

export function contentSecurityPolicy(env: NodeJS.ProcessEnv = process.env): string {
  const connect = [
    "'self'",
    origin(env.NEXT_PUBLIC_API_BASE_URL),
    origin(env.NEXT_PUBLIC_SUPABASE_URL),
    ...RAZORPAY.connect,
  ].filter(Boolean);
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline' ${RAZORPAY.script}`,
    `frame-src ${RAZORPAY.frame.join(" ")}`,
    "style-src 'self' 'unsafe-inline'",
    // The signed address of an X-ray or photo points at the Supabase storage origin, so images may load from it too.
    `img-src ${["'self'", "data:", "blob:", origin(env.NEXT_PUBLIC_SUPABASE_URL), RAZORPAY.img].filter(Boolean).join(" ")}`,
    "font-src 'self' data:",
    `connect-src ${connect.join(" ")}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self' https://api.razorpay.com",
    "frame-ancestors 'none'",
    "worker-src 'self' blob:",
  ].join("; ");
}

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

const nextConfig: NextConfig = {
  // Exposed so the app can refuse to use the shared services from a preview (see src/lib/environment.ts).
  env: { NEXT_PUBLIC_DEPLOY_CONTEXT: deployContext() },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [...securityHeaders, { key: "Content-Security-Policy", value: contentSecurityPolicy() }],
      },
      { source: "/landing/:path*", headers: [{ key: "Cache-Control", value: landingCache }] },
    ];
  },
};

export default nextConfig;
