import type { MetadataRoute } from "next";

/** The public pages may be found; the signed-in app is private and is never indexed. */
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/", disallow: ["/home", "/cases", "/profile", "/admin", "/welcome"] } };
}
