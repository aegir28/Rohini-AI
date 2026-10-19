import { describe, expect, it } from "vitest";
import { OWNER_INPUT, PUBLIC_PAGES, PUBLIC_SLUGS } from "@/content/public-pages";

const text = (p: (typeof PUBLIC_PAGES)[number]) => [p.title, p.summary, ...p.sections.flatMap((s) => [s.heading, ...s.paragraphs])].join(" ");

describe("public information pages", () => {
  it("covers the pages a visitor needs", () => {
    for (const slug of ["about", "how-it-works", "faq", "privacy", "terms", "limitations", "contact", "accessibility"]) {
      expect(PUBLIC_SLUGS).toContain(slug);
    }
  });

  it("never claims validation, approval, accuracy figures, zero retention, partners or testimonials", () => {
    const banned = /(\b9[89](\.\d)?\s?%|clinically validated by|certified|approved by|cdsco[- ]approved|zero[- ]data[- ]retention|zdr (enabled|approved)|testimonial|trusted by|\d+\+? (patients|users)|guarantee)/i;
    for (const p of PUBLIC_PAGES) expect(text(p), p.slug).not.toMatch(banned);
  });

  it("says plainly that it is not a doctor and not an emergency service", () => {
    const all = PUBLIC_PAGES.map(text).join(" ");
    expect(all).toMatch(/not a doctor/i);
    expect(all).toMatch(/112/);
    expect(all).not.toMatch(/\bdemo\b|fictional/i);
  });

  it("shows owner-supplied details as unresolved, never invented", () => {
    const contact = text(PUBLIC_PAGES.find((p) => p.slug === "contact")!);
    expect(contact).toContain(OWNER_INPUT);
    expect(contact).not.toMatch(/@|\+?\d{8,}/); // no made-up email address or phone number
  });
});
