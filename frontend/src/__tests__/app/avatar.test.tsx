import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { Avatar, initialOf } from "@/components/layout/avatar";
import { Wordmark } from "@/components/layout/logo";

describe("the person's circle", () => {
  it("shows the first letter of the name, upper-cased", () => {
    expect(initialOf("ravi menon", "x@example.com")).toBe("R");
    expect(initialOf("  asha", null)).toBe("A");
  });
  it("falls back to the email, and works for Hindi names", () => {
    expect(initialOf("", "dev@example.com")).toBe("D");
    expect(initialOf("राजेश", null)).toBe("रा".slice(0, 1));
  });
  it("shows ? only when there is nothing at all", () => {
    expect(initialOf(null, null)).toBe("?");
    expect(initialOf("   ", "")).toBe("?");
  });
  it("is a round, decorative circle", () => {
    const html = renderToStaticMarkup(<Avatar name="Ravi" />);
    expect(html).toContain("rounded-full");
    expect(html).toContain("aria-hidden");
    expect(html).toContain(">R<");
  });
});

describe("the wordmark", () => {
  it("is Rohini in ink and AI in teal, in Baloo 2", () => {
    const html = renderToStaticMarkup(<Wordmark />);
    expect(html).toContain("font-brand");
    expect(html).toMatch(/Rohini <span class="text-logo-ai">AI<\/span>/);
  });
});
