import type { MetadataRoute } from "next";

/** The public pages may be found; the signed-in app is private and is never indexed. */
/** A fixed file, so the phone-app build (a static export) can include it. */
export const dynamic = "force-static";

export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/", disallow: ["/new", "/reports", "/report", "/analysis", "/ask", "/credits", "/settings", "/profiles", "/consent", "/tutorial", "/admin"] } };
}
