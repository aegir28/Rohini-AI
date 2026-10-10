import type { MetadataRoute } from "next";

/** This deployment is a fictional-data demo, so search engines are told to stay away. Change deliberately at launch. */
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", disallow: "/" } };
}
