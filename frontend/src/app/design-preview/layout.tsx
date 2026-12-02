import type { Metadata } from "next";
import "./preview.css";

// Prototype only: never indexed, never linked from the patient app.
export const metadata: Metadata = {
  title: "Rohini AI 2.0 — design preview",
  description: "Interactive design prototype with fictional data. Not a medical product.",
  robots: { index: false, follow: false },
};

export default function PreviewLayout({ children }: { children: React.ReactNode }) {
  return children;
}
