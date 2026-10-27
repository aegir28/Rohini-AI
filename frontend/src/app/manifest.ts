import type { MetadataRoute } from "next";
import { BRAND } from "@/config/brand";

/** Dark first (design/sevoai-design.md): the splash and status bar use the same ink as the app's dark canvas. */
/** A fixed file, so the phone-app build (a static export) can include it. */
export const dynamic = "force-static";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: BRAND.name,
    short_name: BRAND.name,
    description: BRAND.description,
    start_url: "/",
    scope: "/",
    display: "standalone",
    theme_color: "#14171c",
    background_color: "#14171c",
    icons: [
      { src: "/brand/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/brand/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/brand/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
