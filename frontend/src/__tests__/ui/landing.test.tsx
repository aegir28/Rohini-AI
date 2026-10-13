import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

vi.mock("next/link", () => ({ default: ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) => <a href={href} className={className}>{children}</a> }));

import LandingPage from "@/app/(landing)/page";
import { LandingHeader } from "@/components/landing/landing-header";

describe("the landing page", () => {
  const html = renderToStaticMarkup(<LandingPage />);
  it("has the three scenes with their words", () => {
    for (const s of [
      "Before your second opinion — know exactly what to ask.",
      "51 specialist doctors review your case. One senior doctor brings it all together.",
      "A short, simple report: what was found, what it means, and what to ask.",
    ]) expect(html).toContain(s);
  });
  it("has the white Start your review button, and one in the menu", () => {
    expect(html).toContain("Start your review");
    expect(renderToStaticMarkup(<LandingHeader />)).toContain("Start your review");
  });
  it("has a still-picture version for people who ask for reduced motion", () => {
    expect(html).toContain("rm-only");
    expect(html).toContain("/landing/hero/still.webp");
  });
});
