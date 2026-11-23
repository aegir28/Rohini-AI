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

  it("gives the real contact details and leaves no placeholder or draft wording anywhere", () => {
    const contact = text(PUBLIC_PAGES.find((p) => p.slug === "contact")!);
    expect(contact).toContain("ai.rohinicorp@gmail.com");
    expect(contact).toContain("Akshat Gupta");
    const all = PUBLIC_PAGES.map(text).join(" ");
    expect(all).not.toContain(OWNER_INPUT);
    expect(all).not.toMatch(/\bdraft\b|not yet a final|to be completed|coming soon|not yet been reviewed/i);
  });

  it("says in the privacy notice what the app really does with location, appointments and notices", () => {
    const privacy = text(PUBLIC_PAGES.find((p) => p.slug === "privacy")!);
    expect(privacy).toMatch(/location/i);
    expect(privacy).toMatch(/not saved to your account/i);
    expect(privacy).toMatch(/appointment/i);
    expect(privacy).toMatch(/Data Protection Board/);
    expect(privacy).not.toMatch(/never stored|never sent anywhere/i);
  });

  it("has terms that cover clinics, payments and the 18+ rule", () => {
    const terms = text(PUBLIC_PAGES.find((p) => p.slug === "terms")!);
    expect(terms).toMatch(/18 or older/);
    expect(terms).toMatch(/Google Play|Razorpay/);
    expect(terms).toMatch(/request/i);
    expect(terms).toMatch(/Bengaluru/);
  });
});
