import { notFound } from "next/navigation";
import { PreviewApp } from "./_ui/app";

/**
 * Prototype guard. The design preview is a review tool, never part of the patient product, so a production build
 * (the website or the phone-app export) answers 404 unless the owner opts in with NEXT_PUBLIC_DESIGN_PREVIEW=1
 * for a private review deploy. `npm run dev` always serves it.
 */
const enabled = process.env.NEXT_PUBLIC_TARGET !== "app" && (process.env.NODE_ENV !== "production" || process.env.NEXT_PUBLIC_DESIGN_PREVIEW === "1");

export default function Page() {
  if (!enabled) notFound();
  return <PreviewApp />;
}
