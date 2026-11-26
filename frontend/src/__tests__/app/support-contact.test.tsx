// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { SupportContactNote, SupportContactRow } from "@/components/app/support-contact";
import { ErrorState } from "@/components/medical/states";
import { parseSupportContact, SUPPORT_CONTACT } from "@/config/support";
import { en } from "@/i18n/en";
import { hi } from "@/i18n/hi";
import { setLocale } from "@/i18n";

afterEach(() => {
  cleanup();
  setLocale("en");
});

describe("support and grievance contact", () => {
  it("is empty by default, so nothing is shown and nothing is invented", () => {
    expect(SUPPORT_CONTACT).toBeNull();
    expect(parseSupportContact(undefined)).toBeNull();
    expect(parseSupportContact("   ")).toBeNull();
  });

  it("is hidden on Settings and on the error screen when empty", () => {
    render(<><SupportContactRow lang="en" contact={null} /><ErrorState /></>);
    expect(screen.queryByTestId("support-contact-row")).toBeNull();
    expect(screen.queryByTestId("support-contact-note")).toBeNull();
  });

  it("recognises an email, a link and a phone number, and keeps any other text as plain text", () => {
    expect(parseSupportContact("help@example.test")).toEqual({ text: "help@example.test", href: "mailto:help@example.test" });
    expect(parseSupportContact("https://example.test/help")?.href).toBe("https://example.test/help");
    expect(parseSupportContact("+91 99999 00000")?.href).toBe("tel:+919999900000");
    expect(parseSupportContact("Ask at the clinic desk")).toEqual({ text: "Ask at the clinic desk" });
    expect(parseSupportContact("javascript:alert(1)")).toEqual({ text: "javascript:alert(1)" });
  });

  it("shows on Settings in English and Hindi", () => {
    const contact = { text: "help@example.test", href: "mailto:help@example.test" };
    const { rerender } = render(<SupportContactRow lang="en" contact={contact} />);
    expect(screen.getByTestId("support-contact-row").textContent).toContain("Support and grievance contact");
    rerender(<SupportContactRow lang="hi" contact={contact} />);
    expect(screen.getByTestId("support-contact-row").textContent).toContain("सहायता और शिकायत संपर्क");
    expect(screen.getByText("help@example.test").getAttribute("href")).toBe("mailto:help@example.test");
  });

  it("shows on the error screen text in the chosen language", () => {
    const contact = { text: "help@example.test", href: "mailto:help@example.test" };
    render(<SupportContactNote contact={contact} />);
    expect(screen.getByTestId("support-contact-note").textContent).toContain(en["support.note"]);
    cleanup();
    setLocale("hi");
    render(<SupportContactNote contact={contact} />);
    expect(screen.getByTestId("support-contact-note").textContent).toContain(hi["support.note"]);
  });
});
