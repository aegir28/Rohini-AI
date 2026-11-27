// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { GrievanceCard } from "@/components/privacy/grievance-card";
import { DeletionReceiptView, receiptText } from "@/components/privacy/deletion-receipt";
import { grievanceContacts, parseOfficerEmail, parseOfficerName } from "@/config/grievance";
import { DATA_RIGHTS, tdr } from "@/i18n/data-rights-text";
import { decodeDeletionReceipt, summariseExport, decodeTickets } from "@/lib/api/http/data-rights";

const DEVANAGARI = /[ऀ-ॿ]/;

afterEach(cleanup);

describe("grievance configuration", () => {
  it("is hidden when empty and never invented", () => {
    const c = grievanceContacts({ support: null, name: "", email: "" });
    expect(c).toEqual({ support: null, officerName: null, officerEmail: null });
    render(<GrievanceCard lang="en" contacts={c} />);
    expect(screen.getByTestId("grievance-none")).toBeTruthy();
    expect(screen.getByTestId("grievance-write")).toBeTruthy(); // the form needs no contact detail
  });
  it("shows what is configured, and refuses malformed values", () => {
    const c = grievanceContacts({ support: { text: "help@example.com", href: "mailto:help@example.com" }, name: "A. Officer", email: "go@example.com" });
    render(<GrievanceCard lang="en" contacts={c} />);
    expect(screen.getByText("A. Officer")).toBeTruthy();
    expect(screen.getByText("go@example.com").getAttribute("href")).toBe("mailto:go@example.com");
    expect(parseOfficerEmail("not an email")).toBeNull();
    expect(parseOfficerName("<script>")).toBeNull();
  });
});

describe("strings", () => {
  it("every entry has English, Hindi in Devanagari, and matching placeholders", () => {
    const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join();
    for (const [k, e] of Object.entries(DATA_RIGHTS)) {
      expect(e.en && e.hi && e.hinglish, k).toBeTruthy();
      expect(DEVANAGARI.test(e.hi), k).toBe(true);
      expect(vars(e.hi), k).toBe(vars(e.en));
    }
    expect(tdr("dr.title", {}, "hi")).not.toBe(tdr("dr.title", {}, "en"));
  });
});

describe("deletion receipt", () => {
  const receipt = decodeDeletionReceipt({
    deleted_at: "2026-11-27T10:00:00+00:00",
    removed: { cases: 3, people: 2, documents: 0, reports: 0, chat_messages: 5, share_links: 0, appointments: 0, notice_devices: 0, tickets: 0, credit_orders: 1 },
    files_removed: 4,
    also_removed: ["profile"],
    retained: [{ item: "paid_orders", reason: "x" }, { item: "audit_log", reason: "y" }, { item: "backups", reason: "z" }],
  });
  it("lists what was removed and what is kept, in Hindi too", () => {
    render(<DeletionReceiptView receipt={receipt} lang="hi" onDone={() => undefined} />);
    expect(screen.getByTestId("receipt-removed").textContent).toContain("3");
    expect(screen.getByTestId("receipt-kept").querySelectorAll("li")).toHaveLength(3);
    expect(DEVANAGARI.test(screen.getByTestId("receipt-kept").textContent ?? "")).toBe(true);
    expect(receiptText(receipt, "en")).toContain("What we keep, and why");
  });
  it("copes with counts that could not be read", () => {
    render(<DeletionReceiptView receipt={{ ...receipt, removed: null }} lang="en" onDone={() => undefined} />);
    expect(screen.getByText(/deletion was completed/)).toBeTruthy();
  });
});

describe("wire decoding", () => {
  it("summarises an export by section count without content", () => {
    const s = summariseExport(JSON.stringify({ format: "v1", cases: [{}, {}], people: [] }));
    expect(s.sections).toEqual([{ key: "cases", count: 2 }, { key: "people", count: 0 }]);
  });
  it("decodes tickets and rejects unknown fields", () => {
    const ok = { id: "1", kind: "report_error", message: "m", status: "open", created_at: "a", updated_at: "b" };
    expect(decodeTickets([ok])[0].resolution).toBeNull();
    expect(() => decodeTickets([{ ...ok, owner_user_id: "x" }])).toThrow();
  });
});
