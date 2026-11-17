// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { decodeHealthBook } from "@/lib/api/http/people";

const m = vi.hoisted(() => ({ getHealthBook: vi.fn(), listPeople: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import HealthBookPage from "@/app/(app)/health-book/page";
import { HealthBookBody, HealthBookView } from "@/components/health-book/health-book";
import { HEALTH_BOOK, bookDate, tb } from "@/i18n/health-book-text";

const wire = {
  reports_used: 2,
  since: "2026-01-12",
  trends: [
    {
      name: "Haemoglobin",
      unit: "g/dL",
      range: { low: 12, high: 15 },
      points: [
        { date: "2026-01-10", value: 9.1, status: "low", case_id: "c1" },
        { date: "2026-05-12", value: 10.4, status: "low", case_id: "c2" },
      ],
      change: { absolute: 1.3, percent: 14.3 },
      versus_printed_range: "closer",
      summary: "Haemoglobin went up from 9.1 to 10.4 g/dL between 2026-01-10 and 2026-05-12.",
    },
  ],
  history: [
    { date: "2026-05-12", label: "Blood test", kind: "test", case_id: "c2" },
    { date: "2025-12-01", label: "Chest X-ray", kind: "imaging", case_id: "c1" },
  ],
  medicines: [{ name: "Iron tablet 100 mg", case_id: "c2", seen_on: "2026-05-14", frequency: "once daily" }],
  pending_tests: [{ text: "Vitamin B12 test", case_id: "c2" }],
  to_ask: [{ case_id: "c2", title: "Tiredness", open: 3, total: 5 }],
  to_collect: [{ text: "The written report of the chest X-ray", kind: "report", case_id: "c1" }],
};
const empty = { reports_used: 0, trends: [], history: [], medicines: [], pending_tests: [], to_ask: [], to_collect: [] };
const me = { id: "p-me", displayName: "Asha", relation: "self", isSelf: true, createdAt: "2026-01-01" };
const papa = { id: "p-papa", displayName: "Papa", relation: "parent", isSelf: false, createdAt: "2026-01-02" };
const people = (list: unknown[]) => ({ people: list, maxOthers: 4, slotsLeft: 3 });

beforeEach(() => {
  Object.values(m).forEach((fn) => {
    fn.mockReset();
  });
  window.localStorage.clear();
  window.history.replaceState({}, "", "/health-book");
});
afterEach(cleanup);

describe("decodeHealthBook", () => {
  it("reads the wire into camelCase", () => {
    const book = decodeHealthBook(wire);
    expect(book.reportsUsed).toBe(2);
    expect(book.medicines[0]).toEqual({ name: "Iron tablet 100 mg", caseId: "c2", seenOn: "2026-05-14", frequency: "once daily" });
    expect(book.toAsk[0]).toEqual({ caseId: "c2", title: "Tiredness", open: 3, total: 5 });
    expect(book.pendingTests[0].caseId).toBe("c2");
    expect(book.history[1].kind).toBe("imaging");
    expect(book.toCollect[0]).toEqual({ text: "The written report of the chest X-ray", kind: "report", caseId: "c1" });
  });
  it("refuses a key the backend should not send", () => {
    expect(() => decodeHealthBook({ ...wire, evidence_map: {} })).toThrow();
    expect(() => decodeHealthBook({ ...wire, medicines: [{ ...wire.medicines[0], source: "doc_1" }] })).toThrow();
  });
});

describe("HealthBookBody", () => {
  it("shows the visit section, the trends and the history, with links to the case", () => {
    render(<HealthBookBody book={decodeHealthBook(wire)} lang="en" />);
    expect(screen.getByText("For your next doctor visit")).toBeTruthy();
    expect(screen.getByText("3 of 5 not asked yet")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open questions" }).getAttribute("href")).toBe("/cases/c2/questions");
    expect(screen.getByText("Vitamin B12 test")).toBeTruthy();
    expect(screen.getByText("Iron tablet 100 mg")).toBeTruthy();
    expect(screen.getByText(/once daily · In the report of 14 May 2026/)).toBeTruthy();
    expect(screen.getByText(/It may not be what is taken today/)).toBeTruthy();
    expect(screen.getByText(/went up from 9.1 to 10.4/)).toBeTruthy();
    expect(screen.getByText("Lab's printed range: 12 to 15")).toBeTruthy();
    const history = screen.getByRole("region", { name: "What happened, and when" });
    expect(within(history).getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["2026", "2025"]);
    expect(within(history).getByRole("link", { name: "Chest X-ray" }).getAttribute("href")).toBe("/cases/c1");
    expect(screen.getByText(/From 2 reports, since 12 Jan 2026/)).toBeTruthy();
    expect(screen.getByText(/not advice/)).toBeTruthy();
    expect(screen.getByText("Records worth collecting")).toBeTruthy();
    expect(screen.getByText("The written report of the chest X-ray")).toBeTruthy();
    expect(screen.getByText(/Having these with you can help/)).toBeTruthy();
  });

  it("the records-to-collect block is not shown when there is nothing to collect", () => {
    render(<HealthBookBody book={decodeHealthBook({ ...wire, to_collect: [] })} lang="en" />);
    expect(screen.queryByText("Records worth collecting")).toBeNull();
  });

  it("copies the numbered list to the clipboard when there is no share sheet", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<HealthBookBody book={decodeHealthBook(wire)} lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Copy" }));
    expect(writeText).toHaveBeenCalledWith("1. The written report of the chest X-ray");
    expect(await screen.findByRole("button", { name: "Copied" })).toBeTruthy();
  });

  it("shares the list through the device's share sheet when one is available", async () => {
    const share = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { share });
    render(<HealthBookBody book={decodeHealthBook(wire)} lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Share this list" }));
    expect(share).toHaveBeenCalledWith({ text: "1. The written report of the chest X-ray" });
    Reflect.deleteProperty(navigator, "share");
  });

  it("is written in Hindi when the screen is in Hindi", () => {
    render(<HealthBookBody book={decodeHealthBook(wire)} lang="hi" />);
    expect(screen.getByText("डॉक्टर से अगली मुलाक़ात के लिए")).toBeTruthy();
    expect(screen.getByText("5 में से 3 अभी नहीं पूछे")).toBeTruthy();
  });

  it("an empty book invites a first review instead of showing empty boxes", () => {
    render(<HealthBookBody book={decodeHealthBook(empty)} lang="en" />);
    expect(screen.getByText("Nothing here yet")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Start a review" }).getAttribute("href")).toBe("/home");
    expect(screen.queryByText("How your test results moved")).toBeNull();
  });

  it("a book with one report and no repeated test says when trends will appear", () => {
    render(<HealthBookBody book={decodeHealthBook({ ...empty, reports_used: 1, medicines: wire.medicines })} lang="en" />);
    expect(screen.getByText("From 1 report")).toBeTruthy();
    expect(screen.getByText(/two or more reports on different dates/)).toBeTruthy();
  });

  it("never shows how a review was made", () => {
    const { container } = render(<HealthBookBody book={decodeHealthBook(wire)} lang="en" />);
    expect(container.textContent ?? "").not.toMatch(/specialist|evidence|source|confidence|model|%|step/i);
  });
});

describe("HealthBookView", () => {
  it("asks for the book in the screen language and can try again after a failure", async () => {
    m.getHealthBook.mockRejectedValueOnce(new Error("offline")).mockResolvedValue(decodeHealthBook(wire));
    render(<HealthBookView personId="p-me" lang="hinglish" />);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    expect(m.getHealthBook).toHaveBeenCalledWith("p-me", "hinglish");
    expect(screen.getByRole("alert").textContent).not.toMatch(/offline|error|500/i);
    await userEvent.click(screen.getByRole("button"));
    expect(await screen.findByTestId("health-book")).toBeTruthy();
  });
});

describe("the Health Book page", () => {
  it("opens the owner's own book, and a chip switches to a family member", async () => {
    m.listPeople.mockResolvedValue(people([me, papa]));
    m.getHealthBook.mockResolvedValue(decodeHealthBook(wire));
    render(<HealthBookPage />);
    await waitFor(() => expect(m.getHealthBook).toHaveBeenCalledWith("p-me", "en"));
    await userEvent.click(await screen.findByRole("radio", { name: "Papa" }));
    await waitFor(() => expect(m.getHealthBook).toHaveBeenCalledWith("p-papa", "en"));
  });

  it("a link can name the person", async () => {
    window.history.replaceState({}, "", "/health-book?person=p-papa");
    m.listPeople.mockResolvedValue(people([me, papa]));
    m.getHealthBook.mockResolvedValue(decodeHealthBook(empty));
    render(<HealthBookPage />);
    await waitFor(() => expect(m.getHealthBook).toHaveBeenLastCalledWith("p-papa", "en"));
  });

  it("with only the owner there is no chooser", async () => {
    m.listPeople.mockResolvedValue(people([me]));
    m.getHealthBook.mockResolvedValue(decodeHealthBook(empty));
    render(<HealthBookPage />);
    await screen.findByText("Nothing here yet");
    expect(screen.queryByTestId("book-people")).toBeNull();
  });
});

describe("the words", () => {
  it("every line exists in all three languages", () => {
    for (const [key, entry] of Object.entries(HEALTH_BOOK)) {
      expect(entry.en, key).toBeTruthy();
      expect(entry.hi, key).toBeTruthy();
      expect(entry.hinglish, key).toBeTruthy();
    }
  });
  it("dates read naturally and never shift a day", () => {
    expect(bookDate("2026-05-12")).toBe("12 May 2026");
    expect(bookDate("2026-01-01")).toBe("1 Jan 2026");
    expect(bookDate("nonsense")).toBe("nonsense");
    expect(tb("book.ask.line", { open: 1, total: 4 })).toBe("1 of 4 not asked yet");
  });
});
