import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

vi.mock("next/link", () => ({ default: ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) => <a href={href} className={className}>{children}</a> }));

import LandingPage from "@/app/(landing)/page";
import { LandingHeader } from "@/components/landing/landing-header";

describe("the landing page", () => {
  const html = renderToStaticMarkup(<LandingPage />);
  it("has the headline and the short promise", () => {
    expect(html).toContain("Before your second opinion, know exactly what to ask.");
    expect(html).toContain("AI specialist perspectives, chosen for your case, read your records.");
    expect(html).not.toMatch(/\b51\b/);
  });
  it("has the Start your review button and a Sign in link, and the menu has them too", () => {
    expect(html).toContain("Start your review");
    expect(html).toContain('href="/login"');
    const header = renderToStaticMarkup(<LandingHeader />);
    expect(header).toContain("Start your review");
    expect(header).toContain("Sign in");
  });
  it("keeps the safety words and the emergency numbers", () => {
    expect(html).toContain("Not to replace your doctor");
    expect(html).toContain("112 or 108");
  });
});
