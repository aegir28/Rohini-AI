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
  if (env.NEXT_PUBLIC_TARGET === "app") return appContentSecurityPolicy(env);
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
 * The phone app's policy, put in the page itself (a static export has no server to send headers). It never reaches the
 * payment window of the website: buying credits inside the app goes through the store, so no payment script, frame or
 * address is allowed. Framing cannot be refused from a <meta> policy, but the app's own address is never framed anyway.
 */
export function appContentSecurityPolicy(env: NodeJS.ProcessEnv = process.env): string {
  const connect = ["'self'", origin(env.NEXT_PUBLIC_API_BASE_URL), origin(env.NEXT_PUBLIC_SUPABASE_URL)].filter(Boolean);
  return [
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "frame-src 'none'",
    "style-src 'self' 'unsafe-inline'",
    `img-src ${["'self'", "data:", "blob:", origin(env.NEXT_PUBLIC_SUPABASE_URL)].filter(Boolean).join(" ")}`,
    "font-src 'self' data:",
    `connect-src ${connect.join(" ")}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "worker-src 'self' blob:",
  ].join("; ");
}
